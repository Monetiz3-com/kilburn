"""0.9.2, track T: P3b, the independent goal check of a wave on its delivered version. The wave's file names a journey
(it prints one `<label>: ok|FAIL` line for each observation), a deliberately wrong control (it must be seen wrong) and
how many observations the journey must make; the kit runs both in a clean checkout of the delivered sha, decides
`verified`, `failed` or `awaiting evidence`, records it for that sha and shows it beside the wave's closing, never in
place of it."""

import copy
import json
import os
import unittest
from types import SimpleNamespace
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from goalcheck import goalread, passes, records, runs
from reporting import report_wave
from test_page import commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import goal, mergejob, plan, release
from sfk.common import merge_halt_file

T0 = 1_800_000_000
SUFFIX = ' (the independent check on '
GOOD = "printf 'overlap: ok\\nrollback: ok\\nretire: ok\\n'"
WRONG_SEEN = (
    "printf 'overlap: ok\\nrollback: FAIL\\nretire: FAIL\\n'; exit 1"  # the control: a wrong version, seen wrong
)


def task(tid):
    return {'id': tid, 'title': 'Do it', 'goal': 'g', 'acceptance': ['a'], 'paths': ['src/'], 'risk': [], 'depends': []}


class TheGoalIsCheckedOnTheDeliveredVersion(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': 7}), T0)
        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')

    def wave(self, ids, check=None):
        body = {'tasks': [task(i) for i in ids]}
        if check is not None:
            body['goal_check'] = check
        commit(self.root, 'docs/plan/wave-1.json', json.dumps(body), T0)

    def deliver(self, *ids):
        """Each task of the wave has its card (the wave's marker on it) and lands under the card's number."""
        for n, tid in enumerate(ids, 1):
            self.gh.add_issue(n, 'x\n\nWave task: wave-1/%s\n' % tid, labels=('factory',), title='Card %s' % tid)
            self.gh.issues_[n].update(user={'login': self.gh.me}, created_at='2030-01-01T00:00:00Z')
            land(self.root, str(n), when=T0 + 60 * n)

    def checked(self, journey=GOOD, control=WRONG_SEEN, expects=3, **more):
        self.wave(['a', 'b'], dict({'journey': journey, 'control': control, 'expects': expects}, **more))
        self.deliver('a', 'b')
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        return self.line()

    def line(self):
        return report_wave.build(self.root, self.cfg, self.gh, 1, measured=False)['goal'].split(SUFFIX)[0]

    # --- the verdict, rule by rule
    def test_an_honest_journey_and_a_control_seen_wrong_is_verified(self):
        self.assertEqual(self.checked(), 'verified')

    def test_a_legacy_repair_that_fixes_only_the_api_fails_the_inspection_of_workers_and_retries(self):  # A3
        said = self.checked(journey="printf 'api: ok\\nworkers: FAIL\\nretries: FAIL\\n'; exit 1")
        self.assertTrue(said.startswith('failed: the journey observed retries, workers wrong'), said)

    def test_a_rolling_upgrade_that_shows_only_the_new_version_gets_a_goal_level_hold(self):  # A2
        said = self.checked(journey="printf 'overlap: ok\\n'")
        self.assertIn('failed: the journey printed 1 of the 3 observations', said)

    def test_one_line_printed_three_times_does_not_satisfy_expects(self):
        said = self.checked(journey="printf 'overlap: ok\\noverlap: ok\\noverlap: ok\\n'")
        self.assertIn('printed 1 of the 3 observations', said)

    def test_a_control_that_is_not_seen_wrong_fails_the_goal(self):
        said = self.checked(control=GOOD)  # a program that prints ok for everything
        self.assertIn('the control was not seen wrong', said)

    def test_a_journey_that_exits_non_zero_without_a_failed_line_fails(self):
        self.assertIn('exit 3', self.checked(journey=GOOD + '; exit 3'))

    def test_a_command_that_cannot_run_is_awaiting_evidence_not_failed(self):
        said = self.checked(journey='no_such_program_here')
        self.assertTrue(said.startswith('awaiting evidence: the journey did not run'), said)

    def test_a_halt_that_stands_leaves_the_goal_awaiting_evidence(self):
        merge_halt_file(self.root).parent.mkdir(parents=True, exist_ok=True)
        merge_halt_file(self.root).write_text('stopped\\n')
        self.assertIn('landing is halted', self.checked())

    def test_an_environment_the_project_has_no_step_for_is_awaiting_evidence_never_verified(self):
        said = self.checked(environment='staging')
        self.assertTrue(said.startswith('awaiting evidence'), said)
        self.assertIn('not one this project has a step or a service for', said)
        self.cfg['staging_cmd'] = 'true'
        self.assertTrue(runs.configured(self.cfg, 'staging'))
        self.assertTrue(runs.configured(self.cfg, 'checkout'))

    # --- what is read, and when it runs
    def test_a_wave_that_names_no_goal_check_reads_as_it_did(self):
        self.wave(['a', 'b'])
        self.deliver('a', 'b')
        self.assertEqual(self.line(), 'not checked by the kit')
        self.assertIsNone(goalread.line(self.root, self.cfg, 'wave-1', 'a' * 40))
        self.assertEqual(passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None), [])

    def test_a_block_that_is_not_valid_is_not_a_check(self):
        for bad in (
            {'journey': GOOD, 'control': WRONG_SEEN},
            {'journey': '', 'control': 'x', 'expects': 3},
            {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 0},
            'text',
        ):
            with self.subTest(bad):
                self.wave(['a', 'b'], bad)
                self.assertIsNone(goalread.block(self.root, self.cfg, 'wave-1'))

    def test_the_commands_are_mains_not_a_changes(self):
        self.wave(['a', 'b'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3})
        self.deliver('a', 'b')
        (self.root / 'docs' / 'plan' / 'wave-1.json').write_text(  # a change's edit of the wave file, not on main
            json.dumps(
                {'tasks': [task('a'), task('b')], 'goal_check': {'journey': 'true', 'control': 'true', 'expects': 1}}
            )
        )
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        self.assertEqual(self.line(), 'verified')  # main's journey ran, with its 3 lines

    def test_one_run_for_each_delivered_sha_and_none_in_the_queues_pass(self):
        self.wave(['a', 'b'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3})
        self.deliver('a', 'b')
        with mock.patch.object(runs, 'observe', wraps=runs.observe) as ran:
            passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
            passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        self.assertEqual(ran.call_count, 2)  # the journey and the control, once
        with mock.patch.object(passes, 'pass_once') as machine_only:
            mergejob.pass_once(self.gh, self.cfg, self.root, dry=True)
        machine_only.assert_not_called()

    def test_a_verified_record_for_an_older_sha_never_shows_after_a_newer_landing(self):
        self.assertEqual(self.checked(), 'verified')
        self.wave(['a', 'b', 'c'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3})  # a new task joins the wave
        self.assertTrue(self.line().startswith('awaiting evidence'))
        self.gh.add_issue(3, 'x\n\nWave task: wave-1/c\n', labels=('factory',), title='Card c')
        self.gh.issues_[3].update(user={'login': self.gh.me}, created_at='2030-01-01T00:00:00Z')
        land(self.root, '3', when=T0 + 900)
        said = self.line()
        self.assertTrue(said.startswith('awaiting evidence: not run on'), said)  # the new delivered sha has no record
        old = records.read_current(self.root, 'wave-1', 'a' * 40)
        self.assertIsNone(old)

    def test_an_awaiting_record_is_tried_again_after_a_while_and_a_settled_one_is_not(self):
        sha = 'f' * 40
        self.assertFalse(passes.stands(None))
        self.assertTrue(passes.stands({'state': 'verified'}))
        self.assertTrue(passes.stands({'state': 'failed'}))
        fresh = {'state': 'awaiting evidence', 'at': passes.now().isoformat()}
        old = {'state': 'awaiting evidence', 'at': (passes.now() - passes.timedelta(minutes=31)).isoformat()}
        self.assertTrue(passes.stands(fresh))
        self.assertFalse(passes.stands(old))
        self.assertEqual(records.rel('wave-1', sha), '.factory/goal/wave-1-%s.json' % sha)

    # --- beside the wave's closing, never in place of it
    def test_green_tasks_with_a_wrong_observed_result_leave_the_goal_open_and_the_closing_as_it_was(self):
        self.wave(['a', 'b'], {'journey': "printf 'overlap: FAIL\\n'; exit 1", 'control': WRONG_SEEN, 'expects': 1})
        self.deliver('a', 'b')
        before = report_wave.build(self.root, self.cfg, self.gh, 1, measured=False)
        self.assertTrue(before['closed'])
        self.assertEqual(
            before['goal'].split(SUFFIX)[0], 'awaiting evidence: not run on %s yet' % before['delivered'][:12]
        )
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        after = report_wave.build(self.root, self.cfg, self.gh, 1, measured=False)
        self.assertTrue(after['closed'])  # the wave is closed, as before
        self.assertTrue(after['goal'].startswith('failed: the journey observed overlap wrong'), after['goal'])
        self.assertTrue(after['goal'].endswith('(the independent check on %s)' % after['delivered'][:12]))
        self.assertEqual(after['tasks'], before['tasks'])
        self.assertTrue(
            after['goal'].startswith(report_wave.summaries(self.root, self.cfg, self.gh)[0]['goal'])
        )  # the page too

    def test_the_decider_alone(self):
        ok = {'ran': True, 'why': '', 'exit': 0, 'lines': [('a', 'ok'), ('b', 'ok')]}
        wrong = {'ran': True, 'why': '', 'exit': 1, 'lines': [('a', 'FAIL')]}
        self.assertEqual(goal.state(ok, wrong, 2), ('verified', ''))
        self.assertEqual(goal.state(ok, ok, 2)[0], 'failed')
        self.assertEqual(goal.state(dict(ok, ran=False, why='x'), wrong, 2)[0], 'awaiting evidence')
        self.assertEqual(goal.state(ok, dict(wrong, ran=False, why='x'), 2)[0], 'awaiting evidence')
        self.assertEqual(goal.state(dict(ok, lines=[('a', 'ok'), ('b', 'FAIL')]), wrong, 2)[0], 'failed')

    def test_a_record_copied_under_another_shas_name_is_not_that_shas_record(self):
        sha, other = 'a' * 40, 'b' * 40
        records.write(self.root, 'wave-1', sha, {'state': 'verified'})
        self.assertEqual(records.read_current(self.root, 'wave-1', sha)['state'], 'verified')
        (self.root / records.rel('wave-1', other)).write_text((self.root / records.rel('wave-1', sha)).read_text())
        self.assertIsNone(records.read_current(self.root, 'wave-1', other))  # it names another sha inside

    def test_the_wave_is_looked_at_again_only_after_main_has_moved(self):
        self.wave(['a', 'b'], {'journey': "printf 'overlap: ok\\n'", 'control': WRONG_SEEN, 'expects': 3})
        self.deliver('a', 'b')
        with mock.patch.object(report_wave, 'build', wraps=report_wave.build) as built:
            for _ in range(3):
                passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
            self.assertEqual(built.call_count, 1)  # the same main: nothing to read again
            commit(self.root, 'docs/notes.txt', 'x', T0 + 5000)  # main moves, no task has landed
            passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
            self.assertEqual(built.call_count, 1)  # a settled wave with no landing since is not read again
            land(self.root, '9', when=T0 + 6000)  # a landing
            passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
            self.assertEqual(built.call_count, 2)

    # --- revC: both verdicts, an independent check, cost, and the pins
    def test_the_measure_keeps_its_own_verdict_and_the_two_are_said_when_they_differ(self):
        measure = {'name': 'speed', 'command': 'echo 1', 'target': '10'}
        self.wave(['a', 'b'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3})
        body = json.loads((self.root / 'docs' / 'plan' / 'wave-1.json').read_text())
        commit(self.root, 'docs/plan/wave-1.json', json.dumps(dict(body, measure=measure)), T0)
        self.deliver('a', 'b')
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        said = []
        rep = report_wave.run(self.root, self.cfg, self.gh, 1, out=said.append)
        self.assertTrue(rep['goal'].startswith('verified (the independent check on '), rep['goal'])
        self.assertEqual(rep['measure_verdict'], 'missed')  # the number did not move to its target
        self.assertEqual(rep['goal_note'], 'the check verified the journey; the measure missed its target')
        self.assertIn('  the check verified the journey; the measure missed its target', said)
        self.assertTrue(any(x.startswith('measure speed:') and x.endswith(': missed') for x in said), said)

    def test_the_words_for_each_disagreement_and_none_when_they_agree(self):
        for check, verdict, want in (
            ('verified', 'missed', 'the check verified the journey; the measure missed its target'),
            (
                'verified',
                'unknown',
                'the check verified the journey; the measure could not be judged against its target',
            ),
            ('failed: x', 'met', 'the check failed the journey; the measure met its target'),
            ('verified', 'met', ''),
            ('failed: x', 'missed', ''),
            ('awaiting evidence', 'met', ''),
            (None, 'met', ''),
            ('verified', None, ''),
        ):
            with self.subTest(check=check, verdict=verdict):
                self.assertEqual(goalread.disagreement(check, verdict), want)

    def test_a_task_of_the_wave_that_lists_the_journey_or_the_control_file_is_a_plan_problem(self):
        check = {'journey': 'python3 scenario/journey.py candidate', 'control': 'sh checks/control.sh', 'expects': 3}
        for paths, want in (
            (['scenario/'], [('a', 'journey', 'scenario/journey.py')]),
            (['scenario/**'], [('a', 'journey', 'scenario/journey.py')]),
            (['checks/control.sh'], [('a', 'control', 'checks/control.sh')]),
            (
                ['scenario/journey.py', 'checks/'],
                [('a', 'control', 'checks/control.sh'), ('a', 'journey', 'scenario/journey.py')],
            ),
            (['src/'], []),
            (['scenario2/'], []),
        ):
            with self.subTest(paths):
                wave = {'tasks': [{'id': 'a', 'paths': paths}], 'goal_check': check}
                self.assertEqual(plan.check_files_written(wave), want)
        self.assertEqual(plan.check_files_written({'tasks': [{'id': 'a', 'paths': ['scenario/']}]}), [])  # no check
        wave = {'tasks': [dict(task('a'), paths=['scenario/'])], 'goal_check': check}
        text = json.dumps(wave)
        said = plan.wave_problems('docs/plan/wave-1.json', text, wave, set(), set(), 9)
        self.assertTrue(
            any('goal_check: task a lists the journey file scenario/journey.py in its paths' in x for x in said), said
        )

    def test_a_settled_wave_costs_no_call_to_github_on_a_fresh_process_until_something_lands(self):
        self.assertEqual(self.checked(), 'verified')
        passes.SEEN.clear()  # a fresh process
        calls = self.gh.count_calls()
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        self.assertEqual(sum(calls.values()), 0, dict(calls))
        land(self.root, '9', when=T0 + 7000)  # a landing
        passes.SEEN.clear()
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        self.assertGreater(sum(calls.values()), 0)

    def test_a_machine_pass_runs_the_goal_check_and_a_dry_pass_does_not(self):
        with mock.patch.object(mergejob.goal_pass, 'pass_once') as ran:
            mergejob.machine_once(self.gh, self.cfg, self.root, dry=True, out=lambda *a: None)
            ran.assert_not_called()
            mergejob.machine_once(self.gh, self.cfg, self.root, out=lambda *a: None)
            ran.assert_called_once()

    def test_a_timeout_and_a_failed_set_up_are_awaiting_evidence_never_failed(self):
        for done in (
            SimpleNamespace(returncode=124, stdout='', step=''),
            SimpleNamespace(returncode=3, stdout='', step='setup'),
        ):
            with self.subTest(done.returncode), mock.patch.object(release, 'run_at', return_value=done):
                got = runs.observe(self.root, self.cfg, 'a' * 40, 'true')
                self.assertFalse(got['ran'])
                self.assertEqual(goal.state(got, got, 1)[0], 'awaiting evidence')
        self.assertTrue(self.checked(journey='exit 124').startswith('awaiting evidence'))

    def test_a_number_that_is_a_boolean_is_not_a_count(self):
        self.wave(['a', 'b'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': True})
        self.assertIsNone(goalread.block(self.root, self.cfg, 'wave-1'))

    # --- revC's second review: the path slips, the indirect runs, and a wave not yet delivered
    def written(self, paths, journey='python3 scenario/journey.py candidate'):
        wave = {
            'tasks': [{'id': 'a', 'paths': paths}],
            'goal_check': {'journey': journey, 'control': 'true', 'expects': 1},
        }
        return [x[2] for x in plan.check_files_written(wave)]

    def test_each_cheap_slip_around_the_path_rule_is_closed(self):
        for name, paths, journey, want in (
            ('a ./ on the path only', ['./scenario/'], 'python3 scenario/journey.py x', ['scenario/journey.py']),
            ('a ./ on the word only', ['scenario/'], 'python3 ./scenario/journey.py x', ['./scenario/journey.py']),
            (
                'a parent step in the word',
                ['scenario/'],
                'python3 a/../scenario/journey.py x',
                ['a/../scenario/journey.py'],
            ),
            ('another case', ['Scenario/'], 'python3 scenario/Journey.py x', ['scenario/Journey.py']),
            ('a folder with no slash', ['scenario'], 'python3 scenario/journey.py x', ['scenario/journey.py']),
            ('a pattern at depth one', ['scenario/**/*.py'], 'python3 scenario/journey.py x', ['scenario/journey.py']),
            (
                'a pattern at depth two',
                ['scenario/**/*.py'],
                'python3 scenario/a/b/journey.py x',
                ['scenario/a/b/journey.py'],
            ),
            ('a folder beside it', ['scenario2/'], 'python3 scenario/journey.py x', []),
            ('another file of the folder', ['scenario/other.py'], 'python3 scenario/journey.py x', []),
        ):
            with self.subTest(name):
                self.assertEqual(self.written(paths, journey), want)

    def test_a_command_that_runs_files_by_another_name_is_a_note_not_a_refusal(self):
        for journey, indirect in (
            ('python3 scenario/journey.py candidate', False),
            ('sh scenario/journey.sh', False),
            ('./scenario/journey.sh', False),
            ('cd scenario && ./journey.sh', True),
            ('make journey', True),
            ('npm run journey', True),
            ('python3 -m journey', True),
            ('pytest scenario', True),
            ('. scenario/helpers.sh; ./journey.sh', True),
            ('python3 $ROOT/scenario/journey.py', True),
            ('python3 /abs/scenario/journey.py', True),
        ):
            with self.subTest(journey):
                wave = {'tasks': [], 'goal_check': {'journey': journey, 'control': 'sh x.sh', 'expects': 1}}
                self.assertEqual(plan.runs_by_another_name(wave), ['journey'] * indirect)
        for journey, said in (('make journey', 1), ('python3 scenario/journey.py x', 0)):
            with self.subTest('through the plan check: ' + journey):
                self.wave(['a'], {'journey': journey, 'control': 'sh scenario/control.sh', 'expects': 1})
                notes = []
                before = plan.check(self.root, notes=notes)
                self.assertEqual(len([n for n in notes if 'not a plain path' in n]), said)
                self.assertFalse([x for x in before if 'not a plain path' in x])  # a note, never a refusal

    def test_a_wave_not_yet_delivered_does_not_read_the_waiting_reasons_of_every_card(self):
        self.wave(['a', 'b'], {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3})
        for n, tid in enumerate('ab', 1):
            self.gh.add_issue(n, 'x\n\nWave task: wave-1/%s\n' % tid, labels=('factory',), title='Card %s' % tid)
            self.gh.issues_[n].update(user={'login': self.gh.me}, created_at='2030-01-01T00:00:00Z')
        passes.SEEN.clear()
        calls = self.gh.count_calls()
        with mock.patch('sfk.queue.waiting_reasons', side_effect=AssertionError('the waiting reasons were read')):
            passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        self.assertGreater(sum(calls.values()), 0)  # it looked at the cards, and not at why each waits

    # --- revC's third look, and the goal check an owner wrote wrong
    def test_the_refusal_says_that_paths_are_compared_without_case(self):
        wave = {
            'tasks': [task('a')],
            'goal_check': {'journey': 'sh scenario/journey.sh', 'control': 'true', 'expects': 1},
        }
        wave['tasks'][0]['paths'] = ['Scenario/']
        said = plan.wave_problems('w.json', json.dumps(wave), wave, set(), set(), 9)
        self.assertTrue(
            any('compared without case, as a Mac does' in x and 'must not write its own check' in x for x in said), said
        )

    def test_a_word_outside_the_repository_is_never_refused_for_a_whole_repository_task(self):
        for word in ('../scenario/journey.py', '/abs/scenario/journey.py', '..'):
            with self.subTest(word):
                self.assertEqual(self.written(['**'], 'python3 ' + word), [])
        self.assertEqual(
            self.written(['**'], 'python3 scenario/journey.py'), ['scenario/journey.py']
        )  # control: inside is

    def test_python_dash_m_is_said_to_run_files_by_another_name(self):
        wave = {
            'tasks': [],
            'goal_check': {'journey': 'python3 -m scenario.journey', 'control': 'sh x.sh', 'expects': 1},
        }
        self.assertEqual(plan.runs_by_another_name(wave), ['journey'])

    def test_a_goal_check_written_and_not_valid_is_refused_in_words(self):
        good = {'journey': 'sh j.sh', 'control': 'sh c.sh', 'expects': 2}
        for name, block, said in (
            ('no journey', {k: v for k, v in good.items() if k != 'journey'}, '"journey" is missing'),
            ('no control', {k: v for k, v in good.items() if k != 'control'}, '"control" is missing'),
            ('a blank control', dict(good, control='  '), '"control" is missing'),
            ('expects zero', dict(good, expects=0), '"expects" is missing or is not a whole number above zero'),
            ('expects text', dict(good, expects='3'), '"expects" is missing or is not a whole number above zero'),
            ('expects true', dict(good, expects=True), '"expects" is missing or is not a whole number above zero'),
            ('not an object', 'sh j.sh', 'it must be an object, and this one is text'),
            ('a list', ['sh j.sh'], 'this one is a list'),
            ('nothing valid', {}, '"journey" is missing'),
        ):
            with self.subTest(name):
                wave = {'tasks': [task('a')], 'goal_check': block}
                got = [
                    x
                    for x in plan.wave_problems('w.json', json.dumps(wave), wave, set(), set(), 9)
                    if 'goal_check' in x
                ]
                self.assertTrue(any(said in x for x in got), got)
        wave = {'tasks': [task('a')], 'goal_check': good}
        self.assertEqual(
            [x for x in plan.wave_problems('w.json', json.dumps(wave), wave, set(), set(), 9) if 'goal_check' in x], []
        )
        wave = {'tasks': [task('a')]}  # a wave that names none is not refused
        self.assertEqual(
            [x for x in plan.wave_problems('w.json', json.dumps(wave), wave, set(), set(), 9) if 'goal_check' in x], []
        )

    def test_the_plan_check_and_the_reader_agree_on_every_form_of_a_goal_check(self):
        good = {'journey': GOOD, 'control': WRONG_SEEN, 'expects': 3}
        forms = [
            good,
            dict(good, environment='staging'),
            dict(good, expects=1),
            {k: v for k, v in good.items() if k != 'journey'},
            {k: v for k, v in good.items() if k != 'control'},
            dict(good, journey=''),
            dict(good, control='   '),
            dict(good, journey=5),
            dict(good, expects=0),
            dict(good, expects='3'),
            dict(good, expects=True),
            dict(good, expects=2.5),
            {},
            'text',
            ['sh j.sh'],
            7,
        ]
        for form in forms:
            with self.subTest(form):
                self.wave(['a'], form)
                wave = json.loads(self.root.joinpath('docs/plan/wave-1.json').read_text())
                refused = bool(plan.goal_check_problems('w.json', wave))
                read = goalread.block(self.root, self.cfg, 'wave-1')
                self.assertEqual(refused, read is None, (form, refused, read))
        # the table holds both kinds, so a reader that read everything or nothing would fail it
        self.assertTrue(any(not plan.goal_check_problems('w', {'goal_check': f}) for f in forms))
        self.assertTrue(any(plan.goal_check_problems('w', {'goal_check': f}) for f in forms))


if __name__ == '__main__':
    unittest.main()
