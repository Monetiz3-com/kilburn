"""Each attack goes through the entry a person or the loop uses and fails when its
guarded line is removed."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from management import choicewords
from reporting import pagerender
from test_release import script
from test_w14_adopt import project

from fake import REQ_MIN, FakeGitHub  # noqa: F401  (puts scripts/ on the path)
from repo_helpers import failing_server
from sfk import mergejob, page, release
from sfk.common import FactoryError, git


class AD15MarksAreReadByTheMachineOnly(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        tmp = Path(tempfile.mkdtemp())
        self.p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(tmp / 'records'),
                'staging_cmd': script('exit 1'),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            }
        )

    def test_a_staging_mark_by_the_runner_is_not_believed(self):
        p = self.p
        main = p.main_commit('x')
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        runner.post_status(main, release.STAGING, 'success', 'verified')
        p.gh.me = 'bot-merge'
        self.assertIsNone(release.status_of(p.gh, main, release.STAGING, p.cfg()))
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, data = page.compute(p.root, p.cfg(), runner, {'failing': [], 'ok': True})
        self.assertEqual([i for i in data['waiting'] if i['item'].startswith('release/')], [])

    def test_with_no_merger_account_no_mark_is_believed_and_config_says_why(self):
        from sfk.common import config_problems

        p = self.p
        main = p.main_commit('x')
        cfg = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], merger=''))
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        runner.post_status(main, release.STAGING, 'success', 'verified')
        self.assertIsNone(release.status_of(runner, main, release.STAGING, cfg))
        _, data = page.compute(p.root, cfg, runner, {'failing': [], 'ok': True})
        self.assertEqual([i for i in data['waiting'] if i['item'].startswith('release/')], [])
        self.assertTrue(any('No machine account is named' in x for x in config_problems(cfg)))

    def test_a_status_with_no_creator_is_not_the_machines_when_no_merger_is_named(self):
        from adoption import cutover

        p = self.p
        main = p.main_commit('x')
        cfg = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], merger=''))
        pr = p.gh.open_pr(6)
        for sha, ctx, text in (
            (main, release.STAGING, 'verified'),
            (pr['head']['sha'], 'factory/merge', 'ready; lands after the cut-over'),
        ):
            p.gh.post_status(sha, ctx, 'success', text)
            p.gh.statuses_[sha][0]['creator'] = None  # GitHub's null for a deleted account
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        self.assertIsNone(release.status_of(runner, main, release.STAGING, cfg))
        self.assertEqual(cutover.held_changes(runner, cfg), [])
        _, data = page.compute(p.root, cfg, runner, {'failing': [], 'ok': True})
        self.assertEqual([i for i in data['waiting'] if i['item'].startswith('release/')], [])

    def test_held_changes_are_seen_whoever_computes_the_page(self):
        from adoption import cutover

        p = self.p
        pr = p.gh.open_pr(5)
        p.gh.me = 'bot-merge'
        p.gh.post_status(pr['head']['sha'], 'factory/merge', 'pending', 'ready; lands after the cut-over')
        runner = copy.copy(p.gh)
        runner.me = 'runner-person'
        self.assertEqual(cutover.held_changes(runner, p.cfg()), [pr['number']])


class AD16HealthOnTheCommandLineCountsOnlyWhatTheFactoryCreated(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def health(self, p):
        import io
        import json
        import os
        from contextlib import redirect_stdout

        import factory

        out = io.StringIO()
        env = {'FACTORY_ROOT': str(p.root), 'FACTORY_NOW': '2027-01-20T00:00:00Z'}
        with mock.patch.dict(os.environ, env), redirect_stdout(out):
            with (
                mock.patch.object(factory, 'load_config', return_value=dict(p.cfg(), repo='acme/widgets')),
                mock.patch.object(factory, 'ready', lambda c: c),
                mock.patch.object(factory, 'runner_gh', lambda c, p=p: p.gh),
            ):
                factory.main(['health'])
        return json.loads(out.getvalue())['merged_branches_not_pruned']

    def merged(self, p, n, ref, author):
        from sfk.common import git as sh

        sh(p.root, 'push', '-q', 'origin', 'HEAD:refs/heads/' + ref)
        here = {'full_name': 'acme/widgets'}
        pr = p.gh.open_pr(n, author=author)
        pr.update(
            state='closed',
            merged_at='2026-11-01T00:00:00Z',
            head={'sha': 'b' * 40, 'ref': ref, 'repo': here},
            base={'ref': 'main', 'repo': here},
            created_at='2026-11-01T00:00:00Z',
            additions=1,
            deletions=0,
        )
        return pr

    def test_a_branch_of_the_old_process_merged_long_ago_is_not_ours_to_prune(self):
        p = project({})
        self.merged(p, 1, 'feature/old-process', 'a-person')
        self.assertEqual(self.health(p), [])

    def test_a_branch_with_a_persons_open_pull_request_is_not_unpruned(self):
        p = project({})
        self.merged(p, 2, 'task/2', 'bot-build')
        here = {'full_name': 'acme/widgets'}
        p.gh.open_pr(3, author='a-person').update(
            head={'sha': 'c' * 40, 'ref': 'task/2', 'repo': here},
            base={'ref': 'main', 'repo': here},
            created_at='2027-01-19T00:00:00Z',
            additions=1,
            deletions=0,
        )
        self.assertEqual(self.health(p), [])

    def test_a_factory_branch_merged_long_ago_and_left_is_still_counted(self):
        p = project({})
        self.merged(p, 4, 'task/4', 'bot-build')
        self.assertEqual(self.health(p), ['task/4'])


class AD26ALaterSecretIsNotHiddenByAnEarlierLandedFinding(unittest.TestCase):
    OTHER = 'ghp_' + 'Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4J3i2'

    def test_a_second_secret_landed_by_the_old_queue_is_a_second_line(self):
        from test_w14_adopt import AD26ASecretIsNotForgottenWhenTheOldQueueLandsIt as base

        t = base()
        base.setUp(t)
        t.observed_then_landed_by_the_old_queue()
        t.machine()
        t.p.main_commit('landed by the old queue too', {'src/other.txt': 'token = %s\n' % self.OTHER})
        t.machine()
        shown = [n for n in t.data()['first'] if 'secret' in n]
        self.assertEqual(len(shown), 2, t.data()['first'])


class AD27TheRunnersPageSaysTheFactoryIsStoppedToo(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def test_checks_on_the_runner_with_refused_rules_on_main_the_runners_page_says_stopped(self):
        import json

        from sfk import runner

        p = project({'checks_on': 'runner'})
        local = p.cfg()
        on_main = json.loads((p.root / '.factory/config.json').read_text())
        p.main_commit('a bad change', {'.factory/config.json': dict(on_main, risk_policy={'security': 'nonsense'})})
        runner.after_pass(p.gh, local, p.root, out=lambda *_: None)
        body = p.gh.issues_[7]['body']
        self.assertIn('The factory is stopped', body)
        self.assertIn('risk_policy must map labels', body)


class AD31ThePageSaysMainWasNotTested(unittest.TestCase):
    def test_services_down_with_a_change_open_the_page_says_main_was_not_tested(self):
        import tempfile

        tmp = Path(tempfile.mkdtemp())
        p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(tmp / 'records'),
                **failing_server(script('echo "database down" >&2; exit 3')),
            }
        )
        self.addCleanup(mock.patch.stopall)
        p.pr('T1', {'src/feature.txt': 'done\n'})
        for _ in range(3):
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('main was not tested: the test servers did not start (db said database down)', data['first'])


class AD37AnOrdinaryCardGetsAnAgentRunAfterTheCutOver(unittest.TestCase):
    def tick(self, finished, author='carol', perm='write'):
        import os

        from adoption import cutover
        from test_runner import CARD, World, no_gate

        from sfk import agents, runner

        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root).start()
        mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)).start()
        mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None).start()
        mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None).start()
        p = project({'project': 'existing', 'adoption': 'enforce', 'lander': 'factory', 'test_cmd': 'true'})
        gh, cfg = p.gh, p.cfg()
        gh.me = cfg['accounts']['runner']
        gh.add_issue(1, CARD, author=author)
        gh.perms[author] = perm
        if finished:
            cutover.save(gh, cfg, p.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        world = World(gh)
        for _ in range(3):
            runner.tick(gh, cfg, p.root, launch=world.launch, gate=no_gate)
        return world.ran

    def test_after_the_cut_over_a_card_a_person_with_write_access_opened_gets_an_agent_run(self):
        self.assertTrue(self.tick(True))

    def test_before_the_cut_over_it_does_not(self):
        self.assertEqual(self.tick(False), [])

    def test_a_person_without_write_access_never_gets_one(self):
        self.assertEqual(self.tick(True, author='mallory', perm='none'), [])


class AD30TheStandingLineWhileObserving(unittest.TestCase):
    def test_observing_with_no_open_change_the_page_still_says_so(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'adoption': 'observe', 'checks_on': 'machine'})
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('the factory is only observing; the old process decides', data['notes'])

    def test_not_observing_there_is_no_such_line(self):
        self.addCleanup(mock.patch.stopall)
        p = project({})
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertNotIn('the factory is only observing; the old process decides', data['notes'])


class AD27TheSettingsOnMainAreGarbled(unittest.TestCase):
    def test_truncated_json_on_main_in_runner_mode_the_page_says_stopped(self):
        from sfk import runner

        self.addCleanup(mock.patch.stopall)
        p = project({'checks_on': 'runner'})
        local = p.cfg()
        p.main_commit('garbled', {'.factory/config.json': '{"page_issue": 7, "lander": '})
        runner.after_pass(p.gh, local, p.root, out=lambda *_: None)
        body = p.gh.issues_[7]['body']
        self.assertIn('The factory is stopped', body)
        self.assertIn('not valid JSON', body)


class AD31TheRunnersOwnMarkAndALongReason(unittest.TestCase):
    def setUp(self):
        import tempfile

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())

    def rules(self, **more):
        return dict(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
            },
            **more,
        )

    def test_a_long_first_line_is_cut_by_github_and_still_said(self):
        long = 'connection to the database was refused because the container is still pulling'
        p = project(self.rules(**failing_server(script('echo "%s layers" >&2; exit 3' % long))))
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(
            any(x.startswith('main was not tested: the test servers did not start (') for x in data['first'])
        )

    def test_where_the_runner_tests_main_the_runners_own_mark_is_read(self):
        from sfk import gates

        p = project(
            self.rules(checks_on='runner', merge_mode='person', **failing_server(script('echo down >&2; exit 3')))
        )
        p.gh.me = p.cfg()['accounts']['runner']
        git(p.root, 'fetch', '-q', 'origin', 'main')
        gates.main_red(p.gh, p.cfg(), p.root, p.gh.login())
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('main was not tested: the test servers did not start (db said down)', data['first'])


class AnEmptyAccountBelievesNothing(unittest.TestCase):
    def test_a_merge_whose_gate_marks_have_no_creator_is_not_a_landing_when_no_runner_is_named(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'test_cmd': 'true'})
        cfg = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], runner=''))
        pr = p.gh.open_pr(5)
        pr.update(state='closed', merged_at='2026-11-01T00:00:00Z', base={'ref': 'main'})
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok')
            p.gh.statuses_[pr['head']['sha']][0]['creator'] = None  # GitHub's null for a deleted account
        _, data = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})
        self.assertEqual(data['landed'], [])


class AD31NoOneIsBelievedWhenTheAccountIsNotNamed(unittest.TestCase):
    def test_a_main_mark_with_no_creator_says_nothing_on_both_paths(self):
        self.addCleanup(mock.patch.stopall)
        for rules, account in (
            ({'checks_on': 'machine'}, 'merger'),
            ({'checks_on': 'runner', 'merge_mode': 'person'}, 'runner'),
        ):
            p = project(dict(rules, test_cmd='true'))
            cfg = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], **{account: ''}))
            main = git(p.root, 'rev-parse', 'refs/remotes/origin/main').stdout.strip()
            p.gh.post_status(main, mergejob.MAIN, 'pending', 'main x not tested: the test servers did not start (down)')
            p.gh.statuses_[main][0]['creator'] = None
            _, data = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})
            self.assertEqual([x for x in data['first'] if 'not tested' in x], [], account)


AGENTS = (
    'bot-build',
    'bot-review',
    'bot-review2',
)  # the builder's, the reviewers' accounts: never believed for a record


class AgentAccountsAreNeverBelievedForARecord(unittest.TestCase):
    def forge(self, gh, who, n, body):
        was, gh.me = gh.me, who
        gh.comment(n, body)
        gh.me = was

    def test_a_cut_over_record_from_an_agent_account_freezes_nothing(self):
        import json
        import os

        from adoption import cutover

        self.addCleanup(mock.patch.stopall)
        for who in AGENTS + ('runner-person',):
            mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
            p = project({'project': 'existing', 'adoption': 'enforce', 'lander': 'factory', 'test_cmd': 'true'})
            p.gh.add_issue(9, 'Task: 9\n\nGoal: a thing', labels=('factory',), title='A card', author='carol')
            p.gh.perms['carol'] = 'write'
            done = [{'step': i + 1} for i in range(len(cutover.STEPS))]
            self.forge(p.gh, who, 7, cutover.MARK + json.dumps({'done': done}) + ' -->')
            _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
            self.assertEqual(9 in [c['n'] for c in data['cards']], who == 'runner-person', who)

    def test_a_findings_mark_from_an_agent_account_hides_no_secret(self):
        from adoption import adopt
        from test_w14_adopt import AD26ASecretIsNotForgottenWhenTheOldQueueLandsIt as base

        for who in AGENTS:
            t = base()
            base.setUp(t)
            self.forge(t.p.gh, who, 7, adopt.FINDINGS + '{"found": {}, "handled": ["pr1"]} -->')
            pr = t.p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % t.TOKEN})
            for ctx in ('factory/scan', 'factory/test'):
                t.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
            t.machine()
            self.assertTrue(any('secret' in n for n in t.data()['first']), who)
            mock.patch.stopall()


class AD28OnlyTheRunnersOpeningLineCounts(unittest.TestCase):
    def graded(self, who):
        from adoption import adopt

        self.addCleanup(mock.patch.stopall)
        p = project({'project': 'existing', 'adoption': 'enforce', 'lander': 'factory', 'test_cmd': 'true'})
        p.gh.add_issue(4, 'Task: 4', labels=('factory',), title='A card')
        head = p.branch('task/4', {'src/feature.txt': 'done\n'})
        pr = p.gh.open_task_pr('task/4', head, 'Change.\n\nTask: 4\n\nUnproven: nothing.\n')
        was, p.gh.me = p.gh.me, who
        p.gh.comment(4, 'Factory: opened #%d.\n\n%s%d -->' % (pr['number'], adopt.OPENED, pr['number']))
        p.gh.me = was
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return bool(p.gh.statuses(head))

    def test_an_opening_line_from_any_other_account_makes_the_pull_request_nobodys_to_grade(self):
        for who in AGENTS:
            self.assertFalse(self.graded(who), who)

    def test_the_runners_own_opening_line_does_(self):
        self.assertTrue(self.graded('runner-person'))


class AD29ANewerUnrecordedPullRequestDoesNotTakeTheCardsOwn(unittest.TestCase):
    def test_the_card_keeps_the_pull_request_the_runner_recorded(self):
        import test_runner
        from adoption import adopt

        from sfk import flow
        from sfk import runner as runner_mod

        r = test_runner.RunnerTest('test_a_failed_tick_is_logged_and_the_loop_goes_on_with_backoff')
        r.setUp()
        self.addCleanup(r.doCleanups)
        r.cfg['project'] = 'existing'
        r.cfg['trusted_cards'] = [1]
        r.gh.add_issue(1, test_runner.CARD)
        r.gh.land_spec(1)
        r.gh.comment(1, runner_mod.state_body({'ledger': 1}))
        for spec in r.gh.prs_for_branch(flow.spec_branch(1)):
            r.gh.comment(1, 'Factory: opened #%d.\n\n%s%d -->' % (spec['number'], adopt.OPENED, spec['number']))
        w = test_runner.World(r.gh)
        r.ticks(w, 2)  # the builder opens the card's pull request, and the runner records it
        built = [x for x in r.gh.prs if x['head']['ref'] == flow.branch(1)]
        self.assertTrue(built and adopt.recorded_opening(r.gh, built[-1], r.cfg))
        for state in ('closed', 'open'):  # a person using the builder's account opens a newer one on the card's branch
            stray = r.gh.open_pr(1, author=r.cfg['accounts']['builder'], head='9' * 40, body='Task: 1\n')
            stray['number'] = built[-1]['number'] + 50 + (state == 'open')
            stray['state'] = state
            r.ticks(w, 3)
            _, st = flow.read_state(r.gh.comments(1), r.gh.login())
            self.assertNotEqual(st.get('parked_why'), 'closed', state)
            last = r.gh.comments(1)[-1]['body']
            self.assertIn('waiting for a person to merge PR #%d' % built[-1]['number'], last, (state, last))
            stray['state'] = 'merged_away'


class TheNoMachineAccountLineSaysWhy(unittest.TestCase):
    def test_marks_exist_and_no_machine_account_is_named_the_page_says_what_to_do(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'test_cmd': 'true'})
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # the machine's account leaves its marks
        cfg = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], merger=''))
        _, data = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})
        said = [x for x in data['first'] if 'No machine account is named' in x]
        self.assertEqual(len(said), 1, data['first'])
        self.assertIn('name the login the machine runs as', said[0])
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if 'No machine account is named' in x], [])


class DoctorSaysTheSameAboutTheMachineAccount(unittest.TestCase):
    def test_doctor_names_the_missing_machine_account_where_a_machine_runs(self):
        import copy

        from onboarding import setup

        from fake import CFG
        from sfk.common import NO_MACHINE

        for more, said in (({'merge_mode': 'job'}, True), ({'checks_on': 'machine'}, True), ({}, False)):
            lines = []
            setup.doctor(dict(copy.deepcopy(CFG), **more), out=lines.append)
            self.assertEqual(any(' '.join(NO_MACHINE) in x for x in lines), said, more)


class W17FiveAForgedCutOverStepFreezesNothingAndProtectStillRefuses(unittest.TestCase):
    def test_each_agent_account_as_the_forger(self):
        import io
        import json
        import os
        from contextlib import redirect_stderr, redirect_stdout

        import factory
        from adoption import cutover

        from sfk.common import FactoryError

        self.addCleanup(mock.patch.stopall)
        for who in AGENTS:
            p = project({'lander': 'old', 'test_cmd': 'true'})
            was, p.gh.me = p.gh.me, who
            p.gh.comment(7, cutover.MARK + json.dumps({'done': [{'step': i + 1} for i in range(6)]}) + ' -->')
            p.gh.me = was
            _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
            self.assertEqual([x for x in data['first'] + data['notes'] if 'cut-over is at step' in x], [], who)
            said = io.StringIO()
            with (
                mock.patch.dict(os.environ, {'FACTORY_ROOT': str(p.root)}),
                redirect_stdout(said),
                redirect_stderr(said),
            ):
                with (
                    mock.patch.object(factory, 'load_config', return_value=p.cfg()),
                    mock.patch.object(factory, 'ready', lambda c: c),
                    mock.patch.object(factory, 'runner_gh', lambda c, p=p: p.gh),
                ):
                    try:
                        code = factory.main(['protect', '--apply'])
                    except FactoryError as e:
                        code = str(e)
            self.assertIn('lander is old', str(code) + said.getvalue(), who)


class W17SevenTheOldQueuesLabelBelongsToOneVersion(unittest.TestCase):
    def handed(self, files=None, risk=False, test_cmd='true'):
        self.addCleanup(mock.patch.stopall)
        rules = {'lander': 'old', 'old_queue_handover': True, 'old_queue_label': 'ready-to-merge', 'test_cmd': test_cmd}
        p = project(rules, files)
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        if risk:
            p.gh.review(pr, 'bot-review2', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertIn('handed to the old queue', lines[0])
        self.assertIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0]['labels']])
        return p, pr

    def test_a_new_head_loses_the_label_in_the_same_pass_and_the_machine_says_so(self):
        p, pr = self.handed()
        new = p.branch('task/T1', {'src/feature.txt': 'done\n', 'src/evil.py': 'x\n'}, base='task/T1')
        p.gh.push(pr, new)
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(new, ctx, 'success', 'runner gate')
        said = []
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0]['labels']])
        self.assertIn('took the old queue label ready-to-merge off', ' '.join(said))

    def test_a_halted_pass_takes_it_off_a_new_head_too(self):
        from sfk.common import merge_halt_file

        p, pr = self.handed()
        new = p.branch('task/T1', {'src/feature.txt': 'done\n', 'src/evil.py': 'x\n'}, base='task/T1')
        p.gh.push(pr, new)
        merge_halt_file(p.root).write_text('a tree mismatch\n')  # the merge job is halted: pass_once never runs
        said = []
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0]['labels']])
        self.assertIn('took the old queue label ready-to-merge off', ' '.join(said))

    def test_settings_on_main_that_are_refused_take_it_off_a_new_head_too(self):
        import json

        from sfk.common import SettingsRefused
        from sfk.mergejob import CONFIG

        p, pr = self.handed()
        new = p.branch('task/T1', {'src/feature.txt': 'done\n', 'src/evil.py': 'x\n'}, base='task/T1')
        p.gh.push(pr, new)
        cfg = p.cfg()  # the local settings, read before main's are spoilt
        p.main_commit('a typo in the settings', {CONFIG: json.dumps({'risk_policy': {'security': 'bogus'}})})
        said = []
        with self.assertRaises(SettingsRefused):
            mergejob.machine_once(p.gh, cfg, p.root, out=said.append)
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0]['labels']])
        self.assertIn('took the old queue label ready-to-merge off', ' '.join(said))

    def test_a_failing_main_takes_it_off_a_new_head_too(self):
        broken = Path(tempfile.mkdtemp()) / 'broken'
        p, pr = self.handed(test_cmd=script('test ! -f "%s"' % broken))
        new = p.branch('task/T1', {'src/feature.txt': 'done\n', 'src/evil.py': 'x\n'}, base='task/T1')
        p.gh.push(pr, new)
        p.main_commit('a new main', {'src/other.txt': 'x\n'})  # main moved: it is tested again, and it fails
        broken.write_text('')
        said = []
        lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertIn('main red', ' '.join(lines + said))
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0].get('labels', [])])
        self.assertIn('took the old queue label ready-to-merge off', ' '.join(said))

    def test_a_dismissed_approval_loses_it_too(self):
        from test_mergejob import manifest

        p, pr = self.handed(manifest('T1', ['src/**'], 'true', risk=['security']), risk=True)
        p.gh.reviews_[pr['number']].clear()  # the approvals are dismissed
        said = []
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertNotIn('ready-to-merge', [x['name'] for x in p.gh.open_prs()[0]['labels']])
        self.assertIn('took the old queue label ready-to-merge off', ' '.join(said))


class W17ThirtySevenABuildersObserveStatusRewritesNothing(unittest.TestCase):
    def test_the_machines_own_observation_stays_whatever_an_agent_account_posts_after_it(self):
        from test_w14_adopt import AD26ASecretIsNotForgottenWhenTheOldQueueLandsIt as base

        for who in AGENTS:
            t = base()
            base.setUp(t)
            pr = t.p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % t.TOKEN})
            for ctx in ('factory/scan', 'factory/test'):
                t.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
            t.machine()
            was, t.p.gh.me = t.p.gh.me, who
            t.p.gh.post_status(pr['head']['sha'], 'factory/observe', 'success', 'would have passed (main x)')
            t.p.gh.me = was
            data = t.data()
            self.assertTrue(any('would have failed because' in n for n in data['notes']), (who, data['notes']))
            self.assertFalse(any('would have passed' in n for n in data['notes']), who)
            self.assertTrue(any('secret' in n for n in data['first']), who)
            mock.patch.stopall()


class W17ThirtyOneTheAsIsRecordHoldsNoSecret(unittest.TestCase):
    def test_a_token_in_an_old_commit_subject_is_not_copied_into_the_record(self):
        import os
        import subprocess

        from adoption import adopt
        from test_page import ID, PAGE, commit

        from fake import CFG
        from helpers import repo_with_origin
        from sfk import leaks

        self.addCleanup(mock.patch.stopall)
        token = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        _, root = repo_with_origin()
        commit(root, '.factory/config.json', '{"page_issue": %d}' % PAGE, 1_700_000_000)
        (root / 'src').mkdir(exist_ok=True)
        (root / 'src/app.py').write_text('x = 1\n')
        for args in (
            ['add', 'src/app.py'],
            ['commit', '-q', '-m', 'fix the deploy with token %s' % token],
            ['push', '-q', 'origin', 'HEAD:main'],
            ['fetch', '-q', 'origin'],
        ):
            subprocess.run(['git', '-C', str(root)] + args, env=dict(os.environ, **ID), check=True, capture_output=True)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=lambda *_: None)
            text = (root / adopt.AS_IS).read_text()
            self.assertNotIn(token, text)
            self.assertEqual(leaks.scan_text(text, leaks.terms(root), leaks.engine(cfg)), [])
        self.assertNotIn('fix the deploy', text)  # no commit text is kept at all


class W17FifteenALandedPlanIsNotUnverified(unittest.TestCase):
    def test_a_plan_card_whose_landing_is_its_dot_p_task_id_is_done(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'test_cmd': 'true'})
        p.main_commit('Plan change (#5)\n\nTask: 4.p\n', {'notes.txt': 'x\n'})
        p.gh.add_issue(4, 'Task: 4', labels=('factory', 'stage/done'), title='Plan card')
        p.gh.issues_[4]['state'] = 'closed'
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertNotIn('labelled done but not on main', body)
        self.assertEqual([c['stage'] for c in data['cards'] if c['n'] == 4], ['done'])


class W17ThirtyFourTheOldQueueIsNamedByItsFile(unittest.TestCase):
    def cutover(self):
        import test_cutover

        c = test_cutover.Cutover('test_step_three_is_refused_while_step_two_is_not_true')
        c.setUp()
        self.addCleanup(mock.patch.stopall)
        c.settings['old_queue_workflow'] = 'old-queue.yml'  # the file name, as set-up records it
        c.on_main(lander='old')
        return c

    def test_a_run_in_progress_of_that_workflow_holds_step_two(self):
        c = self.cutover()
        run = {'name': 'Old queue', 'path': '.github/workflows/old-queue.yml', 'status': 'in_progress'}
        c.gh.workflow_runs = lambda s: [run]
        c.go()  # step 1: frozen
        self.assertEqual(c.go(), 1)
        self.assertIn('a run of old-queue.yml is still going', c.lines[-1])
        run['status'] = 'completed'
        self.assertEqual(c.go(), 2)

    def test_the_workflow_file_is_a_leftover_by_its_file_name_too(self):
        from adoption import cutover

        from sfk.mergejob import rules_config

        c = self.cutover()
        c.commit(c.root, '.github/workflows/old-queue.yml', 'on: pull_request\njobs: {}\n', 1_800_000_001)
        c.on_main(lander='factory')
        cutover.save(c.gh, c.cfg, c.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        self.assertTrue(
            any(
                'old-queue.yml' in what
                for what, _ in cutover.leftovers(c.gh, rules_config(c.root, 'refs/remotes/origin/main', c.cfg), c.root)
            )
        )


class W17ThirtySixHandoverWithNoLabelSaysSo(unittest.TestCase):
    def test_the_approved_change_is_held_and_the_page_says_what_is_missing(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'lander': 'old', 'old_queue_handover': True, 'old_queue_label': '', 'test_cmd': 'true'})
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('its label is not named' in x for x in data['first']), data['first'])


class W17SixtySevenAdoptSettles(unittest.TestCase):
    def test_after_the_record_is_merged_a_second_adopt_proposes_nothing(self):
        import os

        from adoption import adopt
        from test_page import PAGE, commit

        from fake import CFG, FakeGitHub
        from helpers import repo_with_origin

        self.addCleanup(mock.patch.stopall)
        _, root = repo_with_origin()
        commit(root, '.factory/config.json', '{"page_issue": %d}' % PAGE, 1_700_000_000)
        commit(root, 'src/app.py', 'x = 1\n', 1_700_000_100)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        gh.pushed['main'] = {'.factory/config.json': '{"page_issue": %d}' % PAGE}
        said = []
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=said.append, builder=gh)
            self.assertEqual(len(gh.created_prs), 1, said)
            commit(root, adopt.AS_IS, gh.pushed[gh.created_prs[0]['head']][adopt.AS_IS], 1_700_000_200)  # merged
            gh.prs[-1].update(state='closed', merged_at='2026-11-22T00:00:00Z')
            said.clear()
            adopt.run(root, cfg, gh, out=said.append, builder=gh)
        self.assertEqual(len(gh.created_prs), 1, said)  # nothing more to propose
        self.assertIn('adopt: .factory/as-is.json unchanged', said)


class W17SixtySixSixtyEightSeventyOne(unittest.TestCase):
    def test_71_the_plan_rounds_the_owner_reads_are_the_setting(self):
        import copy

        from fake import CFG
        from sfk import flow

        cfg = dict(copy.deepcopy(CFG), plan_rounds_notice=2)
        st = {'parked_why': 'plan', 'parked': 'spec'}
        self.assertIn('after 2 checked rounds', flow.park_reason(st, 4, cfg))
        self.assertIn('after 2 checked rounds', choicewords.choices_text(4, st, cfg))

    def test_68_adopt_does_not_record_a_main_it_could_not_fetch(self):
        import os

        from adoption import adopt
        from test_page import PAGE, commit

        from fake import CFG, FakeGitHub
        from helpers import repo_with_origin
        from sfk.common import FactoryError, git

        self.addCleanup(mock.patch.stopall)
        _, root = repo_with_origin()
        commit(root, '.factory/config.json', '{"page_issue": %d}' % PAGE, 1_700_000_000)
        git(root, 'remote', 'set-url', 'origin', str(root / 'gone'))
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}), self.assertRaises(FactoryError):
            adopt.run(root, cfg, gh, out=lambda *_: None)
        self.assertFalse((root / adopt.AS_IS).exists())

    def test_66_a_refused_settings_pull_request_names_no_other_command(self):
        from onboarding import publish

        class NoMain:
            def prs_for_branch(self, branch):
                return []

            def branch_sha(self, name):
                return None

        with self.assertRaises(FactoryError) as caught:
            publish.open_settings_pr(NoMain(), 'main', [], lambda *_: None)
        self.assertNotIn('set-up', str(caught.exception))
        self.assertIn('run the same command again', str(caught.exception))


class W17EightAndThirtyThreeTheCutOverEndsObserving(unittest.TestCase):
    def test_lander_factory_with_adoption_still_observe_is_not_the_last_step(self):
        import test_cutover

        c = test_cutover.Cutover('test_step_three_is_refused_while_step_two_is_not_true')
        c.setUp()
        self.addCleanup(mock.patch.stopall)
        c.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        c.gh.protection = lambda branch: c.full_protection()
        c.on_main(lander='factory', adoption='observe', approval_source='records', approval_store='/var/records')
        for _ in range(10):
            done = c.go()
        self.assertLess(done, 8, c.lines[-3:])
        self.assertIn('adoption', c.lines[-1])


class W17SixtyThreeARouteParameterIsNotAnUnfinishedMarker(unittest.TestCase):
    def problems(self, line):
        from test_plan import PRD, plan_dir

        from sfk import plan

        return plan.check(plan_dir(**{plan.PRD: PRD.replace('## Later', line + '\n\n## Later')}))

    def test_a_route_parameter_is_fine(self):
        self.assertEqual(
            [p for p in self.problems('GET /products/<name> returns one product') if 'unfinished' in p], []
        )

    def test_a_marker_that_asks_for_a_name_is_still_refused(self):
        for line in ('<name of the product>', '<fill in the price>', '<describe it>', '<write the goal>'):
            self.assertTrue(any('unfinished' in p for p in self.problems(line)), line)


class W17ThirtyTwoAnOldAgentIsNotTheOwner(unittest.TestCase):
    def test_set_up_refuses_an_old_agents_account_as_the_approving_owner(self):
        import test_wizard
        from onboarding import wizard

        from sfk.common import FactoryError

        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        answers = dict(
            test_wizard.NINE, project='existing', old_agent_accounts='old-agent[bot]', owners='old-agent[bot]'
        )
        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                t.root, out=lambda *_: None, answers=answers, env={}, prove=lambda *a: [], gh=(FakeGitHub(),) * 2
            )
        self.assertIn('owners', str(caught.exception))
        self.assertIn('old-agent[bot]', str(caught.exception))


class W17FortySixTheHandOverIsAQuestion(unittest.TestCase):
    def written(self, **answers):
        import json

        import test_wizard

        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.run_(dict(test_wizard.NINE, project='existing', old_queue_label='ready-to-merge', **answers))
        return json.loads((t.root / '.factory' / 'config.json').read_text())

    def machine(self, handover):
        self.addCleanup(mock.patch.stopall)
        p = project({'lander': 'old', 'old_queue_handover': handover, 'old_queue_label': 'ready-to-merge'})
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return lines[0], [x['name'] for x in p.gh.open_prs()[0].get('labels', [])]

    def test_the_answer_is_stored_as_the_setting_and_no_is_the_default(self):
        self.assertIs(self.written(old_queue_handover='y').get('old_queue_handover'), True)
        self.assertFalse(self.written(old_queue_handover='n').get('old_queue_handover', False))
        self.assertFalse(self.written().get('old_queue_handover', False))

    def test_yes_hands_over_and_no_waits_for_the_cut_over(self):
        said, labels = self.machine(True)
        self.assertIn('handed to the old queue', said)
        self.assertIn('ready-to-merge', labels)
        said, labels = self.machine(False)
        self.assertIn('lands after the cut-over', said)
        self.assertNotIn('ready-to-merge', labels)


class W17TwentyNineAdoptLeavesNothingToRefuseThePull(unittest.TestCase):
    def test_the_record_the_pull_request_brings_is_not_left_untracked_here(self):
        import os

        from adoption import adopt
        from test_page import PAGE, commit

        from fake import CFG, FakeGitHub
        from helpers import repo_with_origin
        from sfk.common import git

        self.addCleanup(mock.patch.stopall)
        _, root = repo_with_origin()
        commit(root, '.factory/config.json', '{"page_issue": %d}' % PAGE, 1_700_000_000)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        gh.pushed['main'] = {'.factory/config.json': '{"page_issue": %d}' % PAGE}
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=lambda *_: None, builder=gh)
        self.assertEqual(len(gh.created_prs), 1)
        self.assertIn(adopt.AS_IS, gh.pushed[gh.created_prs[0]['head']])  # the pull request has it
        self.assertEqual(git(root, 'status', '--porcelain', '--', adopt.AS_IS).stdout.strip(), '')  # and no stray copy


class W17TenAPlanIsNotOpenedOnAReadmeThatSaysNothing(unittest.TestCase):
    def test_plan_open_refuses_before_it_opens_anything_and_says_what_to_do(self):
        import test_plan_card

        from repo_helpers import commit_all, git_, write
        from sfk import plan

        t = test_plan_card.PlanOpen(
            'test_it_commits_the_plan_files_on_a_factory_branch_and_opens_the_pull_request_with_its_card'
        )
        t.project()
        write(t.root, {'README.md': '# Reports\n'})  # only a heading, on main
        commit_all(t.root, 'a heading only')
        git_(t.root, 'push', '-q', 'origin', 'HEAD:main')
        write(t.root, {'docs/plan/requirement.md': REQ_MIN})
        with self.assertRaises(FactoryError) as caught:
            plan.open_change(t.root, t.cfg, t.gh, 'plan', out=lambda x: None)
        self.assertIn('README', str(caught.exception))
        self.assertIn('merge a README', str(caught.exception))
        self.assertEqual((t.gh.issues_, t.gh.created_prs), ({}, []))


class W17TenTheGuidesPathReachesAPlanPullRequest(unittest.TestCase):
    def test_a_heading_only_readme_then_set_up_then_plan_open(self):
        import test_wizard
        from onboarding import wizard

        from fake import FakeGitHub
        from repo_helpers import commit_all, git_, write
        from sfk import plan

        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        write(t.root, {'README.md': '# practice\n'})  # what GitHub writes for "Add a README file" and no description
        commit_all(t.root, 'Initial commit')
        git_(t.root, 'push', '-q', 'origin', 'HEAD:main')
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        wizard.run(
            t.root,
            out=lambda *_: None,
            answers=dict(test_wizard.NINE, project='new'),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        (branch,) = [b for b, files in builder.pushed.items() if 'README.md' in files]
        readme = builder.pushed[branch]['README.md']
        import tempfile

        import test_plan_card

        home = Path(tempfile.mkdtemp())
        (home / 'README.md').write_text(readme)
        self.assertEqual(plan.readme_problems(home), [])  # the settings pull request gave the README words
        pc = test_plan_card.PlanOpen(
            'test_it_commits_the_plan_files_on_a_factory_branch_and_opens_the_pull_request_with_its_card'
        )
        pc.project()
        write(pc.root, {'README.md': readme})  # the owner merged that pull request
        commit_all(pc.root, 'Set up the software factory')
        git_(pc.root, 'push', '-q', 'origin', 'HEAD:main')
        write(pc.root, {'docs/plan/requirement.md': REQ_MIN})
        n, _ = plan.open_change(pc.root, pc.cfg, pc.gh, 'plan', out=lambda x: None)
        self.assertEqual(len(pc.gh.created_prs), 1)


class W17SixtyTwoTheSecretCommandQuestionSaysWhatIfNone(unittest.TestCase):
    def test_the_question_says_doctor_keeps_saying_so_when_the_answer_is_none(self):
        import test_wizard
        from onboarding import wizard

        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        asked, original = {}, wizard.Asker.__call__

        def spy(self, key, prompt, default='', check=None, blank=None):
            asked[key] = prompt
            return original(self, key, prompt, default, check, blank)

        with mock.patch.object(wizard.Asker, '__call__', spy):
            t.run_(dict(test_wizard.NINE, services='aws|hosting|production|AWS_KEY'))
        self.assertIn('doctor keeps saying so', asked['secret_cmd'])


class W17SixtyTwoNoServicesNoSecretCommandNoProblem(unittest.TestCase):
    def test_set_up_with_no_outside_service_and_none_for_the_secret_command_leaves_doctor_silent_about_it(self):
        import json

        import test_wizard
        from onboarding import setup

        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.run_(dict(test_wizard.NINE, services='-', secret_cmd='-'))
        cfg = dict(json.loads((t.root / '.factory' / 'config.json').read_text()))
        cfg.setdefault('accounts', {})
        lines = []
        setup.doctor(dict(test_wizard.wizard.merge(test_wizard.wizard.DEFAULTS, cfg)), out=lines.append, root=t.root)
        self.assertEqual([x for x in lines if 'secret' in x.lower() and 'service' in x.lower()], [], lines)


class W17TheHandOverHoldsWhileTheCutOverIsUnderWay(unittest.TestCase):
    def test_with_the_hand_over_on_and_the_cut_over_under_way_the_change_is_held_not_labelled(self):
        import copy

        from adoption import cutover

        self.addCleanup(mock.patch.stopall)
        p = project(
            {'lander': 'old', 'old_queue_handover': True, 'old_queue_label': 'ready-to-merge', 'test_cmd': 'true'}
        )
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'the pull request as an issue', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        runner = copy.copy(p.gh)
        runner.me = p.cfg()['accounts']['runner']
        cutover.save(runner, p.cfg(), p.root, {'done': [{'step': 1}]})  # the cut-over is under way
        lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertIn('held: the cut-over is in progress', lines[0])
        self.assertNotIn(('label', pr['number'], ('ready-to-merge',)), p.gh.log)


class W17TheOldQueuesMergeOfAFactoryChangeCountsAsLanded(unittest.TestCase):
    def test_a_change_the_old_queue_merged_with_no_task_line_in_its_message_is_landed_on_the_page(self):
        self.addCleanup(mock.patch.stopall)
        p = project({'lander': 'old', 'test_cmd': 'true'})
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        runner = p.cfg()['accounts']['runner']
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok', creator=runner)
        for ctx in ('factory/grader', 'factory/review'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok')
        p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no factory line')
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('T1', data['landed'])


class SP6DoctorSaysWhereTheApprovalRecordsLive(unittest.TestCase):
    def lines(self, **more):
        import copy

        from onboarding import setup

        from fake import CFG

        lines = []
        cfg = dict(copy.deepcopy(CFG), approval_source='records', approval_store='/var/records', **more)
        setup.doctor(cfg, out=lines.append)
        return [x for x in lines if x.startswith('info    approval records')]

    def test_records_on_this_computer_only_are_said_to_be_lost_with_it(self):
        (said,) = self.lines(checks_on='runner')
        self.assertIn('this computer only', said)
        self.assertIn('lost with it', said)

    def test_with_the_cloud_copy_set_or_the_machine_in_the_cloud_it_says_nothing(self):
        self.assertEqual(self.lines(checks_on='runner', approval_sync=['true', '{store}']), [])
        self.assertEqual(self.lines(checks_on='machine'), [])


class SP7NoHashNamesAReleaseAndNoSentenceEndsInABareEllipsis(unittest.TestCase):
    def test_the_page_the_web_page_and_the_summary_with_a_release_and_a_very_long_item(self):
        import re

        from reporting import summary

        self.addCleanup(mock.patch.stopall)
        tmp = Path(__import__('tempfile').mkdtemp())
        p = project(
            {
                'test_cmd': 'true',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(tmp / 'records'),
                'staging_cmd': script('true'),
                'verify_cmd': script('true'),
                'production_cmd': script('true'),
            }
        )
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # main is staged: a release is offered
        p.gh.add_issue(9, 'Goal: x\n', labels=('factory', 'stage/human'), title='A very long title ' + 'and on ' * 60)
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue([i for i in data['waiting'] if i['item'].startswith('release/')], 'no release was offered')
        pagerender.write_files(p.root, p.cfg(), p.gh, tmp / 'web')
        html = (tmp / 'web' / 'index.html').read_text()
        said, _ = summary.build(data, {}, p.cfg(), '2030-01-01', names=())
        stamps = ('Written from the latest version of main', 'Computed from main')  # the one version stamp of each
        for what, text in (('page', body), ('web page', html), ('summary', said or '')):
            self.assertNotIn('\u2026', text, what)
            self.assertNotIn('...', text, what)
            kept = '\n'.join(
                x for x in text.splitlines() if not x.startswith(stamps) and not any(s in x for s in stamps)
            )
            kept = re.sub(r'`[^`]*approve-local[^`]*`', '', kept)  # the command to copy names its item: it may hold one
            self.assertEqual(re.findall(r'\b[0-9a-f]{12}\b', kept), [], what)
        self.assertIn('(cut short)', body)  # the long item says it was cut


if __name__ == '__main__':
    unittest.main()
