"""factory page: the one writer of the status page, from the same facts and decisions the loop uses."""

import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender

from fake import CFG, FakeGitHub
from helpers import ID, repo_with_origin
from sfk import approvals, page
from sfk.common import FactoryError

CLEAN = {'failing': [], 'ok': True}


def land(root, task, when=1_800_000_000):
    """A change that landed on main the way the merge job lands one: a commit with a Task: trailer, its task planned."""
    env = dict(os.environ, **ID, GIT_AUTHOR_DATE='@%d +0000' % when, GIT_COMMITTER_DATE='@%d +0000' % when)
    planned = root / 'docs' / 'tasks' / task / 'task.json'
    if not planned.exists():
        planned.parent.mkdir(parents=True)
        planned.write_text(json.dumps({'id': task, 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true'}))
        for args in (['add', '-A'], ['commit', '-q', '-m', 'Plan.']):
            subprocess.run(['git', '-C', str(root)] + args, env=env, check=True, capture_output=True)
    (root / 'src').mkdir(exist_ok=True)
    (root / 'src' / ('t%s.py' % task)).write_text('x = %s\n' % task)
    msg = 'Graded on main by the merge job.\n\nTask: %s' % task
    for args in (['add', '-A'], ['commit', '-q', '-m', msg], ['push', '-q', 'origin', 'HEAD:main']):
        subprocess.run(['git', '-C', str(root)] + args, env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'fetch', '-q', 'origin'], check=True, capture_output=True)


def commit(root, path, text, when):
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)
    env = dict(os.environ, **ID, GIT_AUTHOR_DATE='@%d +0000' % when, GIT_COMMITTER_DATE='@%d +0000' % when)
    for args in (['add', path], ['commit', '-q', '-m', path], ['push', '-q', 'origin', 'HEAD:main']):
        subprocess.run(['git', '-C', str(root)] + args, env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'fetch', '-q', 'origin'], check=True, capture_output=True)


def sh_rev(root, ref):
    return subprocess.run(['git', '-C', str(root), 'rev-parse', ref], capture_output=True, text=True).stdout.strip()


CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'
PAGE = 7


