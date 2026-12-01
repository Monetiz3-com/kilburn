"""Three settings the owner may change, each read where it is used (57, 58, 59)."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
import test_plan

from helpers import repo_with_origin
from repo_helpers import commit_all, git_
from sfk import agents, common, plan, runner


def project_with(config, files=None):
    root = test_plan.plan_dir(**(files or {}))
    (root / '.factory').mkdir(exist_ok=True)
    (root / '.factory' / 'config.json').write_text(
        json.dumps(dict({'repo': 'acme/widgets', 'project': 'existing', 'map': 'off'}, **config))  # not about the map
    )
    return root


def run(root, *cmd):
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = factory.main(list(cmd))
    return code, out.getvalue() + err.getvalue()


class WaveAndTaskSizeAreHeldByTheSettings(unittest.TestCase):
    """59: the limits come from `wave_size` and `task_lines_max`; a constant in their place fails these."""

    def test_a_wave_of_three_tasks_passes_at_three_and_fails_at_two_through_plan_check(self):
        w = test_plan.wave([test_plan.task('A'), test_plan.task('B', ['R-2']), test_plan.task('C')])
        files = {'docs/plan/wave-1.json': w}
        code, said = run(project_with({'wave_size': 2}, files), 'plan', 'check')
        self.assertEqual(code, 1, said)
        self.assertIn('wave size 2', said)
        self.assertEqual(run(project_with({'wave_size': 3}, files), 'plan', 'check')[0], 0)

    def test_a_task_sized_over_the_limit_fails_and_under_it_passes_through_plan_check(self):
        w = test_plan.wave([test_plan.task('A', size=300), test_plan.task('B', ['R-2'])])
        files = {'docs/plan/wave-1.json': w}
        code, said = run(project_with({'task_lines_max': 200}, files), 'plan', 'check')
        self.assertEqual(code, 1, said)
        self.assertIn('300', said)
        self.assertEqual(run(project_with({'task_lines_max': 400}, files), 'plan', 'check')[0], 0)


class TheRunnerWaitIsTheSetting(unittest.TestCase):
    """58: `runner_interval_seconds` is the one name of the wait between passes, for the runner and for the page."""

    def test_factory_run_waits_as_long_as_the_setting_says(self):
        root = project_with({'runner_interval_seconds': 900})
        with (
            mock.patch.object(runner, 'loop') as loop,
            mock.patch.object(factory, 'runner_gh', return_value=None),
            mock.patch.object(factory, 'ready', side_effect=lambda cfg: cfg),
        ):
            self.assertEqual(run(root, 'run')[0], 0)
        self.assertEqual(loop.call_args.kwargs['interval'], 900)

    def test_there_is_no_second_way_to_say_it(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            run(project_with({}), 'run', '--interval', '900')


class LessonsAreCutWhereTheSettingSays(unittest.TestCase):
    """57: `lessons_max_lines` is what agents read, as it is for the merge job and the lessons proposal."""

    def lessons(self, setting):
        tmp, root = repo_with_origin()
        body = '# Lessons\n\n## Build\n' + ''.join('- line %d\n' % i for i in range(250)) + '\n## Review\n'
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'lessons.md').write_text(body)
        commit_all(root, 'lessons')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        cfg = dict(common.DEFAULTS, lessons_max_lines=setting)
        return agents.lessons(root, cfg, 'builder')

    def test_a_setting_of_three_hundred_lets_two_hundred_and_fifty_lines_through_and_a_smaller_one_cuts(self):
        self.assertIn('- line 249', self.lessons(300))
        cut = self.lessons(40)
        self.assertIn('- line 39', cut)
        self.assertNotIn('- line 40\n', cut + '\n')
        self.assertIn('cut at 40 lines', cut)


_ = (Path, tempfile, plan)

if __name__ == '__main__':
    unittest.main()
