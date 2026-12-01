"""factory adopt: the facts of a half-built project, and a factory that acts only on what it created."""

import copy
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_page import commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import flow, plan
from sfk.common import FactoryError


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


class Facts(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        plan.use_id_pattern('')  # the ids of the kit, whatever an earlier test left set
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(
            self.root,
            'docs/PLAN.md',
            'The plan. See `src/app.py` and `src/missing.py` and `https://x.example/a/b`.\n',
            1_700_000_000,
        )
        commit(self.root, 'src/app.py', 'x = 1\n', 1_700_000_000 + 10 * 3600)
        commit(self.root, 'src/more.py', 'y = 2\n', 1_700_000_000 + 11 * 3600)
        land(self.root, '7')

    def facts(self):
        return adopt.as_is(self.root, self.cfg, self.gh)

    def test_what_landed_comes_from_task_lines_and_older_work_is_listed_once(self):
        f = self.facts()
        self.assertEqual(f['landed'], ['7'])
        shas = [c['sha'] for c in f['before_adoption']['commits']]
        first = adopt.git(self.root, 'rev-list', '--max-parents=0', 'origin/main').stdout.split()[0][:12]
        self.assertIn(first, shas)  # the first commit has no Task: line
        self.assertNotIn(adopt.landed(self.gh, self.cfg, self.root, 'origin/main')['7'][:12], shas)

    def test_a_planning_document_has_its_size_and_how_far_it_is_behind_the_product(self):
        (doc,) = [d for d in self.facts()['documents'] if d['path'] == 'docs/PLAN.md']
        self.assertGreater(doc['bytes'], 10)
        self.assertGreaterEqual(doc['behind_hours'], 10)

    def test_a_document_that_names_a_file_the_code_lacks_is_listed_with_that_file(self):
        found = self.facts()['disagreements']
        self.assertEqual([(d['doc'], d['names']) for d in found], [('docs/PLAN.md', 'src/missing.py')])

    def test_two_documents_naming_one_id_are_two_records_and_each_keeps_its_own_state(self):
        # STATUS.md sorts before requirements.md and also names R-1: neither beats the other, they are never merged
        commit(self.root, 'docs/STATUS.md', '- R-1 in progress\n', 1_700_000_100)
        commit(self.root, 'docs/requirements.md', '- R-1 export the report (done)\n', 1_700_000_110)
        self.cfg['planning_docs'] = ['docs/*.md']
        got = {(r['doc'], r['served']) for r in self.facts()['requirements'] if r['id'] == 'R-1'}
        self.assertEqual(got, {('docs/requirements.md', True), ('docs/STATUS.md', False)})

    def test_two_documents_disagreeing_about_two_ids_say_both_ids(self):
        commit(self.root, 'docs/requirements.md', '- T2: done\n- T3: done\n', 1_700_000_100)
        commit(self.root, 'docs/status.md', '- T2: open\n- T3: open\n', 1_700_000_110)
        self.cfg['planning_docs'] = ['docs/*.md']
        (found,) = [d for d in self.facts()['disagreements'] if ' vs ' in d['doc']]
        self.assertEqual((found['count'], 'T2' in found['names'], 'T3' in found['names']), (1, True, True))

    def test_a_requirement_sentence_with_a_state_word_inside_is_not_a_disagreement(self):
        # 'mark a task as done' is what the requirement asks for, not its state
        commit(self.root, 'docs/requirements.md', '- T2 users can mark a task as done\n', 1_700_000_100)
        commit(self.root, 'docs/status.md', '| T2 | not started |\n', 1_700_000_110)
        self.cfg['planning_docs'] = ['docs/*.md']
        self.assertEqual([d for d in self.facts()['disagreements'] if 'T2' in d['names']], [])

    def test_a_document_names_files_the_way_a_document_does_and_only_a_missing_one_is_listed(self):
        # a name relative to the document's folder, a pattern, an absolute path and a home path are not missing
        commit(self.root, 'docs/img/a.png', 'x', 1_700_000_100)
        commit(
            self.root,
            'docs/PLAN.md',
            'See `./img/a.png`, `img/a.png`, `../src/app.py`, `src/*.py`, '
            '`/etc/app/conf.yml`, `~/notes/x.txt` and `src/gone.py`.\n',
            1_700_000_110,
        )
        found = [d['names'] for d in self.facts()['disagreements'] if d['doc'] == 'docs/PLAN.md']
        self.assertEqual(found, ['src/gone.py'])

    def test_a_key_shaped_name_in_a_document_is_not_copied_into_the_record(self):
        # the record must pass the kit's own scan
        key = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        commit(self.root, 'docs/PLAN.md', 'See `%s/conf.yml`.\n' % key, 1_700_000_110)
        self.assertNotIn(key, json.dumps(self.facts()))

    def test_a_gate_that_passes_once_and_fails_once_is_unstable_with_both_times(self):
        flag = Path(tempfile.mkdtemp()) / 'n'
        self.cfg['test_cmd'] = script('if [ -f "%s" ]; then exit 1; fi; touch "%s"' % (flag, flag))
        gate = self.facts()['gate']
        self.assertEqual([r['ok'] for r in gate['runs']], [True, False])
        self.assertTrue(gate['unstable'])
        self.assertTrue(all(isinstance(r['seconds'], float) for r in gate['runs']))

    def test_a_steady_gate_is_not_unstable_and_no_test_command_is_said_so(self):
        self.cfg['test_cmd'] = 'true'
        self.assertFalse(self.facts()['gate']['unstable'])
        self.cfg['test_cmd'] = ''
        self.assertIn('no test_cmd', self.facts()['gate']['note'])

    def test_the_tests_that_pass_today_are_the_must_keep_set(self):
        self.cfg['must_keep_cmd'] = script('echo test_a; echo test_b')
        self.assertEqual(self.facts()['must_keep']['tests'], ['test_a', 'test_b'])

    def test_an_open_pull_request_by_a_person_is_listed_as_not_ours_and_never_touched(self):
        mine = self.gh.open_pr(1)
        self.gh.comments_.setdefault(mine['number'], [])
        theirs = self.gh.open_pr(2, author='some-person')
        theirs['head']['ref'] = 'feature/their-work'
        self.gh.comments_.setdefault(theirs['number'], [])
        rows = {r['number']: r for r in self.facts()['open_pull_requests']}
        self.assertEqual((rows[101]['ours'], rows[102]['ours']), (True, False))
        self.assertEqual(rows[102]['author'], 'some-person')
        self.assertEqual(self.gh.statuses(theirs['head']['sha']), [])

    def test_the_first_wave_is_ordered_smallest_first(self):
        for n, size in ((1, 300), (2, 5), (3, 40)):
            pr = self.gh.open_pr(n)
            pr.update(additions=size, deletions=0)
            self.gh.comments_.setdefault(pr['number'], [])
        self.assertEqual([r['number'] for r in self.facts()['open_pull_requests']], [102, 103, 101])

    def test_the_same_facts_give_the_same_file(self):
        a = adopt.write(self.root, self.cfg, self.gh)
        b = adopt.write(self.root, self.cfg, self.gh)
        self.assertEqual((a, b), (True, False))
        self.assertEqual(json.loads((self.root / adopt.AS_IS).read_text())['landed'], ['7'])


class Ours(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()

    def issue(self, n, body, who):
        self.gh.add_issue(n, body)
        self.gh.issues_[n]['user'] = {'login': who}

    def test_only_a_task_branch_by_a_factory_account_is_created_by_the_factory(self):
        mine = self.gh.open_pr(1)
        person = self.gh.open_pr(2, author='some-person')
        odd = self.gh.open_pr(3)
        odd['head']['ref'] = 'feature/x'
        self.assertEqual(
            [adopt.created_by_factory(p, self.cfg, self.gh.login()) for p in (mine, person, odd)], [True, False, False]
        )

    def test_a_push_to_a_branch_the_factory_did_not_create_is_refused(self):
        self.gh.open_pr(1)
        adopt.refuse_foreign_branch(self.gh, self.cfg, 'task/1')
        for branch in ('feature/x', 'main', 'task/2.s'):
            self.gh.prs.append(
                {
                    'number': 9,
                    'head': {'ref': branch, 'sha': 'a' * 40},
                    'user': {'login': 'some-person'},
                    'state': 'open',
                }
            )
            with self.assertRaises(FactoryError):
                adopt.refuse_foreign_branch(self.gh, self.cfg, branch)

    def test_while_adopting_a_card_counts_only_if_the_queue_opened_it_or_it_is_trusted(self):
        self.cfg['project'] = 'existing'
        self.issue(1, 'by a person', 'some-person')
        self.issue(2, 'trusted', 'some-person')
        self.issue(3, 'x\n\nWave task: w1/a\n', self.gh.me)
        self.cfg['trusted_cards'] = [2]
        issues = self.gh.issues_all('factory')
        got = [i['number'] for i in adopt.cards(self.gh, self.cfg, issues)]
        self.assertEqual(got, [2, 3])

    def test_a_new_project_keeps_every_card(self):
        self.issue(1, 'by a person', 'some-person')
        self.assertEqual(len(adopt.cards(self.gh, self.cfg, self.gh.issues_all('factory'))), 1)

    def test_the_label_is_changed_when_open_issues_already_carry_it(self):
        self.assertEqual(adopt.safe_label(self.gh, self.cfg), ('factory', ''))
        self.issue(1, 'old process card', 'some-person')
        label, why = adopt.safe_label(self.gh, self.cfg)
        self.assertNotEqual(label, 'factory')
        self.assertIn('already carry', why)


class Machine(unittest.TestCase):
    """The machine pass on a project being adopted."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.Project, self.FEATURE = Project, FEATURE
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def machine(self, p):
        from sfk import mergejob

        for pr in p.gh.open_prs():
            if adopt.created_by_factory(pr, p.cfg(), p.gh.login()):
                for ctx in ('factory/scan', 'factory/test'):
                    if not p.gh.status_of(pr['head']['sha'], ctx):
                        p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        out = []
        return mergejob.machine_once(p.gh, p.cfg(), p.root, out=out.append), out

    def test_one_pass_over_a_pull_request_the_old_process_opened_posts_nothing_on_it(self):
        p = self.Project({'test_cmd': 'true', 'page_issue': 7, 'project': 'existing'}, files=self.FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        theirs = p.gh.open_pr(5, author='old-process-bot')
        theirs['head']['ref'] = 'feature/old-work'
        p.gh.comments_.setdefault(theirs['number'], [])
        before = (dict(p.gh.statuses_), {k: list(v) for k, v in p.gh.comments_.items()})
        lines, _ = self.machine(p)
        self.assertEqual(p.gh.statuses(theirs['head']['sha']), [])
        self.assertEqual(p.gh.comments_[theirs['number']], [])
        self.assertTrue(any('#105 not run: not created by the factory' in x for x in lines), lines)
        self.assertEqual(before[1][theirs['number']], [])

    def observing(self, **extra):
        p = self.Project(
            dict({'test_cmd': 'true', 'page_issue': 7, 'adoption': 'observe'}, **extra), files=self.FEATURE
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p

    def test_in_observe_mode_a_failing_grade_is_reported_truthfully_under_its_own_context_and_nothing_lands(self):
        p = self.observing()
        pr = p.pr('T1', {'src/other.txt': 'no feature file, so its accept fails\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        lines, _ = self.machine(p)
        head = pr['head']['sha']
        status = p.gh.status_of(head, 'factory/observe')
        self.assertEqual(status['state'], 'failure')
        self.assertTrue(status['description'].startswith('would have failed: '))
        self.assertIsNone(p.gh.status_of(head, 'factory/grader'))  # nothing under the grader's context
        self.assertNotIn('T1', p.landed())
        self.assertEqual(
            lines, ['#%d not run: observed: %s' % (pr['number'], status['description'].split(' (main')[0])]
        )

    def test_in_observe_mode_a_passing_grade_says_it_would_have_passed_and_still_nothing_lands(self):
        p = self.observing()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        status = p.gh.status_of(pr['head']['sha'], 'factory/observe')
        self.assertEqual((status['state'], status['description'].split(' (main')[0]), ('success', 'would have passed'))
        self.assertIsNone(p.gh.status_of(pr['head']['sha'], 'factory/grader'))
        self.assertNotIn('T1', p.landed())
        self.assertEqual(p.gh.merges, [])

    def test_an_observation_is_posted_once_per_head_and_main_not_every_pass(self):
        p = self.observing()
        pr = p.pr('T1', {'src/other.txt': 'x\n'})
        self.machine(p)
        n = len([s for s in p.gh.statuses(pr['head']['sha']) if s['context'] == 'factory/observe'])
        comments = len(p.gh.comments_.get(pr['number'], []))
        self.machine(p)
        self.assertEqual(len([s for s in p.gh.statuses(pr['head']['sha']) if s['context'] == 'factory/observe']), n)
        self.assertEqual(len(p.gh.comments_.get(pr['number'], [])), comments)

    def test_a_main_that_failed_once_and_passed_once_does_not_leave_an_observed_change_pending(self):
        flag = Path(tempfile.mkdtemp()) / 'flag'
        p = self.observing(test_cmd='test -f %s' % flag)  # main fails once, then passes
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        lines, _ = self.machine(p)
        self.assertIn('main red', lines[0])
        self.assertEqual(p.gh.status_of(head, 'factory/observe')['state'], 'pending')
        self.assertIsNone(p.gh.status_of(head, 'factory/grader'))  # while observing nothing is said under the grader
        flag.write_text('')
        for _ in range(2):
            lines, _ = self.machine(p)
        self.assertEqual(p.gh.status_of(head, 'factory/observe')['state'], 'success')  # the newest word is the real one
        cfg = p.cfg()  # and the runner, which reads exactly these statuses, sees the checks pass: the checker runs
        self.assertEqual(
            flow.checks_state([], p.gh.statuses(head), [], p.gh.login(), (), flow.gate_names(cfg)),
            'pass',
        )
        self.assertIn('would have passed', lines[0])

    def test_a_main_that_is_truly_red_still_holds_an_observed_change(self):
        p = self.observing(test_cmd='false')  # main fails, and fails again
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        for _ in range(3):
            lines, _ = self.machine(p)
        self.assertIn('main red', lines[0])
        self.assertEqual(p.gh.status_of(head, 'factory/observe')['state'], 'pending')

    def test_servers_that_fail_to_start_once_do_not_leave_an_observed_change_pending(self):
        from sfk import gateprofile, mergejob

        p = self.observing()
        head = p.pr('T1', {'src/feature.txt': 'done\n'})['head']['sha']
        real, failed = mergejob.grade, []

        def flaky(work, main_sha, rules, *a, **k):
            if rules.get('id') != 'main' and not failed:  # the change's own grade, the first time
                failed.append(1)
                raise gateprofile.NotRun('the test servers did not start (exit 1: refused)')
            return real(work, main_sha, rules, *a, **k)

        with mock.patch.object(mergejob, 'grade', flaky):
            first, _ = self.machine(p)
            self.assertIn('not run: the test servers did not start', first[0])
            self.assertIsNone(p.gh.status_of(head, 'factory/grader'))  # nothing is written there while observing
            for _ in range(2):
                self.machine(p)
        self.assertIsNone(p.gh.status_of(head, 'factory/grader'))
        cfg = p.cfg()
        self.assertEqual(flow.checks_state([], p.gh.statuses(head), [], p.gh.login(), (), flow.gate_names(cfg)), 'pass')

    def test_a_stale_not_run_word_on_a_change_that_would_fail_is_cleared_to_the_observations_own_state(self):
        p = self.observing()
        head = p.pr('T1', {'src/other.txt': 'no feature file, so its accept fails\n'})['head']['sha']
        p.gh.post_status(head, 'factory/grader', 'pending', 'not run: main red (main abc)')
        self.machine(p)
        self.assertEqual(p.gh.status_of(head, 'factory/observe')['state'], 'failure')
        self.assertEqual(p.gh.status_of(head, 'factory/grader')['state'], 'failure')  # never green beside a red one

    def test_a_not_run_word_left_under_the_grader_by_an_earlier_version_is_cleared_once_observed(self):
        p = self.observing()
        head = p.pr('T1', {'src/feature.txt': 'done\n'})['head']['sha']
        p.gh.post_status(
            head, 'factory/grader', 'pending', 'not run: main red (main abc)'
        )  # as an old version wrote it
        self.machine(p)
        self.assertEqual(p.gh.status_of(head, 'factory/grader')['state'], 'success')
        cfg = p.cfg()
        self.assertEqual(flow.checks_state([], p.gh.statuses(head), [], p.gh.login(), (), flow.gate_names(cfg)), 'pass')

    def test_in_enforce_mode_the_same_failing_grade_stops_it_under_the_graders_context(self):
        p = self.Project({'test_cmd': 'true', 'page_issue': 7}, files=self.FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/other.txt': 'no feature file\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/grader')['state'], 'failure')
        self.assertNotIn('T1', p.landed())

    def test_a_secret_the_scan_finds_while_observing_is_the_first_item_on_the_page(self):
        from sfk import page

        p = self.observing(checks_on='machine')
        token = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        pr = p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % token})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        status = p.gh.status_of(pr['head']['sha'], 'factory/observe')
        self.assertIn('privacy scan', status['description'])
        self.assertNotIn(token, status['description'])
        body = p.gh.issues_[7]['body']
        self.assertIn('looks like a secret', body)
        self.assertLess(body.index('looks like a secret'), body.index('## Waiting for the owner') + 200)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('looks like a secret', data['notes'][0])


class Runner(unittest.TestCase):
    """The runner leaves a branch the factory did not create alone."""

    def case(self, spec_landed, state='open'):
        from test_runner import CARD, RunnerTest, World, no_gate

        from sfk import runner

        seen = {}

        class Case(RunnerTest):
            def runTest(self):
                self.gh.add_issue(1, CARD)
                if spec_landed:
                    self.gh.land_spec(1)
                person = self.gh.open_pr(1, author='some-person', spec=not spec_landed)  # the card's own branch name
                person['user'] = {'login': 'some-person'}
                person['state'] = state
                world = World(self.gh)
                out = []
                for _ in range(3):
                    out += runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=no_gate)
                seen.update(ran=world.ran, out=out)

        case = Case()
        case.setUp()
        self.addCleanup(case.doCleanups)  # what its set-up patched is put back, whatever this test does next
        case.runTest()
        return seen

    def test_a_persons_open_pull_request_on_the_cards_spec_branch_launches_nothing_and_says_why(self):
        seen = self.case(spec_landed=False)
        self.assertEqual(seen['ran'], [])
        self.assertTrue(any('opened by' in x and 'some-person' in x for x in seen['out']), seen['out'])

    def test_a_persons_open_pull_request_on_the_cards_build_branch_launches_nothing_and_says_why(self):
        seen = self.case(spec_landed=True)
        self.assertEqual(seen['ran'], [])
        self.assertTrue(any('some-person' in x for x in seen['out']), seen['out'])

    def test_a_closed_pull_request_of_a_person_on_the_cards_branch_is_history_and_does_not_block_it(self):
        gh = FakeGitHub()
        old = gh.open_pr(1, author='old-dev')
        old['state'] = 'closed'
        self.assertEqual(adopt.foreign_branch(gh, copy.deepcopy(CFG), 'task/1'), '')

    def test_a_wait_on_a_foreign_branch_is_kept_in_the_cards_state_and_past_its_deadline_asks_the_owner(self):
        from datetime import datetime, timedelta, timezone

        from test_runner import CARD, RunnerTest, World, no_gate

        from sfk import flow, runner

        seen = {}

        class Case(RunnerTest):
            def runTest(self):
                self.gh.add_issue(1, CARD)
                world = World(self.gh)
                reason = 'task/1 was opened by someone else; the factory does not push to it'
                t0 = datetime(2030, 1, 1, tzinfo=timezone.utc)
                with mock.patch.object(adopt, 'foreign_branch', return_value=reason):
                    for minutes in (0, 5, self.cfg['wait_deadline_minutes'] + 10):
                        with mock.patch.dict(
                            os.environ,
                            {'FACTORY_NOW': (t0 + timedelta(minutes=minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')},
                        ):
                            seen.setdefault('out', []).extend(
                                runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=no_gate)
                            )
                            if minutes == 0:
                                _, seen['state0'] = flow.read_state(self.gh.comments(1), self.gh.login())
                _, seen['state'] = flow.read_state(self.gh.comments(1), self.gh.login())
                seen['ran'] = world.ran
                seen['stage'] = self.gh.stage(1)

        case = Case()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.runTest()
        self.assertEqual(seen['ran'], [])
        self.assertIn('someone else', seen['state0']['wait_why'])  # recorded in the card's state, not only a tick line
        self.assertEqual(seen['stage'], ['stage/human'])  # past the deadline the card is parked
        self.assertEqual(seen['state']['parked_why'], 'wait')

    def test_the_runners_own_guard_refuses_a_branch_a_person_has_a_pull_request_on(self):
        gh = FakeGitHub()
        gh.open_pr(1, author='some-person')
        self.assertIn('opened by someone else', adopt.foreign_branch(gh, copy.deepcopy(CFG), 'task/1'))
        self.assertEqual(
            adopt.foreign_branch(gh, copy.deepcopy(CFG), 'task/2'), ''
        )  # nobody's: the factory may create it


class Branches(unittest.TestCase):
    def test_the_factory_creates_task_plan_lessons_and_setup_branches_and_nothing_else(self):
        from sfk import flow

        for ok in ('task/12', 'task/12.s', 'task/12.r', 'plan/3', 'lessons/4', 'factory/setup'):
            self.assertTrue(flow.is_factory_branch(ok), ok)
        for bad in ('main', 'feature/x', 'task/', 'taskx/1', 'factory/other', 'plan', 'task/../x'):
            self.assertFalse(flow.is_factory_branch(bad), bad)

    def test_a_plan_branch_by_the_builder_is_created_by_the_factory(self):
        cfg = copy.deepcopy(CFG)
        mine = {'head': {'ref': 'plan/3'}, 'user': {'login': 'bot-build'}}
        theirs = {'head': {'ref': 'plan/3'}, 'user': {'login': 'some-person'}}
        self.assertTrue(adopt.created_by_factory(mine, cfg))
        self.assertFalse(adopt.created_by_factory(theirs, cfg))


class IdPattern(unittest.TestCase):
    def tearDown(self):
        from sfk import plan

        plan.use_id_pattern('')

    def test_a_task_id_is_a_card_number_whatever_the_projects_pattern(self):
        from sfk import tasks

        m = {'id': 'AB123', 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true'}
        self.assertEqual(tasks.manifest_problems(m), [])  # the default already takes letters and digits
        m['id'] = 'AB 123'
        self.assertTrue(tasks.manifest_problems(m))  # a project's own id pattern is for its requirements only

    def test_a_project_keeps_its_own_requirement_ids_and_a_bad_pattern_is_refused(self):
        from sfk import plan

        plan.use_id_pattern(r'REQ-\d+')
        self.assertEqual(
            [r[0] for r in plan.requirement_lines(plan.REQ_BEGIN + '\n- REQ-7: x\n- R-3: y\n' + plan.REQ_END + '\n')],
            ['REQ-7'],
        )
        with self.assertRaises(FactoryError):
            plan.use_id_pattern('(')

    def test_the_pattern_is_read_from_main(self):
        from sfk import mergejob

        self.assertIn('id_pattern', mergejob.RULE_KEYS)


class Documents(unittest.TestCase):
    def test_two_documents_that_give_one_id_two_states_are_listed(self):
        found = adopt.document_disagreements(
            {
                'docs/STATUS.md': '- T4: done\n- T5: open\n- T6 is blocked\n',
                'docs/PLAN.md': 'T4 is still open\nT5: open\nREQ-1 landed\n',
            }
        )
        self.assertEqual(
            [(d['doc'], d['names']) for d in found], [('docs/PLAN.md vs docs/STATUS.md', 'T4: open vs done')]
        )

    def test_documents_that_agree_or_name_no_state_are_not_listed(self):
        self.assertEqual(adopt.document_disagreements({'a.md': 'T1 done\n', 'b.md': 'T1: done\nT2 mentioned\n'}), [])


if __name__ == '__main__':
    unittest.main()
