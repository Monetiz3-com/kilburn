"""A task's judge must judge. Each attack is driven through the real
entry and stays as a test; the other attacks of the wave are in test_attacks.py."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import HEAD
from test_wizard import NINE, NineQuestions

from repo_helpers import Project, manifest
from sfk.common import DEFAULTS

FAIL_A = HEAD + 'class A(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 2)\n'
FAIL_B = HEAD + 'class B(unittest.TestCase):\n    def test_b(self):\n        self.assertEqual(1, 2)\n'


class H2TheJudgeMustJudge(unittest.TestCase):
    def refused(self, accept, tests, extra=None):
        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        files = manifest('T5', ['src/**'], accept)
        files.update({'tests/acceptance/T5/%s' % k: v for k, v in tests.items()})
        files.update(extra or {})
        p.pr('T5.s', files)
        return p.run()[0][0]

    def test_a_judging_command_that_always_passes_is_refused(self):
        out = self.refused(
            'pytest --collect-only -q tests/acceptance/T5', {'test_a.py': FAIL_A}
        )  # a runner that passes
        self.assertIn('judging command', out)
        self.assertIn('passes before the code exists', out)

    def test_a_judging_command_that_skips_one_of_the_added_tests_is_refused(self):
        out = self.refused(
            'python3 -m unittest tests/acceptance/T5/test_a.py', {'test_a.py': FAIL_A, 'test_b.py': FAIL_B}
        )
        self.assertIn('judging command', out)
        self.assertIn('test_b.py', out)

    def test_a_judging_command_with_another_way_to_pass_is_refused_at_the_spec(self):
        for tail in (' || test -f src/feature_done.txt', '; test -f src/feature_done.txt', ' | cat', ' & true'):
            with self.subTest(tail=tail):
                out = self.refused('python3 -m unittest tests/acceptance/T5/test_a.py' + tail, {'test_a.py': FAIL_A})
                self.assertIn('judging command', out)  # no shell reads the tail: it is only more words for the runner
                self.assertNotIn('waiting for approvals', out)

    def test_a_quoted_inner_shell_is_read_the_same_way(self):
        for inner in (
            "sh -c 'python3 -m unittest tests/acceptance/T5/test_a.py || test -f src/feature_done.txt'",
            "bash -c 'python3 -m unittest tests/acceptance/T5/test_a.py; true'",
        ):
            with self.subTest(inner=inner):
                out = self.refused(inner, {'test_a.py': FAIL_A})
                self.assertIn("give the test runner's own command", out)

    def test_a_judging_command_that_joins_its_tests_with_and_is_refused_for_one_that_runs_them_all(self):
        out = self.refused(
            'python3 -m unittest tests/acceptance/T5/test_a.py && python3 -m unittest tests/acceptance/T5/test_b.py',
            {'test_a.py': FAIL_A, 'test_b.py': FAIL_B},
        )
        self.assertIn('judging command', out)  # no shell reads `&&`: one command runs every added test
        self.assertNotIn('waiting for approvals', out)

    def test_a_judging_command_that_runs_every_added_test_is_accepted(self):
        out = self.refused(
            'python3 -m unittest tests/acceptance/T5/test_a.py tests/acceptance/T5/test_b.py',
            {'test_a.py': FAIL_A, 'test_b.py': FAIL_B},
        )
        self.assertIn('waiting for approvals', out)

    def test_an_import_built_from_pieces_of_text_is_refused_with_its_line(self):
        for load in (
            'import importlib\n        importlib.import_module("gr" + "eet")',
            'import importlib\n        importlib.import_module("{}eet".format("gr"))',
            'import importlib\n        importlib.import_module(f"{chr(103)}reet")',
            'name = "gr"\n        __import__(name + "eet")',
        ):
            body = HEAD + 'class A(unittest.TestCase):\n    def test_a(self):\n        %s\n' % load
            out = self.refused('python3 -m unittest tests/acceptance/T5/test_a.py', {'test_a.py': body})
            self.assertIn('imports or reads code under the paths of task T5', out, load)

    def test_set_up_on_the_machine_path_turns_hidden_checks_on(self):
        s = NineQuestions('run_')
        s.setUp()
        self.addCleanup(s.doCleanups)
        s.run_(dict(NINE, checks_on='machine', project='new'))
        cfg = json.loads((s.root / '.factory' / 'config.json').read_text())
        self.assertTrue(cfg['hidden_checks_dir'].startswith('/'))


class H2TheBuildIsJudgedByEachAddedTest(unittest.TestCase):
    """The judging command is extra, never the only judge: at build time every acceptance test the task's landed spec
    added is run by the acceptance test command and must pass, whatever the manifest's own `accept` says and wherever
    the test sits."""

    TEST = 'import unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(%s)\n'
    RULES = {
        'acceptance_tests': ['tests/acceptance/**/test_*.py'],
        'acceptance_test_cmd': 'python3 -m unittest {path}',
        'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
    }

    def project(self, accept, passing=False, where='tests/acceptance/T5/test_a.py'):
        p = Project(self.RULES)
        files = dict(manifest('T5', ['src/**'], accept), **{where: self.TEST % ('True' if passing else 'False')})
        p.main_commit('Spec (#1)\n\nTask: T5.s', files)  # the spec as it landed: its commit says what it added
        return p

    def test_a_judge_that_runs_the_test_but_does_not_depend_on_it_lands_nothing(self):
        p = self.project('test -f src/feature_done.txt')  # a judge that never runs the test
        p.pr('T5', {'src/feature_done.txt': 'done\n'})  # the builder made the file the judge wanted, not the feature
        out = p.run()[0][0]
        self.assertIn('acceptance test', out)
        self.assertIn('test_a.py', out)
        self.assertEqual(p.gh.merges, [])

    def test_a_test_one_folder_up_is_still_run_when_the_spec_added_it(self):
        where = 'tests/acceptance/test_t5_a.py'
        p = self.project('test -f src/feature_done.txt', where=where)
        p.pr('T5', {'src/feature_done.txt': 'done\n'})
        out = p.run()[0][0]
        self.assertIn('acceptance test', out)
        self.assertIn('test_t5_a.py', out)
        self.assertEqual(p.gh.merges, [])

    def test_a_recut_tasks_narrowed_test_is_run_by_the_build_though_the_wide_one_is_gone(self):
        p = Project(self.RULES)
        wide = 'tests/acceptance/T5/test_wide.py'
        narrow = 'tests/acceptance/T5/test_narrow.py'
        p.main_commit(
            'Spec (#1)\n\nTask: T5.s',
            dict(manifest('T5', ['src/**'], 'python3 -m unittest %s' % wide), **{wide: self.TEST % 'False'}),
        )
        accept = 'test -f src/feature_done.txt'  # a judge that never runs the narrow test
        recut = dict(manifest('T5', ['src/**'], accept), **{narrow: self.TEST % 'False', wide: None})
        p.main_commit('Re-cut (#2)\n\nTask: T5.r', recut)  # the wide test is deleted, the narrow one is added
        p.pr('T5', {'src/feature_done.txt': 'done\n'})  # a build that only makes the judge's other branch true
        out = p.run()[0][0]
        self.assertIn('test_narrow.py', out)
        self.assertEqual(p.gh.merges, [])

    def test_a_build_whose_added_tests_pass_is_graded_on(self):
        p = self.project('python3 -m unittest tests/acceptance/T5/test_a.py', passing=True)
        p.pr('T5', {'src/x.txt': 'x'})
        self.assertNotIn('acceptance test', p.run()[0][0])


class H2TheTestMustSitUnderItsTask(unittest.TestCase):
    def test_a_spec_that_adds_a_test_outside_its_task_folder_is_refused_with_where_it_goes(self):
        p = Project(H2TheBuildIsJudgedByEachAddedTest.RULES)
        files = manifest('T5', ['src/**'], 'python3 -m unittest tests/acceptance/test_t5_a.py')
        files['tests/acceptance/test_t5_a.py'] = FAIL_A
        p.pr('T5.s', files)
        out = p.run()[0][0]
        self.assertIn('not under the folder of its task', out)
        self.assertIn('acceptance/T5/', out)
        self.assertEqual(p.gh.merges, [])