class Page(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Factory page')
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        self.env = mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def post(self, readings=CLEAN):
        return page.post(self.root, self.cfg, self.gh, out=lambda *_: None, readings=readings)

    def body(self, readings=CLEAN):
        self.post(readings)
        return self.gh.issues_[PAGE]['body']

    def test_the_page_says_when_the_machine_last_tested_main_and_how_far_approvals_are_protected(self):
        # the time comes from main's own status (when no machine heartbeat is kept), and the mark from the settings
        self.post()
        main = sh_rev(self.root, 'origin/main')
        self.assertEqual(json.loads((self.root / '.factory' / 'page.json').read_text())['last_machine'], '')
        self.gh.post_status(main, 'factory/main', 'success', 'main passes its own tests')
        self.post()
        data = json.loads((self.root / '.factory' / 'page.json').read_text())
        self.assertEqual(data['last_machine'], self.gh.statuses(main)[0]['updated_at'])
        self.assertEqual(data['approvals'], 'practice only: not protected from the agents')

    def test_cards_by_state_percent_done_and_a_blocker(self):
        self.gh.add_issue(1, '## Goal\n\nx\n\n## Acceptance\n\n- y\n', labels=('factory', 'stage/done'))
        self.gh.issues_[1]['state'] = 'closed'
        land(self.root, '1')
        self.gh.add_issue(2, 'no sections', labels=('factory',))
        self.gh.add_issue(3, '## Goal\n\nx\n\n## Acceptance\n\n- y\n', labels=('factory', 'stage/spec'))
        body = self.body()
        self.assertIn('**Done:** 33% (1/3 cards done)', body)
        self.assertIn('done 1', body)
        self.assertRegex(body.split('**Done:**')[0], r'#2 Card: the card is not ready')

    def test_failing_readings_are_roadblocks(self):
        r = {'failing': ['open_prs_over_2_days'], 'open_prs_over_2_days': [1, 2, 3], 'ok': False}
        body = self.body(r)
        self.assertIn('- A health measure is over its limit (open_prs_over_2_days: 3).', body)

    def test_spec_freshness_flags_a_spec_older_than_the_product_by_six_hours(self):
        t = 1_800_000_000
        commit(self.root, 'docs/PRD.md', 'prd\n', t)
        commit(self.root, 'docs/STATUS.md', 'status\n', t + 7 * 3600)
        commit(self.root, 'src/app.py', 'x = 1\n', t + 8 * 3600)
        self.cfg['spec_files'] = ['docs/PRD.md', 'docs/STATUS.md', 'docs/MISSING.md']
        body = self.body()
        self.assertIn('- STALE docs/PRD.md', body)
        self.assertIn('- ok docs/STATUS.md', body)
        self.assertIn('- STALE docs/MISSING.md (last change never)', body)

    def test_owner_asks_are_listed_without_mentions_or_private_text(self):
        self.cfg['ask_label'] = 'owner-ask'
        self.gh.add_issue(10, 'b', labels=('owner-ask',), title='Approve the deploy @someone')
        self.gh.add_issue(11, 'b', labels=('owner-ask',), title='See /' + 'Users/someone/notes.md')
        self.gh.add_issue(12, 'b', labels=('owner-ask',), title='Mail a.person' + '@example.com')
        body = self.body()
        self.assertIn('#10 Approve the deploy @​someone', body)
        self.assertNotIn('/' + 'Users/', body)
        self.assertNotIn('example.com', body)
        self.assertEqual(body.count('(withheld: names or paths)'), 2)

    def test_a_configured_name_is_withheld(self):
        self.cfg['ask_label'] = 'owner-ask'
        self.gh.add_issue(10, 'b', labels=('owner-ask',), title='Ask Zebedee about it')
        with mock.patch.dict(os.environ, {'FACTORY_LEAK_TERMS': 'Zebedee'}):
            body = self.body()
        self.assertNotIn('Zebedee', body)

    def test_the_body_stays_within_the_limit(self):
        self.cfg['ask_label'] = 'owner-ask'
        for n in range(20, 60):
            self.gh.add_issue(n, 'b', labels=('owner-ask',), title='x' * 200)
        r = {'failing': ['k%d' % i for i in range(40)], 'ok': False}
        body = self.body(r)
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertIn('and 32 more', body)

    def test_progress_cmd_counts_something_else(self):
        self.cfg['progress_cmd'] = 'echo 4 9'
        self.cfg['progress_label'] = 'blocker pins accepted'
        body = self.body()
        self.assertIn('**Done:** 44% (4/9 blocker pins accepted)', body)
        self.cfg['progress_cmd'] = 'false'
        body = self.body()
        self.assertIn('progress_cmd failed', body)

    def test_a_card_labelled_done_with_no_task_line_on_main_is_not_shown_as_done(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/done'))
        self.gh.issues_[1]['state'] = 'closed'
        body = self.body()
        self.assertIn('**Done:** 0%', body)
        self.assertIn('#1', body)
        self.assertIn('not on main', body)
        land(self.root, '1')
        body = self.body()
        self.assertIn('**Done:** 100%', body)
        self.assertNotIn('not on main', body)

    def test_an_open_card_labelled_done_with_no_task_line_on_main_is_not_shown_as_done(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/done'))  # still open: anyone can set a label
        body = self.body()
        self.assertIn('**Done:** 0%', body)
        self.assertIn('unverified 1', body)
        self.assertIn('not on main', body)
        self.assertNotIn('done 1', body)

    def test_an_empty_roadblock_list_says_none(self):
        self.assertIn('## Roadblocks\n- none', self.body())

    def test_a_missing_json_file_is_rewritten_without_rewriting_the_issue(self):
        writes = []
        real = self.gh.set_issue_body
        self.gh.set_issue_body = lambda n, b: writes.append(n) or real(n, b)
        self.post()
        (self.root / '.factory' / 'page.json').unlink()
        self.post()
        self.assertEqual(writes, [PAGE])
        self.assertTrue((self.root / '.factory' / 'page.json').exists())

    def test_cleared_cards_waiting_for_the_owner_come_first_with_their_version_plain_ones_grouped(self):
        self.cfg['owner_approval'] = 'every'
        self.cfg['accounts']['merger'] = 'bot-merge'
        for n, labels in ((1, ('factory',)), (2, ('factory', 'risk/security')), (3, ('factory',))):
            commit(
                self.root,
                'docs/tasks/%d/task.json' % n,
                json.dumps(
                    {
                        'id': str(n),
                        'kind': 'behaviour',
                        'paths': ['src/**'],
                        'accept': 'true',
                        'risk': ['security'] if n == 2 else [],
                        'depends': [],
                    }
                ),
                1_700_000_100 + n,
            )
            self.gh.add_issue(n, CARD, labels=labels + ('stage/review',), title='Card %d' % n)
            self.gh.land_spec(n)
            pr = self.gh.open_pr(n, head=('%d' % n) * 40)
            self.gh.set_checks(('%d' % n) * 40)
            self.gh.review(pr, 'bot-review', 'APPROVED')  # the building side's check
            if n == 2:
                self.gh.review(pr, 'bot-review2', 'APPROVED')  # and the planning side's review of the risky one
        body = self.body()
        owner = body.split('## Waiting for the owner')[1].split('**Done:**')[0]
        self.assertIn('plain, cleared and waiting for your approval together: #1', owner)
        self.assertIn('#2 Card 2: risky, cleared and waiting for your approval', owner)
        self.assertLess(body.index('## Waiting for the owner'), body.index('## Cards'))

    def test_a_card_the_runner_already_moved_to_human_is_still_listed_as_cleared_with_its_version(self):
        self.cfg['owner_approval'] = 'every'
        commit(
            self.root,
            'docs/tasks/1/task.json',
            json.dumps(
                {'id': '1', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true', 'risk': [], 'depends': []}
            ),
            1_700_000_101,
        )
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/human'), title='Card 1')
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1, head='1' * 40)
        self.gh.set_checks('1' * 40)
        self.gh.review(pr, 'bot-review', 'APPROVED')
        waiting = {'waiting': 'merge', 'waiting_pr': pr['number'], 'waiting_head': '1' * 40}
        self.gh.comment(1, 'Factory state\n<!-- factory-state %s -->' % json.dumps(waiting))
        owner = self.body().split('## Waiting for the owner')[1].split('**Done:**')[0]
        self.assertIn('plain, cleared and waiting for your approval together: #1', owner)

    def test_two_runs_with_no_change_write_once(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        writes = []
        real = self.gh.set_issue_body
        self.gh.set_issue_body = lambda n, b: writes.append(n) or real(n, b)
        out = []
        self.assertEqual(page.post(self.root, self.cfg, self.gh, out=out.append, readings=CLEAN), PAGE)
        page.post(self.root, self.cfg, self.gh, out=out.append, readings=CLEAN)
        self.assertEqual(writes, [PAGE])
        self.assertIn('unchanged', out[-1])
        data = json.loads((self.root / '.factory' / 'page.json').read_text())
        self.assertEqual([c['n'] for c in data['cards']], [1])
        land(self.root, '2')  # main moved: the page says so and is written again
        page.post(self.root, self.cfg, self.gh, out=out.append, readings=CLEAN)
        self.assertEqual(writes, [PAGE, PAGE])

    def test_the_first_line_names_the_main_version_it_read(self):
        sha = subprocess.run(
            ['git', '-C', str(self.root), 'rev-parse', 'refs/remotes/origin/main'], capture_output=True, text=True
        ).stdout.strip()
        first = self.body().splitlines()[0]
        self.assertIn(sha[:12], first)
        self.assertIn('main', first)

    def test_the_issue_is_the_one_named_in_the_config_on_main_not_one_found_by_author(self):
        self.gh.add_issue(9, 'decoy', labels=('factory-health',), title='Factory health')
        self.post()
        self.assertEqual(self.gh.issues_[9]['body'], 'decoy')
        self.assertIn('Written from the latest version of main', self.gh.issues_[PAGE]['body'])

    def test_without_a_named_issue_on_main_nothing_is_written(self):
        commit(self.root, '.factory/config.json', json.dumps({}), 1_700_000_100)
        with self.assertRaises(FactoryError) as e:
            self.post()
        self.assertIn('set-up again', str(e.exception))
        self.assertEqual(self.gh.issues_[PAGE]['body'], 'old page')

    def test_a_change_that_failed_once_and_passed_once_is_shown_as_unstable_with_both_results(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.statuses_['c' * 40] = [
            {
                'context': 'factory/unstable',
                'state': 'success',
                'description': 'unstable: failed once (test_cmd failed), passed once',
                'creator': {'login': self.gh.me},
            }
        ]
        body = self.body()
        self.assertIn('unstable: failed once (test_cmd failed), passed once', body)

    def test_a_card_the_owner_holds_leaves_the_owners_list_until_the_hold_runs_out(self):
        self.cfg.update(owner_approval='every', approval_source='records', owners=['olive'])
        self.cfg['approval_store'] = str(Path(tempfile.mkdtemp()) / 'records')
        self.cfg['accounts']['merger'] = 'bot-merge'
        commit(  # the store is read from main, as the merge job reads it
            self.root,
            '.factory/config.json',
            json.dumps({'page_issue': PAGE, 'approval_store': self.cfg['approval_store']}),
            1_700_000_050,
        )
        commit(
            self.root,
            'docs/tasks/1/task.json',
            json.dumps(
                {'id': '1', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true', 'risk': [], 'depends': []}
            ),
            1_700_000_100,
        )
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review'), title='Card 1')
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1, head='1' * 40)
        self.gh.set_checks('1' * 40)
        self.gh.review(pr, 'bot-review', 'APPROVED')
        approvals.Store(self.cfg['approval_store']).put(
            {
                'item': approvals.item('card', 1),
                'version': '1' * 40,
                'value': 'hold',
                'who': 'olive',
                'at': '2026-11-20T10:00:00Z',
                'via': 'page',
            }
        )
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-21T10:00:00Z'}):
            owner = self.body().split('## Waiting for the owner')[1].split('**Done:**')[0]
            self.assertNotIn('#1', owner.split('held by the owner')[0])
            self.assertIn('held by the owner', self.body())
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-25T10:00:00Z'}):
            owner = self.body().split('## Waiting for the owner')[1].split('**Done:**')[0]
        self.assertIn('#1', owner)  # past its deadline the card is a page item again

    def test_a_full_owner_list_says_the_queue_opens_nothing_more(self):
        for n in range(20, 25):
            self.gh.add_issue(n, CARD, labels=('factory', 'stage/human'))
        self.assertIn('The queue opens nothing more', self.body())

    def test_a_hold_past_its_deadline_is_an_item_for_the_owner_again(self):
        wave = {
            'tasks': [
                dict(id=i, title=i, goal='g', acceptance=['a'], paths=['src/%s/**' % i], risk=[], depends=d)
                for i, d in (('a', []), ('b', ['a']))
            ]
        }
        commit(self.root, 'docs/plan/w1.json', json.dumps(wave), 1_700_000_100)
        self.gh.add_issue(1, '## Goal\ng\n\n## Acceptance\n- a\n\nWave task: w1/a\n', author='runner-person')
        self.gh.issues_[1].update(state='closed', closed_at='2026-11-20T12:00:00Z')
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-20T13:00:00Z'}):
            self.assertNotIn('w1/b', self.body().split('## Cards')[0])
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-25T13:00:00Z'}):
            owner = self.body().split('**Done:**')[0]
        self.assertIn('w1/b', owner)
        self.assertIn('closed, and GitHub did not say by whom', owner)  # the page says what it knows, not "by hand"

    @mock.patch.object(pagerender, 'POST_LIMIT', 3500)  # the limit these two cuts were written for
    def test_the_owners_items_come_first_even_when_the_body_is_cut(self):
        for n in range(1, 60):
            self.gh.add_issue(n, CARD, labels=('factory', 'stage/spec'), title='Card %d %s' % (n, 'x' * 80))
        self.gh.add_issue(80, 'no sections', labels=('factory',), title='Needs the owner')  # not ready: a person
        body = self.body()
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertRegex(body, r'and \d+ more cards, left out to fit this page')  # what was cut says how much
        self.assertLess(body.index('#80'), body.index('## Cards'))
        self.assertIn('## Waiting for the owner', body.split('## Cards')[0])

    @mock.patch.object(pagerender, 'POST_LIMIT', 3500)
    def test_the_roadblocks_and_the_owners_items_are_never_cut_the_card_list_is_and_says_how_much(self):
        for n in range(10, 160):  # the card list is cut and says how much
            self.gh.add_issue(n, CARD, labels=('factory', 'stage/spec'), title='Card %d %s' % (n, 'x' * 90))
        self.gh.add_issue(300, 'no sections', labels=('factory',), title='Needs the owner')
        readings = {'failing': ['open_prs_over_2_days'], 'open_prs_over_2_days': [1, 2, 3], 'ok': False}
        body = self.body(readings)
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertRegex(body, r'and \d+ more cards, left out to fit this page')
        self.assertIn('A health measure is over its limit', body)  # the roadblocks are whole
        self.assertLess(body.index('#300'), body.index('## Cards'))
        self.assertLess(body.index('## Roadblocks'), body.index('## Cards'))
        self.assertIn('## Spec freshness', body)  # and nothing after the card list is lost either

    def test_each_card_shows_who_holds_it_attempts_wait_and_evidence_class(self):
        self.cfg['spec_review'] = 'always'
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        self.gh.comment(
            1,
            'Factory state\n<!-- factory-state %s -->'
            % json.dumps({'spec_fails': 2, 'wait_why': 'usage limit', 'wait_until': '2099-01-01T00:00:00Z'}),
        )
        pr = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        self.assertEqual(pr['head']['sha'], 'c' * 40)
        line = next(x for x in self.body().splitlines() if x.startswith('- #1 ') and '[spec]' in x)
        for part in ('spec_checker', 'attempts spec 2/3', 'waiting: usage limit', 'checks pass (machine)'):
            self.assertIn(part, line)


if __name__ == '__main__':
    unittest.main()
