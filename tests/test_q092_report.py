"""0.9.2 track Q, the report of a wave: KI-75's verdict (met, missed or unknown from the measure), a page that does not
run the measure, the page's wave line, and the set-up command before the measure."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_report_wave as waves
from planning import wavefacts
from reporting import health, pagerender, report_wave
from test_page import commit, land

from sfk import page, queue


class TheVerdictOfAMeasure(unittest.TestCase):
    def v(self, before, after, target):
        return wavefacts.verdict({'before': before, 'after': after, 'target': target})

    def test_the_number_reaching_the_target_in_the_direction_from_before_is_met(self):
        self.assertEqual(self.v(0.0, 12.0, '10'), 'met')
        self.assertEqual(self.v(0.0, 10.0, '10'), 'met')
        self.assertEqual(self.v(9.0, 2.0, 'under 3'), 'met')  # down from 9: reaching 2 is past 3

    def test_the_number_short_of_the_target_is_missed(self):
        self.assertEqual(self.v(0.0, 1.0, '10'), 'missed')
        self.assertEqual(self.v(9.0, 5.0, 'under 3'), 'missed')
        self.assertEqual(self.v(0.0, -4.0, '10'), 'missed')  # the wrong direction

    def test_a_number_already_at_the_target_stays_met_only_at_it_and_a_move_from_it_has_no_direction(self):
        self.assertEqual(self.v(5.0, 5.0, '5'), 'met')
        self.assertEqual(self.v(5.0, 4.0, '5'), 'unknown')

    def test_the_target_is_read_only_in_a_bare_form(self):
        for target in ('10', '= 10', '>= 10', 'at least 10', 'reach 10'):
            with self.subTest(target=target):
                self.assertEqual(self.v(0.0, 12.0, target), 'met', target)
        for target in ('reduce by 5', 'by Q3 2026: 80', '10x', 'ten or more', '5 to 10'):
            with self.subTest(target=target):
                self.assertEqual(self.v(0.0, 12.0, target), 'unknown', target)
        self.assertEqual(self.v(5.0, 5.0, '10x'), 'unknown')  # unchanged is not "10 times"

    def test_a_percent_sign_a_unit_word_and_the_wordier_phrases_are_read(self):
        self.assertEqual(self.v(80.0, 96.0, 'at least 95%'), 'met')
        self.assertEqual(self.v(80.0, 90.0, '95 %'), 'missed')
        self.assertEqual(self.v(5.0, 2.0, 'under 2.5 s'), 'met')
        self.assertEqual(self.v(5.0, 3.0, 'under 2.5 seconds'), 'missed')
        self.assertEqual(self.v(9.0, 2.0, 'no more than 3'), 'met')
        self.assertEqual(self.v(9.0, 5.0, 'less than 3'), 'missed')
        self.assertEqual(self.v(0.0, 12.0, 'more than 10'), 'met')
        self.assertEqual(self.v(0.0, 12.0, 'no less than 10 tests'), 'met')
        for target in ('10 times', '10 to 20 s', 'at least 95% of users'):
            self.assertEqual(self.v(0.0, 12.0, target), 'unknown', target)

    def test_the_signs_a_glued_unit_a_thousands_comma_and_a_full_stop_are_read(self):
        self.assertEqual(self.v(0.0, 12.0, '\u2265 10'), 'met')
        self.assertEqual(self.v(9.0, 2.0, '\u2264 3'), 'met')
        self.assertEqual(self.v(900.0, 400.0, 'under 500ms'), 'met')
        self.assertEqual(self.v(5.0, 2.0, '2.5s'), 'met')
        self.assertEqual(self.v(0.0, 1200.0, 'at least 1,000'), 'met')
        self.assertEqual(self.v(0.0, 900.0, '1,000'), 'missed')
        self.assertEqual(self.v(0.0, 12.0, 'at least 10.'), 'met')
        self.assertEqual(self.v(0.0, 12.0, '10 .'), 'met')
        for target in ('10x', '1,00', 'at least 1,000,'):
            self.assertEqual(self.v(0.0, 12000.0, target), 'unknown', target)

    def test_a_number_that_was_not_measured_or_a_target_without_a_number_is_unknown_never_met(self):
        self.assertEqual(self.v(0.0, 'not measured: boom', '10'), 'unknown')
        self.assertEqual(self.v('not yet: nothing of this wave has landed', 12.0, '10'), 'unknown')
        self.assertEqual(self.v(0.0, 12.0, 'two'), 'unknown')
        self.assertEqual(self.v(0.0, 12.0, ''), 'unknown')


class TheReportJudgesTheGoalApartFromTheWork(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card

    def closed_wave(self, target='10'):
        self.wave(['a', 'b'])
        commit(
            self.root,
            'docs/plan/wave-1.json',
            json.dumps(
                {
                    'tasks': [waves.task('a'), waves.task('b')],
                    'measure': {'name': 'speed', 'command': 'echo 1', 'target': target},
                }
            ),
            waves.T0,
        )
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        land(self.root, '1')
        self.card(2, 'b', closed=True, labels=('factory', 'dropped'))

    def report(self, before, after):
        with mock.patch.object(wavefacts, 'number_at', side_effect=[before, after]):
            out = []
            rep = report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        return rep, out

    def test_closed_work_with_a_target_not_reached_says_goal_missed(self):
        self.closed_wave()
        rep, out = self.report(0.0, 1.0)
        self.assertTrue(rep['closed'])
        self.assertEqual(rep['goal'], 'not checked by the kit (the measure says missed)')
        self.assertIn('tasks: closed (1 landed, 1 dropped)', out)
        self.assertIn('goal: not checked by the kit (the measure says missed)', out)
        self.assertTrue([x for x in out if x.startswith('measure speed') and x.endswith(': missed')], out)

    def test_the_target_reached_says_met(self):
        self.closed_wave()
        rep, out = self.report(0.0, 12.0)
        self.assertEqual(rep['goal'], 'not checked by the kit (the measure says met)')  # the measure is not a check
        self.assertEqual(rep['measure_verdict'], 'met')
        self.assertIn('goal: not checked by the kit (the measure says met)', out)

    def test_an_after_that_was_not_measured_says_unknown_never_met(self):
        self.closed_wave()
        rep, out = self.report(0.0, 'not measured: the command printed no number')
        self.assertEqual(rep['goal'], 'not checked by the kit (the measure says unknown)')
        self.assertIn('goal: not checked by the kit (the measure says unknown)', out)

    def test_a_wave_with_no_measure_still_says_the_kit_did_not_check(self):
        self.wave(['a'])
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        land(self.root, '1')
        out = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertIn('goal: not checked by the kit', out)


class ThePageDoesNotRunTheMeasure(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    three = waves.Wave.three

    def test_the_page_runs_the_measure_zero_times(self):
        commit(
            self.root,
            'docs/plan/wave-1.json',
            json.dumps(
                {
                    'tasks': [waves.task(i) for i in 'abc'],
                    'measure': {'name': 'speed', 'command': 'echo 1', 'target': '2'},
                }
            ),
            waves.T0,
        )
        self.three()
        with mock.patch('sfk.release.run_at', side_effect=AssertionError('the page ran the measure')) as run:
            body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        run.assert_not_called()
        self.assertEqual(data['waves'][0]['wave'], 'wave-1')

    def test_a_task_not_opened_is_counted_as_unopened_not_as_not(self):
        self.three()  # a landed, b dropped, c parked: add a task with no card
        self.wave(['a', 'b', 'c', 'd'])
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        counts = report_wave.summaries(self.root, self.cfg, self.gh)[0]['tasks']
        self.assertIn('unopened', counts)
        self.assertNotIn('not', counts)

    def test_the_wave_line_points_to_the_report_and_no_longer_says_minutes_not_measured(self):
        self.three()
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        html_page = pagerender.render_html(data, self.cfg)
        self.assertIn('factory report --wave 1', html_page)
        self.assertNotIn('minutes: not measured', html_page)


class TheMeasureRunsTheProjectsSetUpFirst(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave

    def number(self, setup, command='test -f .setup-ran && echo 7'):
        cfg = dict(self.cfg, grade_setup_cmd=setup)
        return wavefacts.number_at(self.root, cfg, command, 'origin/main')

    def test_the_command_sees_what_the_set_up_made(self):
        self.assertEqual(self.number('touch .setup-ran'), 7.0)

    def test_with_no_set_up_the_command_runs_alone_as_before(self):
        self.assertIsInstance(self.number(''), str)  # no .setup-ran: nothing printed
        self.assertEqual(self.number('', 'echo 3'), 3.0)

    def test_a_set_up_that_fails_is_said_and_the_number_is_not_made_up(self):
        said = self.number('exit 3', 'echo 7')
        self.assertIn('set-up command failed', said)


class TheSetUpAndAHaltedLanding(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave

    def test_a_halted_landing_is_said_not_raised(self):
        from sfk.common import HaltedBefore

        with mock.patch('sfk.release.run_at', side_effect=HaltedBefore('stopped')):
            said = wavefacts.number_at(self.root, self.cfg, 'echo 1', 'origin/main')
        self.assertEqual(said, 'not measured: landing is halted')

    def test_a_failed_set_up_says_it_ran_with_the_path_only(self):
        said = wavefacts.number_at(self.root, dict(self.cfg, grade_setup_cmd='exit 3'), 'echo 1', 'origin/main')
        self.assertIn('no HOME', said)


class Counting:
    """A GitHub stand-in that counts every call made through it."""

    def __init__(self, gh):
        self.gh, self.calls = gh, 0

    def __getattr__(self, name):
        value = getattr(self.gh, name)
        if not callable(value):
            return value

        def counted(*a, **k):
            self.calls += 1
            return value(*a, **k)

        return counted


class WhyEachWaitingTaskWaits(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card

    def plan(self, *tasks):
        commit(self.root, 'docs/plan/wave-1.json', json.dumps({'tasks': list(tasks)}), waves.T0)
        self.cfg['parallel'] = 1

    @staticmethod
    def t(tid, paths=('src/',), depends=()):
        return dict(waves.task(tid), paths=list(paths), depends=list(depends))

    def reasons(self):
        before = len(self.gh.issues_)
        got = queue.waiting_reasons(self.root, self.cfg, self.gh)
        self.assertEqual(len(self.gh.issues_), before, 'finding why tasks wait opened a card')
        return got

    def test_a_task_waiting_on_a_dependency_says_which(self):
        self.plan(self.t('a', ['x/']), self.t('b', ['y/'], ['a']))
        self.assertIn('waiting on wave-1/a', self.reasons()['wave-1/b'])

    def test_a_task_that_changes_the_same_files_as_the_one_that_opens_says_so(self):
        self.plan(self.t('a'), self.t('b'))
        why = self.reasons()
        self.assertNotIn('wave-1/a', why)  # a opens next
        self.assertIn('changes the same files', why['wave-1/b'])

    def test_a_ready_task_with_no_free_builder_says_so(self):
        self.plan(self.t('a', ['x/']), self.t('b', ['y/']))
        self.assertEqual(self.reasons(), {'wave-1/b': 'ready, waiting for a free builder'})

    def test_a_task_in_a_dependency_cycle_says_it_is_held(self):
        self.plan(self.t('a', ['x/'], ['b']), self.t('b', ['y/'], ['a']))
        self.assertTrue(any('cycle' in v for v in self.reasons().values()), self.reasons())

    def test_an_opened_card_held_at_its_build_start_says_why(self):
        self.plan(self.t('a'))
        self.card(1, 'a', created='2020-01-01T00:00:00Z', labels=('factory', 'dropped'))
        self.assertEqual(self.reasons(), {'wave-1/a': 'its card #1 is dropped'})

    def test_finding_why_tasks_wait_writes_nothing(self):
        import copy

        self.plan(self.t('a'), self.t('b'), self.t('c', ['z/']))
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        gh = self.gh
        names = ('issues_', 'comments_', 'prs', 'events_', 'edits', 'reviews_', 'labels_made', 'created_prs', 'pushed')
        before = {n: copy.deepcopy(getattr(gh, n, None)) for n in names}
        self.reasons()
        self.assertEqual({n: getattr(gh, n, None) for n in names}, before)

    def test_a_page_pass_reads_why_tasks_wait_once_and_from_the_cards_it_has_read(self):
        self.plan(self.t('a'), self.t('b'), self.t('c', ['z/']))
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        state = {'failing': [], 'ok': True}
        with mock.patch.object(queue, 'waiting_reasons', wraps=queue.waiting_reasons) as spy:
            page.compute(self.root, self.cfg, self.gh, state)
        self.assertEqual(spy.call_count, 1)
        counted = Counting(self.gh)
        page.compute(self.root, self.cfg, counted, state)
        with mock.patch.object(queue, 'waiting_reasons', return_value={}):
            bare = Counting(self.gh)
            page.compute(self.root, self.cfg, bare, state)
        self.assertLessEqual(
            counted.calls - bare.calls, 12, (counted.calls, bare.calls)
        )  # not a second read of every card

    def test_the_report_the_page_and_status_show_it_for_a_task_not_opened(self):
        self.plan(self.t('a'), self.t('b'))
        out = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertTrue([x for x in out if x.startswith('  why it waits: ') and 'same files' in x], out)
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertIn('same files', data['waves'][0]['waiting']['b'])
        self.assertIn('b waits: ', pagerender.render_html(data, self.cfg))
        said = []
        health.status(self.gh, self.cfg, out=said.append, root=self.root)
        self.assertTrue([x for x in said if x.startswith('wave-1/b: ') and 'same files' in x], said)


class NoCostGoesNegative(unittest.TestCase):
    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    three = waves.Wave.three
    report = waves.Wave.report

    def cost(self, *runs):
        import tempfile
        from pathlib import Path

        from sfk import records

        self.three()
        rec = records.Records(Path(tempfile.mkdtemp()))
        for i, body in enumerate(runs):
            rec.append('run', dict(body, role='builder'), run='r%d' % i, agent='builder#1')
        return self.report(records=rec)['cost']

    def numbers(self, value):
        if isinstance(value, dict):
            return [n for v in value.values() for n in self.numbers(v)]
        return [value] if isinstance(value, (int, float)) else []

    def test_a_run_that_ended_before_it_started_or_has_no_time_is_unknown_never_negative(self):
        cost = self.cost({'seconds': 180}, {'seconds': -120}, {}, {'seconds': 'x'}, {'seconds': float('nan')})
        self.assertEqual(cost['builder'], {'runs': 5, 'minutes': 3.0, 'minutes_unknown': 4})
        self.assertTrue(all(n >= 0 for n in self.numbers(cost)), cost)
        self.assertEqual(cost['this_wave'], {'runs': 5, 'minutes': 3.0, 'minutes_unknown': 4})  # the wave's own row

    def test_runs_with_a_time_each_have_no_unknown_count(self):  # the control
        self.assertEqual(self.cost({'seconds': 120}, {'seconds': 60})['builder'], {'runs': 2, 'minutes': 3.0})


if __name__ == '__main__':
    unittest.main()
