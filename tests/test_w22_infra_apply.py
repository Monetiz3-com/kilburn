"""The apply of an approved infrastructure plan through the machine's pass: only the plan an owner approved, with
only the apply environment's secrets, a failed apply is one repair card, a cut-off apply is readable, production's
apply waits for the promote, and a halt stops plan and apply. The plan reader and the list of what needs a second yes
are stood in for (they are other modules); the account is a shell script."""

import json
import os
import shutil
import stat
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import apply as infra_apply
from infra import page as infra_page
from infra import words
from infra_stand_in import read, says, start  # noqa: F401
from test_mergejob import FEATURE

from helpers import sh
from repo_helpers import Project
from sfk import approvals, common, halts, infrarules, mergejob, page, release

CANARY = {'APPLY_KEY': 'apply-canary-value-111', 'PLAN_KEY': 'plan-canary-value-222'}


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


class Applied(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        tmp = Path(tempfile.mkdtemp())
        self.records, self.log, self.code = tmp / 'records', tmp / 'log', tmp / 'code'
        self.code.write_text('0')
        start(
            {
                'infra.plan': types.SimpleNamespace(read=read, words=says),
                'infra.lint': types.SimpleNamespace(problems=lambda tree, cfg: []),
            }
        )
        # the second yes is decided in the core (sfk/infrarules.py): the stand-in is put where apply reads it
        mock.patch.object(
            infrarules, 'needs_second_yes', lambda plan: ['the database orders'] * bool(plan['removed'])
        ).start()
        L = str(self.log)
        self.p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'approval_store': str(self.records),
                'owners': ['olive'],
                'infra_plan_cmd': 'echo "plan key=${PLAN_KEY:-none} apply=${APPLY_KEY:-none}" >> "%s"; '
                'cat infra/plan.json > "$FACTORY_INFRA_PLAN"' % L,
                'infra_apply_cmd': 'echo "apply key=${APPLY_KEY:-none} '
                'plan=${PLAN_KEY:-none} env=$FACTORY_RELEASE_ENV" >> "%s"; echo "boom ${APPLY_KEY}" >&2; '
                'cat "$FACTORY_INFRA_PLAN" > /dev/null; exit $(cat "%s")' % (L, self.code),
                'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
                'infra_backend': 's3://state/prod',
                'staging_cmd': script('echo staging >> "%s"' % L),
                'verify_cmd': script('true'),
                'production_cmd': script('echo production >> "%s"' % L),
                'secret_cmd': [
                    script('case "$1" in APPLY_KEY) echo %(APPLY_KEY)s;; PLAN_KEY) echo %(PLAN_KEY)s;; esac' % CANARY),
                    '{name}',
                ],
                'services': [
                    {'name': 'aws', 'for': 'infra', 'environment': 'infra-apply', 'secret': 'APPLY_KEY'},
                    {'name': 'awsr', 'for': 'infra', 'environment': 'infra-plan', 'secret': 'PLAN_KEY'},
                ],
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')

    def change(self, made, removed=0):
        return {'infra/plan.json': {'made': made, 'changed': 0, 'removed': removed}}

    def machine(self):
        for pr in self.p.gh.open_prs():
            self.p.gh.post_status(pr['head']['sha'], 'factory/scan', 'success', 'x')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def press(self, item, version):
        rec = {'item': item, 'version': version, 'value': 'approve', 'who': 'olive', 'via': 'page'}
        approvals.Store(self.records).put(dict(rec, at='2030-01-01T09:30:00Z'))

    def approve(self, *more):
        self.machine()
        (item,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.press(item['item'], item['version'])
        self.machine()
        return item['version']

    def approve_change(self, n):
        """The first yes of the plan of pull request n, among the rows the page offers."""
        self.machine()
        (item,) = [
            i for i in infra_page.items(self.p.gh, self.p.cfg(), self.p.root) if i['item'].startswith('infra/%d/' % n)
        ]
        self.press(item['item'], item['version'])
        self.machine()

    def land(self, made=1, removed=0):
        self.pr['state'] = 'closed'
        return self.p.main_commit('Infra change (#1)', self.change(made, removed))

    def lines(self, start):
        return [x for x in (self.log.read_text().splitlines() if self.log.exists() else []) if x.startswith(start)]

    def status(self, sha, context=infra_apply.CONTEXT):
        return self.p.gh.status_of(sha, context)

    def text(self):
        return json.dumps(self.p.gh.statuses_) + json.dumps(self.p.gh.comments_) + self.p.gh.issues_[7]['body']

    def test_a_plan_waiting_for_its_yes_counts_among_the_things_waiting_for_the_owner(self):
        self.machine()
        (item,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        cfg = dict(self.p.cfg(), owner_items_max=1)  # one thing waiting is the most the queue lets there be
        body, data = page.compute(self.p.root, cfg, self.p.gh, {'failing': [], 'ok': True})
        self.assertIn(item['item'], [i['item'] for i in data['waiting']])
        self.assertIn('2 items are waiting for you', body)  # the release and the plan
        self.press(item['item'], item['version'])
        self.machine()
        body, _ = page.compute(self.p.root, cfg, self.p.gh, {'failing': [], 'ok': True})
        self.assertIn('1 items are waiting for you', body)  # decided: the plan no longer counts

    def test_an_approved_plan_is_applied_before_staging_with_only_the_apply_secrets_and_none_shows(self):
        h = self.approve()
        self.assertEqual((self.lines('apply'), self.lines('staging')), ([], ['staging']))  # not landed yet
        sha = self.land()
        self.machine()
        self.assertEqual(self.lines('apply'), ['apply key=%s plan=none env=infra-apply' % CANARY['APPLY_KEY']])
        self.assertTrue(
            all('apply=none' in x for x in self.lines('plan'))
        )  # the plan's environment holds no apply secret
        self.assertTrue(all(CANARY['PLAN_KEY'] in x for x in self.lines('plan')))
        log = self.log.read_text().splitlines()
        self.assertLess(log.index(self.lines('apply')[0]), len(log) - 1)  # staging ran after the apply
        self.assertEqual(log[-1], 'staging')
        self.assertEqual(self.status(sha)['description'], 'applied ' + h[:12])
        self.assertEqual((self.p.root / '.factory/infra' / h / 'plan.bin').exists(), True)
        self.assertEqual(release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['state'], 'success')
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)  # applied once, not on every pass
        self.assertNotIn('canary', self.text())

    def test_nothing_is_applied_without_the_owners_record_of_that_exact_plan(self):
        self.machine()  # planned, never approved
        sha = self.land()
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        self.assertEqual(release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['state'], 'failure')
        self.assertIn(
            'has no yes from an owner', release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['description']
        )
        # a comment is never the approval
        (c,) = [x for x in self.p.gh.comments(1) if 'factory-infra-plan' in x['body']]
        h = c['body'].split()[-2]
        self.p.gh.comment(
            1, 'approved plan %s\n\n%s' % (h[:12], infra_page.MARK % ('approved', self.pr['head']['sha'], h))
        )
        self.machine()
        self.assertEqual(self.lines('apply'), [])

    def test_a_plan_changed_after_the_press_is_not_applied_and_the_old_press_does_not_cover_it(self):
        self.approve()
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(2), base='task/1')
        self.machine()  # the new plan is made, nobody approved it
        self.land(2)
        self.machine()
        self.assertEqual(self.lines('apply'), [])

    def test_a_kept_plan_that_was_changed_after_the_press_is_not_applied(self):
        h = self.approve()
        kept = self.p.root / '.factory/infra' / h / 'plan.bin'
        kept.write_text(json.dumps(self.change(9)['infra/plan.json']))
        sha = self.land()
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        self.assertIn(
            'is not the plan the owner approved',
            release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['description'],
        )

    def test_a_state_that_moved_is_refused_in_words_and_the_kept_plan_is_dropped(self):
        h = self.approve()
        self.code.write_text('3')
        sha = self.land()
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)
        said = words.MOVED
        self.assertIn('make the change again so that it is planned again', said)
        self.assertIn(said, self.status(sha)['description'])
        self.assertIn(said, release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['description'])
        self.assertIn(said, release.paused(self.p.gh, self.p.cfg(), self.p.root))  # said on the page's top
        self.assertFalse((self.p.root / '.factory/infra' / h / 'plan.bin').exists())
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)  # nothing is applied from a plan that is gone

    def test_a_failed_apply_opens_one_repair_card_for_a_run_of_failures_and_landings_wait(self):
        self.approve()
        self.code.write_text('1')
        sha = self.land()
        for _ in range(4):
            self.machine()
        self.assertEqual(len(self.lines('apply')), 2)  # tried, tried once more by itself, then the owner's press
        cards = [i for i in self.p.gh.issues_.values() if 'Staging fails' in (i.get('title') or '')]
        self.assertEqual(len(cards), 1)
        self.assertIn('landings are paused', release.paused(self.p.gh, self.p.cfg(), self.p.root))
        self.assertIn('the infrastructure apply failed', release.paused(self.p.gh, self.p.cfg(), self.p.root))
        self.assertEqual(len([x for x in self.lines('staging')]), 1)  # staging never ran after the failed apply
        self.assertNotIn('canary', self.text())  # the secret the command printed is withheld everywhere
        self.assertIn('withheld', self.status(sha)['description'])

    def test_a_kill_after_the_apply_and_before_its_status_is_readable_and_said_on_the_next_pass(self):
        self.approve()
        sha = self.land()
        real = release.post

        def killed(gh, s, context, state, text):
            if state == 'success' and context == infra_apply.CONTEXT:
                raise SystemExit('killed')
            return real(gh, s, context, state, text)

        with mock.patch.object(release, 'post', killed), self.assertRaises(SystemExit):
            self.machine()
        st = self.status(sha)
        self.assertEqual(st['state'], 'pending')
        self.assertRegex(st['description'], r'^applying [0-9a-f]{12}; was nothing$')
        self.machine()
        self.assertIn('stopped in the middle of applying plan', self.status(sha)['description'])
        self.assertEqual(self.status(sha)['state'], 'failure')

    def test_the_intent_names_the_previous_plans_hash(self):
        first = self.approve()
        sha = self.land()
        self.machine()
        self.assertEqual(self.status(sha)['description'], 'applied ' + first[:12])
        self.pr['state'] = 'open'
        sh('git', '-C', str(self.p.root), 'checkout', '-q', '--', '.')  # the page the machine wrote is not part of it
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(2), base='task/1')
        second = self.approve()
        self.pr['state'] = 'closed'
        sha2 = self.p.main_commit('Infra change (#1)', self.change(2))
        seen = []
        real = release.post
        with mock.patch.object(release, 'post', lambda g, s, c, st, t: (seen.append(t), real(g, s, c, st, t))[1]):
            self.machine()
        self.assertIn('applying %s; was %s' % (second[:12], first[:12]), seen)
        self.assertEqual(self.status(sha2)['description'], 'applied ' + second[:12])

    def press_as_owner(self, row):
        """The owner's yes through the owner's own command with the real checks, on a row the page offers now: the
        page's list is written where the command reads it, and the record is marked with the owner's key."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        with mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': str(folder)}), _paths.real_owner_checks():
            approvals.make_key(self.records)
            page = self.p.root / '.factory' / 'page.json'
            page.parent.mkdir(parents=True, exist_ok=True)
            page.write_text(json.dumps({'waiting': infra_page.items(self.p.gh, self.p.cfg(), self.p.root)}))
            approvals.write_local(self.p.cfg(), self.p.root, row['item'], row['version'], 'approve', 'olive')

    def test_a_change_that_needs_a_second_yes_is_applied_only_with_the_second_record(self):
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(0, 1), base='task/1')
        h = self.approve()
        (more,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)  # the second yes is offered after the first
        self.assertEqual(more['item'], 'infra/1/%s/data' % h)
        self.assertIn('Yes, remove the database orders: its data cannot be recovered', more['sentence'])
        sha = self.land(0, 1)
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        self.assertIn(
            'needs the second, separate yes',
            release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['description'],
        )
        (landed,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)  # landed: the row stays
        self.assertEqual(landed['item'], more['item'])
        self.assertIn('landed; its apply waits for your second yes', landed['sentence'])
        self.press_as_owner(landed)
        self.machine()
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)
        self.assertEqual(infra_page.items(self.p.gh, self.p.cfg(), self.p.root), [])

    def waiting_second_yes(self):
        """A change that needs the second yes, landed on the first alone; staging has failed once. Its version."""
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(0, 1), base='task/1')
        self.approve()
        sha = self.land(0, 1)
        self.machine()
        return sha

    def staged(self, sha):
        return (release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg()) or {}).get('description', '')

    def test_a_later_version_that_changes_no_infrastructure_does_not_bypass_a_waiting_apply(self):
        self.waiting_second_yes()
        later = self.p.main_commit('An ordinary change', {'src/other.txt': 'x'})
        self.machine()
        self.assertIn('needs the second, separate yes', self.staged(later))
        self.assertEqual((self.lines('apply'), self.lines('staging')), ([], ['staging']))  # nothing more was staged
        (row,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.press_as_owner(row)
        self.machine()
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)  # applied once, then the later version went on
        self.assertEqual(self.staged(later), 'verified')
        self.assertEqual(infra_page.items(self.p.gh, self.p.cfg(), self.p.root), [])

    def test_an_owners_yes_after_staging_failed_twice_is_the_retry(self):
        sha = self.waiting_second_yes()
        self.machine()
        self.machine()  # staging failed twice: the machine tries no more by itself
        self.assertTrue(self.staged(sha).startswith('failed (try 2)'), self.staged(sha))
        (row,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.press_as_owner(row)
        self.machine()
        self.assertEqual((len(self.lines('apply')), self.staged(sha)), (1, 'verified'))

    def test_the_row_of_a_waiting_change_stays_however_many_versions_come_after(self):
        self.waiting_second_yes()
        for n in range(25):
            self.p.main_commit('An ordinary change %d' % n, {'src/other.txt': str(n)})
        (row,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.assertIn('landed; its apply waits for your second yes', row['sentence'])

    def test_a_revert_of_a_change_that_was_never_applied_drops_the_row_and_stages(self):
        self.approve()
        self.land(1)
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)  # the first change is applied: the base
        self.pr = self.p.pr('2', self.change(0, 1), branch='task/2')
        self.approve()
        self.pr['state'] = 'closed'
        self.p.main_commit('Infra change (#2)', self.change(0, 1))
        self.machine()
        self.assertEqual(len(infra_page.items(self.p.gh, self.p.cfg(), self.p.root)), 1)
        back = self.p.main_commit('Revert "Infra change (#2)" (#3)', self.change(1))
        self.machine()
        self.assertEqual(infra_page.items(self.p.gh, self.p.cfg(), self.p.root), [])
        self.assertEqual((len(self.lines('apply')), self.staged(back)), (1, 'verified'))

    def test_a_change_that_was_reverted_and_landed_again_is_applied_once_and_the_reverted_one_never(self):
        self.approve()
        self.land(1)
        self.machine()  # the base is applied
        self.pr = self.p.pr('2', self.change(0, 1), branch='task/2')
        self.approve()
        self.pr['state'] = 'closed'
        self.p.main_commit('Infra change (#%d)' % self.pr['number'], self.change(0, 1))
        self.p.main_commit('Revert "Infra change" (#99)', self.change(1))
        self.pr = self.p.pr('4', self.change(0, 1), branch='task/4')
        self.approve()
        self.pr['state'] = 'closed'
        last = self.p.main_commit('Infra change (#%d)' % self.pr['number'], self.change(0, 1))
        self.machine()
        (row,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)  # one row: the reverted change is gone
        self.assertIn('change #%d' % self.pr['number'], row['title'])
        self.press_as_owner(row)
        self.machine()
        self.machine()
        self.assertEqual((len(self.lines('apply')), self.staged(last)), (2, 'verified'))  # the base, then the last

    def test_sixty_old_unplanned_infrastructure_commits_cost_no_read_of_github_the_second_time(self):
        self.approve()
        self.land(1)
        self.machine()
        for n in range(60):
            self.p.main_commit('Infra edit by hand (#%d)' % (100 + n), self.change(n + 5))
        tip = self.p.main_commit('An ordinary change', {'src/other.txt': 'x'})
        reads = []
        real = release.status_of
        with (
            mock.patch.object(release, 'status_of', lambda *a: reads.append('status') or real(*a)),
            mock.patch.object(self.p.gh, 'comments', lambda *a: reads.append('comments') or []),
        ):
            first = infra_apply.pending(self.p.gh, self.p.cfg(), self.p.root, tip)
            asked = len(reads)
            second = infra_apply.pending(self.p.gh, self.p.cfg(), self.p.root, tip)
        self.assertEqual((first, second), ([], []))
        self.assertGreater(asked, 60)
        self.assertEqual(len(reads) - asked, 1)  # the second walk asked only for the status that ends it

    def test_a_kept_answer_in_a_file_is_never_believed(self):
        self.waiting_second_yes()
        for name in ('applied', 'unplanned'):
            folder = self.p.root / '.factory' / 'infra' / 'seen'
            folder.mkdir(parents=True, exist_ok=True)
            for v in infra_apply.git(self.p.root, 'log', '--format=%H', '-3').stdout.split():
                (folder / v).write_text(name)
            later = self.p.main_commit('An ordinary change (%s)' % name, {'src/other.txt': name})
            self.machine()
            self.assertIn('needs the second, separate yes', self.staged(later))
            self.assertEqual(self.lines('apply'), [])

    def test_a_change_that_a_later_one_changes_the_same_files_of_is_superseded_and_never_applied(self):
        self.approve()
        self.land(1)
        self.machine()  # the base is applied
        self.pr = self.p.pr('2', self.change(0, 1), branch='task/2')
        self.approve()
        self.pr['state'] = 'closed'
        first = self.pr['number']
        self.p.main_commit('Infra change (#%d)' % first, self.change(0, 1))  # waits for its second yes
        self.pr = self.p.pr('3', self.change(2), branch='task/3')  # reverts it and carries an edit of its own
        self.approve_change(self.pr['number'])
        self.pr['state'] = 'closed'
        last = self.p.main_commit('Infra change (#%d)' % self.pr['number'], self.change(2))
        self.machine()
        self.machine()
        self.assertEqual((len(self.lines('apply')), self.staged(last)), (2, 'verified'))  # the base, then the last
        self.assertEqual(infra_page.items(self.p.gh, self.p.cfg(), self.p.root), [])

    def test_two_changes_planned_apart_and_landed_one_after_the_other_both_keep_their_rows(self):
        self.approve()
        self.land(1)
        self.machine()  # the base is applied
        first = self.p.pr('2', self.change(0, 1), branch='task/2')  # both are planned before either lands
        second = self.p.pr('3', self.change(0, 2), branch='task/3')
        self.approve_change(first['number'])
        self.approve_change(second['number'])
        first['state'] = second['state'] = 'closed'
        one = self.p.main_commit('Infra change (#%d)' % first['number'], self.change(0, 1))
        two = self.p.main_commit('Infra change (#%d)' % second['number'], self.change(0, 2))
        rows = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.assertEqual(len(rows), 2)  # the second was planned without the first's lines: the first is not superseded
        self.assertEqual(infra_apply.pending(self.p.gh, self.p.cfg(), self.p.root, two), [one, two])
        self.assertFalse(any('superseded' in r['sentence'] for r in rows))

    def test_the_row_of_a_change_says_which_older_one_it_supersedes(self):
        self.approve()
        self.land(1)
        self.machine()
        self.pr = self.p.pr('2', self.change(0, 1), branch='task/2')
        self.approve()
        self.pr['state'] = 'closed'
        first = self.pr['number']
        self.p.main_commit('Infra change (#%d)' % first, self.change(0, 1))
        self.pr = self.p.pr('3', self.change(0, 2), branch='task/3')  # needs its second yes too
        self.approve_change(self.pr['number'])
        self.pr['state'] = 'closed'
        self.p.main_commit('Infra change (#%d)' % self.pr['number'], self.change(0, 2))
        (row,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.assertIn('Change #%d is superseded by this one: nothing to approve for it.' % first, row['sentence'])
        self.assertIn('change #%d' % self.pr['number'], row['title'])

    def test_the_second_yes_is_not_offered_before_the_first(self):
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(0, 1), base='task/1')
        self.machine()
        (item,) = infra_page.items(self.p.gh, self.p.cfg(), self.p.root)
        self.assertEqual(item['item'], 'infra/1/%s' % item['version'])

    def test_production_starts_no_infrastructure_apply_and_still_runs_its_own_command(self):
        self.approve()
        sha = self.land()
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)
        self.assertEqual(self.lines('production'), [])
        self.machine()
        self.assertEqual(self.lines('production'), [])
        rec = {
            'item': 'release/%s/0' % sha[:12],
            'version': sha,
            'value': 'promote',
            'who': 'olive',
            'at': 'x',
            'via': 'page',
        }
        release.promote(self.p.gh, self.p.cfg(), self.p.root, rec, out=lambda *_: None)
        self.assertEqual(len(self.lines('apply')), 1)
        self.assertEqual(self.lines('production'), ['production'])
        self.assertIsNone(self.status(sha, infra_apply.CONTEXT + '-production'))
        self.assertNotIn('infra-apply-production', self.text())

    def test_a_halted_merge_job_plans_and_applies_nothing_and_lifted_it_does(self):
        self.approve()
        self.land()
        halt = common.merge_halt_file(self.p.root)
        halt.parent.mkdir(parents=True, exist_ok=True)
        halt.write_text('halted by a test')
        before = self.log.read_text()
        self.machine()
        self.assertEqual(self.log.read_text(), before)
        halts.lift(self.p.gh, self.p.cfg(), self.p.root, 'lander')  # the owner's lift
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)

    def control(self, item, value, at, version='1'):
        rec = {'item': item, 'version': version, 'value': value, 'who': 'olive', 'via': 'page', 'at': at}
        approvals.Store(self.records).put(rec)

    def test_the_owners_pause_of_the_team_plans_and_applies_nothing_and_resumed_it_does(self):
        self.control('control/team', 'pause', '2030-01-01T09:10:00Z')
        self.machine()  # the change is not planned while the team is paused
        self.assertEqual(self.lines('plan'), [])
        self.control('control/team', 'resume', '2030-01-01T09:20:00Z')
        h = self.approve()
        sha = self.land()
        self.control('control/team', 'pause', '2030-01-01T09:40:00Z')
        before = self.log.read_text()
        self.machine()
        self.assertEqual(self.log.read_text(), before)  # no apply, and no staging
        self.assertIsNone(release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg()))
        self.control('control/team', 'resume', '2030-01-01T09:50:00Z')
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)
        self.assertEqual(self.status(sha)['description'], 'applied ' + h[:12])

    def test_the_owners_hold_of_the_plan_stops_its_apply_and_approving_again_lifts_it(self):
        h = self.approve()
        item = 'infra/1/%s' % h
        self.control(item, 'hold', '2030-01-01T09:40:00Z', h)
        self.assertEqual(infra_page.offered(self.p.gh, self.p.cfg(), self.p.root)[item]['values'], ['approve', 'hold'])
        self.land()
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        rec = {
            'item': item,
            'version': h,
            'value': 'approve',
            'who': 'olive',
            'via': 'page',
            'at': '2030-01-01T09:50:00Z',
        }
        approvals.Store(self.records).put(rec)
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)

    def test_a_plan_file_that_is_a_link_to_a_credential_file_is_never_kept(self):
        secret = Path(tempfile.mkdtemp()) / 'credentials'
        secret.write_text(
            '{"made": 1, "changed": 0, "removed": 0, "key": "aws-credential-value-999"}'
        )  # a plan to the reader
        rules = dict(self.p.rules, infra_plan_cmd='ln -sf "%s" "$FACTORY_INFRA_PLAN"' % secret)
        p = Project(rules, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('1', self.change(1), branch='task/1')
        p.gh.post_status(pr['head']['sha'], 'factory/scan', 'success', 'x')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        st = p.gh.status_of(pr['head']['sha'], infra_page.CONTEXT)
        self.assertEqual(st['state'], 'failure')
        self.assertFalse((p.root / '.factory/infra').exists())
        self.assertNotIn('aws-credential-value-999', json.dumps(p.gh.statuses_) + p.gh.issues_[7]['body'])

    def test_an_apply_with_no_apply_command_or_a_change_outside_infra_does_nothing(self):
        self.approve()
        self.p.main_commit('Other change (#1)', {'src/x.txt': 'x'})
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        self.assertEqual(
            infra_apply.once(self.p.gh, dict(self.p.cfg(), infra_apply_cmd=''), self.p.root, 'a' * 40, 'staging'), ''
        )


if __name__ == '__main__':
    unittest.main()
