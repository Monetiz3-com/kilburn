"""The bound on cost (the analysis, N5): the day's runs are counted, the checker's with the writer's, and the one past
the limit is not started; areas are taken most-imported first; one refresh rewrites at most so many paragraphs; what
waits is said by the status of the analysis; and the settings are read from main only."""

import contextlib
import io
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import report, run, store
from test_analysis_store import Project, sh

from fake import CFG
from sfk import mergejob
from sfk.common import DEFAULTS, kind_problems


def stand_ins(per_area=1):
    """A writer and a checker that each ask once (as the real ones do for a one-paragraph area), keeping one."""
    seen = {'asked': [], 'order': []}

    def write(root, ref, area, ask):
        seen['order'].append(area)
        ask('write ' + area)
        store.write(root, area, {'area': area, 'paragraphs': [{'text': 't', 'files': [], 'verdict': 'unchecked'}]})
        return {'kept': per_area, 'dropped': []}

    def check(root, ref, area, ask, same):
        ask('check ' + area)
        return {'kept': per_area, 'dropped': 0}

    return seen, (write, check)


class TheDaysRunsAreCounted(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.ref = sh(self.p.root, 'rev-parse', 'HEAD')
        self.areas = ['area%03d' % i for i in range(300)]

    def go(self, cfg, **kw):
        seen, steps = stand_ins()
        ask = lambda prompt: seen['asked'].append(prompt) or '{}'  # noqa: E731
        with mock.patch.object(run, 'order', lambda root, ref, areas: sorted(areas)):
            got = run.refresh(self.p.root, cfg, self.ref, self.areas, ask, ask, steps=steps, **kw)
        return seen, got

    def test_the_forty_first_run_is_not_started_on_three_hundred_areas_and_the_checkers_runs_count(self):
        cfg = dict(CFG, analysis_runs_per_day=40, analysis_paragraphs_per_landing=1000)
        seen, got = self.go(cfg)
        self.assertEqual(len(seen['asked']), 40)  # twenty areas: a writer run and a checker run each
        self.assertEqual(got['wrote'], 20)
        self.assertTrue(got['capped'])
        self.assertEqual(len(got['waiting']), 280)
        self.assertEqual(run.runs_today(self.p.root), 40)

    def test_a_second_refresh_the_same_day_starts_nothing_and_a_new_day_starts_again(self):
        cfg = dict(CFG, analysis_runs_per_day=40, analysis_paragraphs_per_landing=1000)
        self.go(cfg)
        seen, got = self.go(cfg)
        self.assertEqual(seen['asked'], [])
        with mock.patch.object(run, 'fmt', lambda t: '2099-01-01T00:00:00Z'):
            seen, got = self.go(cfg)
        self.assertGreater(len(seen['asked']), 0)

    def test_one_landing_rewrites_at_most_so_many_paragraphs_and_the_rest_wait(self):
        cfg = dict(CFG, analysis_runs_per_day=1000, analysis_paragraphs_per_landing=3)
        seen, got = self.go(cfg)
        self.assertEqual((got['wrote'], len(got['waiting']), got['capped']), (3, 297, False))

    def test_areas_are_taken_most_imported_first_and_only_those_that_need_it(self):
        cfg = dict(CFG, analysis_runs_per_day=1000, analysis_paragraphs_per_landing=1000)
        ranks = {'b': 5, 'a': 1, 'c': 9}
        self.areas = ['a', 'b', 'c']
        store.write(self.p.root, 'a', {'area': 'a', 'paragraphs': []})  # an empty description needs doing too
        seen, steps = stand_ins()
        ask = lambda prompt: '{}'  # noqa: E731
        with mock.patch('codemap.query.area', lambda root, ref, a: {'imports_in': [0] * ranks[a]}):
            run.refresh(self.p.root, cfg, self.ref, self.areas, ask, ask, steps=steps)
        self.assertEqual(seen['order'], ['c', 'b', 'a'])

    def test_a_description_that_is_fresh_is_not_written_again(self):
        held = store.blobs(self.p.root, self.ref)
        path = sorted(held)[0]
        store.write(
            self.p.root,
            'api',
            {'paragraphs': [{'text': 't', 'verdict': 'checked', 'files': [{'path': path, 'blob': held[path]}]}]},
        )
        self.assertFalse(run.needs(self.p.root, 'api', held))
        self.assertTrue(run.needs(self.p.root, 'web', held))
        self.assertTrue(run.needs(self.p.root, 'api', {path: 'another-blob'}))

    def test_status_says_how_many_areas_wait_and_why(self):
        self.p.areas()
        cfg = dict(CFG, analysis_runs_per_day=2, analysis_paragraphs_per_landing=1000)
        seen, steps = stand_ins()
        ask = lambda prompt: '{}'  # noqa: E731
        run.refresh(self.p.root, cfg, self.ref, ['api', 'web', 'core'], ask, ask, steps=steps)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            report.status(self.p.root, ['status'])
        said = out.getvalue()
        self.assertIn('2 areas wait to be described or described again: the day', said)


class TheSettingsAreReadFromMainOnly(unittest.TestCase):
    def test_the_three_settings_are_known_with_their_kinds_and_are_rules(self):
        self.assertEqual(
            [DEFAULTS[k] for k in ('analysis', 'analysis_runs_per_day', 'analysis_paragraphs_per_landing')],
            ['off', 40, 10],
        )
        for k in ('analysis', 'analysis_runs_per_day', 'analysis_paragraphs_per_landing'):
            self.assertIn(k, mergejob.RULE_KEYS)
        self.assertEqual(kind_problems(dict(CFG, analysis='maybe')), ["analysis must be 'off' or 'on', not 'maybe'"])
        self.assertTrue(kind_problems(dict(CFG, analysis_runs_per_day=0)))
        self.assertTrue(kind_problems(dict(CFG, analysis_paragraphs_per_landing='many')))


if __name__ == '__main__':
    unittest.main()
