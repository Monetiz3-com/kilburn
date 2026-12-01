"""The refresh the runner takes on a pass (the analysis): with the setting off nothing; on, ONE area per pass is written
and checked through the runner's own launch, within the paragraphs this landing may rewrite and the day's runs; a model
that fails is said and never raises into the pass; and the core's call is a guarded one at the end of the pass."""

import json
import re
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import run, store, tick
from management import controls
from test_analysis_store import Project, sh

from fake import CFG
from sfk import runner


def stand_in_launch(calls, fail=False):
    """A runner `launch` stand-in: the writer gets one paragraph with a real quote, the checker gets yeses."""

    def launch(cfg, role, text, cwd, log_dir):
        calls.append((role, text[:20]))
        if fail:
            return False, Path(log_dir)
        if 'You check a description' in text:
            n = len(re.findall(r'^\d+\. ', text, re.M))
            says = json.dumps({'answers': ['yes'] * n})
        else:
            area = re.search(r'^Area: (\S+)', text, re.M).group(1)
            path = next(iter(json.loads(text.split('````json\n', 1)[1].rsplit('\n````', 1)[0])))
            quote = 'def %s_7():' % path.split('/')[0]  # a line of that area's file
            says = json.dumps(
                {
                    'paragraphs': [
                        {
                            'text': 'The %s area does things.' % area,
                            'files': [path],
                            'quotes': [{'path': path, 'quote': quote}],
                        }
                    ]
                }
            )
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        log = Path(log_dir) / 'agent.log'
        log.write_text('$ x\nexit 0\n--- prompt\n%s\n--- stdout\n%s\n--- stderr\n' % (text, says))
        return True, log

    return launch


class TheRunnersPassRefreshesALittle(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.p.areas()
        sh(self.p.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.cfg = dict(CFG, analysis='on', analysis_runs_per_day=100, analysis_paragraphs_per_landing=10)

    def maybe(self, calls, **kw):
        said = []
        got = tick.maybe(self.p.root, self.cfg, said.append, launch=stand_in_launch(calls, **kw))
        return got, said

    def test_off_does_nothing_and_asks_nothing(self):
        calls = []
        self.cfg['analysis'] = 'off'
        self.assertIsNone(self.maybe(calls)[0])
        self.assertEqual(calls, [])

    def test_one_area_is_written_and_checked_per_pass_most_imported_first_then_the_next(self):
        calls = []
        first, _ = self.maybe(calls)
        self.assertEqual((first['wrote'], first['kept']), (1, 1))
        self.assertEqual([c[0] for c in calls], ['spec_writer', 'spec_writer'])  # one writer run, one checker run
        self.assertEqual(sum(1 for a in ('api', 'web', 'core') if store.read(self.p.root, a)), 1)
        self.maybe(calls)
        self.assertEqual(sum(1 for a in ('api', 'web', 'core') if store.read(self.p.root, a)), 2)

    def test_the_paragraphs_of_one_landing_are_bounded_across_passes_and_a_new_landing_starts_again(self):
        self.cfg['analysis_paragraphs_per_landing'] = 2
        calls = []
        for _ in range(4):
            self.maybe(calls)
        described = sum(1 for a in ('api', 'web', 'core') if (store.read(self.p.root, a) or {}).get('paragraphs'))
        self.assertEqual(described, 2)  # two paragraphs of this landing, and then no run is started
        before = len(calls)
        self.maybe(calls)
        self.assertEqual(len(calls), before)
        (self.p.root / 'api/src/other.py').write_text('x = "changed"\n')
        self.p.commit('a landing')
        self.p.areas()
        sh(self.p.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.maybe(calls)
        self.assertGreater(len(calls), before)  # the new landing may rewrite again

    def test_the_days_runs_bound_it_and_the_checkers_runs_count(self):
        self.cfg['analysis_runs_per_day'] = 1
        calls = []
        got, _ = self.maybe(calls)
        self.assertEqual(len(calls), 1)  # the writer's run used the day's one; the checker's is not started
        self.assertTrue(run.load(self.p.root)['capped'] or got['capped'])

    def test_a_model_that_fails_is_said_in_words_and_never_raises_into_the_pass(self):
        got, said = self.maybe([], fail=True)
        self.assertIsNone(got)
        self.assertTrue(said and said[0].startswith('analysis not refreshed:'), said)

    def test_the_runners_end_of_pass_calls_it_only_when_the_setting_is_on(self):
        for setting, calls in (('off', 0), ('on', 1)):
            with mock.patch.object(tick, 'maybe') as m, mock.patch.object(runner.git, '__call__', create=True):
                cfg = dict(CFG, analysis=setting, checks_on='machine')
                try:
                    runner.after_pass(mock.Mock(), cfg, self.p.root, out=lambda *a: None)
                except Exception:  # noqa: BLE001  the rest of the pass is not what is tested here
                    pass
                self.assertEqual(m.call_count, calls, setting)


class NoRunStartsWhereNoAgentMay(unittest.TestCase):
    """The refresh asked for directly (the runner's pass has a check of its own too, tested in test_w22_controls): a
    halt, a pause of the team, of the spec writer or of a side, and another runner holding the project each stop it
    before any model run starts; the same step with none of them runs the writer and the checker."""

    def setUp(self):
        self.p = Project()
        self.p.areas()
        sh(self.p.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.cfg = dict(CFG, analysis='on', checks_on='machine', analysis_runs_per_day=100, main='main')
        self.calls = []
        patcher = mock.patch.object(tick.model, 'launcher', lambda cfg, root: stand_in_launch(self.calls))
        patcher.start()
        self.addCleanup(patcher.stop)

    def after_pass(self, gh=None):
        """The refresh asked for directly, as the runner's pass asks it: the analysis's own check is what holds."""
        tick.maybe(self.p.root, self.cfg, lambda *a: None, gh=gh or mock.Mock())
        return len(self.calls)

    def test_with_nothing_held_the_writer_and_the_checker_run(self):
        with mock.patch.object(runner.halts, 'hold', return_value=''):
            self.assertEqual(self.after_pass(), 2)

    def test_a_halt_stops_it(self):
        runner.halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        runner.halt_file(self.p.root).write_text('a block that halts the team')
        self.assertEqual(self.after_pass(), 0)

    def test_a_pause_of_the_team_the_spec_writer_or_a_side_stops_it(self):
        for scope in ('team', 'role:spec_writer', 'side:primary', 'side:secondary'):
            self.calls.clear()
            with mock.patch.object(controls, 'in_force', return_value={scope: 'pause'}):
                self.assertEqual(self.after_pass(), 0, scope)

    def test_another_runner_holding_the_project_stops_it(self):
        with mock.patch.object(runner.halts, 'hold', return_value='another runner holds this project'):
            self.assertEqual(self.after_pass(), 0)


if __name__ == '__main__':
    unittest.main()
