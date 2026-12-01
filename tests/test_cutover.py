"""One lander while a project is adopted, and the cut-over."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from adoption import cutover
from onboarding import setup

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import mergejob
from sfk.common import FactoryError


@slow
class Lander(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.Project, self.FEATURE = Project, FEATURE
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def machine(self, p):

        for pr in p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not p.gh.status_of(pr['head']['sha'], ctx):
                    p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)

    def project(self, **rules):
        p = self.Project(dict({'test_cmd': 'true', 'page_issue': 7}, **rules), files=self.FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p

    def test_with_lander_old_an_approved_change_is_labelled_for_the_old_queue_and_not_merged(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        lines = self.machine(p)
        self.assertNotIn('T1', p.landed())
        self.assertEqual(p.gh.merges, [])
        self.assertIn(('label', pr['number'], ('ready-to-merge',)), p.gh.log)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('#%d passed: ready, handed to the old queue' % pr['number']), lines)

    def test_it_is_labelled_once_not_every_pass(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        pr['labels'] = [{'name': 'ready-to-merge'}]  # GitHub now shows the label on the change
        self.machine(p)
        self.assertEqual([x for x in p.gh.log if x[0] == 'label'], [('label', pr['number'], ('ready-to-merge',))])

    def test_with_no_old_queue_label_nothing_hands_it_over_and_nothing_merges(self):
        p = self.project(lander='old')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertNotIn('T1', p.landed())

    def test_after_the_cut_over_the_machine_lands(self):
        p = self.project(lander='factory', old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertIn('T1', p.landed())

    def test_protect_refuses_to_run_while_the_old_queue_lands(self):
        cfg = dict(copy.deepcopy(CFG), lander='old')
        with self.assertRaises(FactoryError) as e:
            setup.protect(cfg, apply=True, out=lambda *_: None, gh=FakeGitHub())
        self.assertIn('lander is old', str(e.exception))


@slow
class Cutover(unittest.TestCase):
    def setUp(self):
        from test_page import commit

        self.commit = commit
        self.tmp, self.root = repo_with_origin()
        self.gh = FakeGitHub()
        self.gh.add_issue(7, 'old page', labels=('factory-page',), title='Page')
        self.cfg = copy.deepcopy(CFG)
        self.settings = {
            'old_queue_label': 'ready-to-merge',
            'old_queue_workflow': 'Old queue',
            'old_agent_accounts': ['old-agent'],
        }
        self.on_main(lander='old', approval_source='review')
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['old/ci', 'factory/grader']}}
        self.lines = []

    def on_main(self, **settings):
        """The rules as they are on main: what the machine reads, and what the checklist must judge."""
        body = dict(
            {'page_issue': 7, 'accounts': {'runner': self.cfg['accounts']['runner']}}, **dict(self.settings, **settings)
        )
        self.commit(self.root, '.factory/config.json', json.dumps(body), 1_800_000_000)

    def go(self, step=None):
        return cutover.run(self.gh, self.cfg, self.root, step, out=self.lines.append)

    def main(self):
        return (
            __import__('subprocess')
            .run(['git', '-C', str(self.root), 'rev-parse', 'origin/main'], capture_output=True, text=True)
            .stdout.strip()
        )

    def mark(self):
        (c,) = [c for c in self.gh.comments(7) if c['body'].startswith(cutover.MARK)]
        return json.loads(c['body'][len(cutover.MARK) :].split(' -->')[0])

    def full_protection(self):
        """The protection the factory asks for, as GitHub reads it back."""

        want = mergejob.protection(mergejob.rules_config(self.root, 'origin/main', self.cfg))
        checks = want['required_status_checks']
        return {
            'required_status_checks': {'strict': checks['strict'], 'contexts': checks['contexts']},
            'required_pull_request_reviews': dict(want['required_pull_request_reviews']),
            'enforce_admins': {'enabled': want['enforce_admins']},
            'restrictions': {'users': [{'login': self.cfg['accounts'].get('merger')}], 'teams': [], 'apps': []},
        }

    def test_it_prints_the_way_back_before_it_starts(self):
        self.go()
        self.assertIn('The way back', self.lines[0])

    def test_step_three_is_refused_while_step_two_is_not_true(self):
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'in_progress'}]
        self.go()  # step 1: frozen (no change carries the label)
        self.assertEqual(self.go(), 1)  # step 2: the old queue's run is still going
        with self.assertRaises(FactoryError) as e:
            self.go(step=3)
        self.assertIn('step 3 cannot be checked: step 2 is not true yet', str(e.exception))

    def test_a_step_is_recorded_on_github_before_the_next_is_checked_and_a_false_one_stays(self):
        pr = self.gh.open_pr(1)
        pr['labels'] = [{'name': 'ready-to-merge'}]
        self.assertEqual(self.go(), 0)
        self.assertIn('step 1 is not true yet', self.lines[-1])
        pr['labels'] = []
        self.assertEqual(self.go(), 1)
        self.assertEqual(self.mark()['done'][0]['step'], 1)
        self.assertFalse((self.root / '.factory' / 'cutover.json').exists())  # nothing the owner needs is a local file

    def mark_comment(self):
        return [c for c in self.gh.comments(7) if c['body'].startswith(cutover.MARK)][0]['id']

    def test_a_mark_whose_latest_edit_is_someone_elses_is_not_the_factorys_word(self):
        self.cfg['accounts']['merger'] = self.gh.me  # the machine's own account writes the mark
        cutover.save(self.gh, self.cfg, self.root, {'done': [1, 2]})
        cutover.save(self.gh, self.cfg, self.root, {'done': [1, 2, 3]})  # its own edit: still the factory's
        self.assertEqual(cutover.load(self.gh, self.cfg, self.root)['done'], [1, 2, 3])
        self.gh.edits.setdefault(self.mark_comment(), []).append(
            'a-person-with-write-access'
        )  # the same author, another editor
        self.assertEqual(cutover.load(self.gh, self.cfg, self.root)['done'], [])

    def test_a_foreign_edit_followed_by_the_factorys_own_write_is_believed_again(self):
        self.cfg['accounts']['merger'] = self.gh.me
        cutover.save(self.gh, self.cfg, self.root, {'done': [1]})
        self.gh.edits.setdefault(self.mark_comment(), []).append('a-person-with-write-access')
        self.assertEqual(cutover.load(self.gh, self.cfg, self.root)['done'], [])
        cutover.save(self.gh, self.cfg, self.root, {'done': [1, 2]})  # the machine writes the whole body again
        self.assertEqual(cutover.load(self.gh, self.cfg, self.root)['done'], [1, 2])

    def test_a_mark_the_factory_edited_over_a_thousand_times_is_still_believed(self):
        self.cfg['accounts']['merger'] = self.gh.me
        cutover.save(self.gh, self.cfg, self.root, {'done': [1]})
        self.gh.edits[self.mark_comment()] = [self.gh.me] * 1500  # its own edits, past what the history can list
        self.assertEqual(cutover.load(self.gh, self.cfg, self.root)['done'], [1])

    def test_a_second_computer_sees_the_same_checklist_state(self):
        self.go()
        other_root = Path(tempfile.mkdtemp()) / 'other'
        __import__('subprocess').run(['git', 'clone', '-q', str(self.tmp / 'origin.git'), str(other_root)], check=True)
        self.lines.clear()
        self.assertEqual(len(cutover.load(self.gh, self.cfg, other_root)['done']), 1)  # the same state, read there
        cutover.run(self.gh, self.cfg, other_root, None, out=self.lines.append)
        self.assertNotIn('The way back', ' '.join(self.lines))  # it did not start again

    def test_the_whole_checklist_in_order(self):
        sha = self.main()
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'in_progress'}]
        self.assertEqual(self.go(), 1)  # 1 done
        self.assertEqual(self.go(), 1)  # 2: the old queue's run is still going
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        self.assertEqual(self.go(), 2)
        self.gh.open_pr(2, author='old-agent')
        self.assertEqual(self.go(), 2)  # 3: the old agents still have an open change
        self.gh.prs.clear()
        self.assertEqual(self.go(), 3)
        self.assertEqual(self.go(), 4)  # 4: the version is written down
        self.assertEqual(self.mark()['version'], self.main() if self.main() == sha else sha)
        self.assertEqual(self.go(), 4)  # 5: approval_source on main is still review
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.assertEqual(self.go(), 5)
        self.assertEqual(self.go(), 5)  # 6: the protection still requires old/ci
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['factory/grader']}}
        self.assertEqual(self.go(), 6)
        self.assertEqual(self.go(), 6)  # 7: lander on main is still old
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        self.assertEqual(self.go(), 7)
        self.assertEqual(self.go(), 7)  # 8: main is not protected the way the factory needs it
        self.assertIn('main is protected the way the factory needs it', self.lines[-1])
        self.gh.protection = lambda branch: self.full_protection()
        self.assertEqual(self.go(), 8)
        self.go()
        self.assertIn('every step is done', self.lines[-1])

    def test_every_refusal_of_the_cut_over_says_the_way_back_once(self):
        way = cutover.WAY_BACK
        refused = []

        def go(step=None):
            before = len(self.lines)
            got = self.go(step)
            said = self.lines[before:]
            if any('is not true yet' in x or 'not true any more' in x for x in said):
                refused.append(said)
            return got

        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'in_progress'}]
        go()
        go()  # step 2 refuses: the old queue's run is still going
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        for _ in range(3):
            go()
        go()  # step 5 refuses (approval_source on main is still review)
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        go()
        go()  # step 7 refuses: lander on main is still old
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        go()
        go()  # step 8 refuses: main is not protected the way the factory needs
        self.assertTrue(len(refused) >= 4, refused)
        for said in refused:
            self.assertEqual(sum(way in x for x in said), 1, said)
        with self.assertRaises(FactoryError) as e:
            self.go(step=9)  # a step beyond the next one cannot be checked
        self.assertIn(way, str(e.exception))

    def test_steps_five_and_seven_judge_main_not_the_local_file(self):
        self.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        for _ in range(4):
            self.go()
        self.cfg['approval_source'] = 'records'  # set locally only: the machine does not read it
        self.assertEqual(self.go(), 4)
        self.assertIn('approval_source on main', self.lines[-1])
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.assertEqual(self.go(), 5)
        self.gh.protection = lambda branch: {'required_status_checks': {'contexts': ['factory/grader']}}
        self.go()
        self.cfg['lander'] = 'factory'  # local only
        self.assertEqual(self.go(), 6)
        self.assertIn('lander on main is still old', self.lines[-1])

    def test_a_step_with_nothing_named_is_done_only_when_the_owner_has_said_there_is_none(self):
        del self.settings['old_queue_label']
        self.on_main(lander='old')
        self.assertEqual(self.go(), 0)  # nothing was named, and nobody said there is none: it is not passed in silence
        self.assertIn('nobody has said there is none', self.lines[-1])
        self.assertIn('cutover --none label', self.lines[-1])
        with mock.patch('sys.stdin.isatty', return_value=True):
            cutover.say_none(self.gh, self.cfg, self.root, 'label', ask=lambda q: 'there is no old label')
        self.assertEqual(self.go(), 1)
        self.assertIn('you said there is none', self.lines[-1])

    def test_the_word_that_there_is_none_is_typed_at_a_terminal_and_exact(self):
        self.on_main(lander='old')
        self.go()
        for tty, typed in ((False, 'there is no old label'), (True, 'yes')):
            with mock.patch('sys.stdin.isatty', return_value=tty), self.assertRaises(FactoryError):
                cutover.say_none(self.gh, self.cfg, self.root, 'label', ask=lambda q, t=typed: t)
        self.assertNotIn('none', self.mark())

    def test_the_word_that_there_is_none_is_refused_inside_an_agents_run(self):
        self.on_main(lander='old')
        self.go()
        with (
            mock.patch.dict('os.environ', {'FACTORY_AGENT_RUN': '1'}),
            mock.patch('sys.stdin.isatty', return_value=True),
        ):
            with self.assertRaises(FactoryError):
                cutover.say_none(self.gh, self.cfg, self.root, 'label', ask=lambda q: 'there is no old label')
        self.assertNotIn('none', self.mark())

    def test_without_a_page_issue_the_record_has_nowhere_to_live_and_it_says_so(self):
        self.commit(self.root, '.factory/config.json', json.dumps({'lander': 'old'}), 1_800_000_100)
        with self.assertRaises(FactoryError) as e:
            self.go()
        self.assertIn('run set-up again', str(e.exception))


class Frozen(Lander):
    """Once the old queue is frozen the machine hands nothing to it, until the cut-over is done."""

    def test_after_step_one_an_approved_change_is_held_not_labelled_for_the_old_queue(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        cfg = dict(p.cfg(), old_queue_label='ready-to-merge')
        cutover.run(p.gh, cfg, p.root, out=lambda *_: None)  # step 1: nothing carries the label yet
        lines = self.machine(p)
        self.assertEqual([x for x in p.gh.log if x[0] == 'label'], [])
        self.assertNotIn('T1', p.landed())
        self.assertEqual(len(lines), 1)  # ready, and held: not a failure, and it says why it is held
        self.assertTrue(lines[0].startswith('#%d passed: ready, ' % pr['number']), lines)

    def held(self):
        p = self.project(
            lander='old', old_queue_handover=True, old_queue_label='ready-to-merge', cutover_deadline_minutes=60
        )
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        return p, pr

    def test_a_record_that_cannot_be_read_holds_the_change_and_says_why_it_never_sends_it_to_the_old_queue(self):
        p, pr = self.held()
        broken = FactoryError('the page issue is gone')
        with mock.patch.object(cutover, 'load', side_effect=broken):
            lines = self.machine(p)
        self.assertEqual([x for x in p.gh.log if x[0] == 'label'], [])
        status = p.gh.status_of(pr['head']['sha'], 'factory/merge')
        self.assertEqual(status['state'], 'pending')
        self.assertIn('the cut-over record cannot be read', status['description'])
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('#%d passed: ready, ' % pr['number']), lines)

    def test_a_change_held_past_the_deadline_is_the_pages_first_item_not_a_quiet_wait(self):
        from sfk import page

        p, pr = self.held()
        cutover.run(p.gh, dict(p.cfg(), old_queue_label='ready-to-merge'), p.root, out=lambda *_: None)  # step 1
        self.machine(p)
        status = p.gh.status_of(pr['head']['sha'], 'factory/merge')
        self.assertTrue(status['description'].startswith('held: '))
        p.gh.statuses_[pr['head']['sha']][0]['created_at'] = '2030-01-01T09:00:00Z'
        readings = {'failing': [], 'ok': True}
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T09:30:00Z'}):
            _, early = page.compute(p.root, p.cfg(), p.gh, readings)
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T11:00:00Z'}):
            body, late = page.compute(p.root, p.cfg(), p.gh, readings)
        self.assertEqual([x for x in early['notes'] if 'held' in x], [])
        self.assertIn('1 change held: the cut-over is at step 2 since 2030-01-01T09:00:00Z', late['notes'])
        self.assertIn('1 change held: the cut-over is at step 2', body)

    def test_before_the_cut_over_starts_it_is_labelled_as_before(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertIn(('label', pr['number'], ('ready-to-merge',)), p.gh.log)


if __name__ == '__main__':
    unittest.main()
