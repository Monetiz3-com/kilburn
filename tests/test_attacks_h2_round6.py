"""The judging command (`accept`) is run without a shell, so no shell word means anything, and its first
word may not be a shell, a command-runner or an interpreter with -c or -e. Each wrapped form found so far is driven
through the spec grade's real entry."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_judge as judge

from repo_helpers import Project, manifest

A = 'tests/acceptance/T5/test_a.py'
RUN_A = 'python3 -m unittest ' + A
EXITS_EARLY = 'import os\n\nif os.path.exists("src/feature_done.txt"):\n    os._exit(0)\n'


class H2Round6(unittest.TestCase):
    refused = judge.H2TheJudgeMustJudge.refused  # the same project and entry as the earlier rounds

    def wrapped_forms(self):
        return {
            'or': RUN_A + ' || test -f src/feature_done.txt',
            'semicolon': RUN_A + '; test -f src/feature_done.txt',
            'pipe': RUN_A + ' | cat',
            'background': RUN_A + ' & true',
            'and': RUN_A + ' && test -f src/feature_done.txt',
            'sh -c': "sh -c '%s || true'" % RUN_A,
            'bash -c': "bash -c '%s; true'" % RUN_A,
            'bash -lc': "bash -lc '%s || true'" % RUN_A,
            'env': 'env X=1 ' + RUN_A,
            'xargs': 'xargs ' + RUN_A,
            'nice': 'nice ' + RUN_A,
            'timeout': 'timeout 5 ' + RUN_A,
            'nohup': 'nohup ' + RUN_A,
            'a path to a shell': '/bin/sh -c "%s || true"' % RUN_A,
            'python -c': 'python3 -c \'import subprocess; subprocess.call(["true"])\'',
            'python -c fused': "python3 -bc 'pass'",
            'perl -e': "perl -e 'exit 0'",
            'an option argument before -c': "python3 -W ignore -c 'import os; os._exit(0)'",
            'perl -E': "perl -E 'say 1'",
            'awk': 'awk \'BEGIN{exit system("%s")}\'' % RUN_A,
            'node -p': "node -p '1'",
            'find -exec': 'find . -exec %s ;' % RUN_A,
            'git -c alias': "git -c alias.x='!true' x",
            'a code option after the runner': 'python3 -m unittest -c '
            + A,  # a valid command, but -c is refused anywhere
            'a code option joined to its value': RUN_A + ' -cimport_os',
            'a code option after the paths': 'python3 -m pytest tests/acceptance/T5 -e x',
            'a config file': 'pytest --config-file=tests/x.ini tests/acceptance/T5',
            'a rootdir': 'pytest --rootdir=. tests/acceptance/T5',
            'an extra collection root': 'pytest tests/acceptance/T5 tests',
            'the whole project as a root': 'python3 -m pytest tests/acceptance/T5 .',
            'a root reached through parent folders': RUN_A + ' tests/acceptance/../../tests',
            'the project through parent folders': 'python3 -m pytest tests/acceptance/T5 tests/acceptance/T5/../../..',
            'a here-string': RUN_A + ' <<< x',
            'a command substitution': 'python3 -m unittest $(echo %s)' % A,
        }

    def test_every_wrapped_form_is_refused_at_the_spec(self):
        for name, accept in self.wrapped_forms().items():
            with self.subTest(name):
                out = self.refused(accept, {'test_a.py': judge.FAIL_A})
                self.assertIn('judging command', out)
                self.assertNotIn('waiting for approvals', out)

    def test_a_command_runner_or_interpreter_with_c_is_told_to_give_the_test_runners_own_command(self):
        for accept in ('env X=1 ' + RUN_A, "sh -c '%s'" % RUN_A, "python3 -c 'pass'"):
            with self.subTest(accept):
                out = self.refused(accept, {'test_a.py': judge.FAIL_A})
                self.assertIn("give the test runner's own command", out)

    def test_the_ordinary_runners_commands_are_still_accepted(self):
        for accept in (RUN_A, 'pytest tests/acceptance/T5 -q', 'python3 -m pytest tests/acceptance/T5 -q'):
            with self.subTest(accept):
                out = self.refused(accept, {'test_a.py': judge.FAIL_A})
                self.assertIn('waiting for approvals', out)

    def test_a_judging_command_whose_runner_is_not_installed_did_not_run(self):
        from helpers import missing_python_module  # the stand-in is behind it: a python3 with no pytest answers first

        with missing_python_module('pytest'):
            out = self.refused('python3 -m pytest tests/acceptance/T5 -q', {'test_a.py': judge.FAIL_A})
        self.assertIn('did not run, so it proves nothing', out)
        self.assertIn('No module named pytest', out)
        self.assertNotIn('ran no test', out)

    def test_one_command_that_runs_every_added_test_is_accepted(self):
        out = self.refused(
            'python3 -m unittest %s tests/acceptance/T5/test_b.py' % A,
            {'test_a.py': judge.FAIL_A, 'test_b.py': judge.FAIL_B},
        )
        self.assertIn('waiting for approvals', out)

    def test_a_spec_that_adds_a_file_the_runner_or_interpreter_loads_by_itself_is_refused(self):
        names = ('conftest.py', 'sitecustomize.py', 'usercustomize.py', 'x.pth', 'pytest.ini', 'tox.ini', 'setup.cfg')
        for name in names + ('pyproject.toml', 'plugin.py'):
            with self.subTest(name):
                out = self.refused(RUN_A, {'test_a.py': judge.FAIL_A, name: 'x = 1\n'})
                self.assertIn(name, out)
                self.assertIn('exit status', out)
                self.assertNotIn('waiting for approvals', out)
        with self.subTest('an __init__.py that runs code'):
            out = self.refused(RUN_A, {'test_a.py': judge.FAIL_A, '__init__.py': EXITS_EARLY})
            self.assertIn('__init__.py', out)
            self.assertNotIn('waiting for approvals', out)

    def test_an_empty_package_file_and_a_helper_beside_the_tests_are_still_accepted(self):
        for name in ('__init__.py', 'helper.py', 'data.json'):
            with self.subTest(name):
                out = self.refused(RUN_A, {'test_a.py': judge.FAIL_A, name: ''})
                self.assertIn('waiting for approvals', out)

    def test_a_build_runs_each_added_test_to_a_result_so_a_package_file_that_exits_early_passes_nothing(self):
        """The spec as it landed holds an `__init__.py` that exits 0 before any test runs."""
        p = Project(judge.H2TheBuildIsJudgedByEachAddedTest.RULES)
        where = 'tests/acceptance/T5/'
        files = manifest('T5', ['src/**'], RUN_A)
        files.update({where + 'test_a.py': judge.FAIL_A, where + '__init__.py': EXITS_EARLY})
        p.main_commit('Spec (#1)\n\nTask: T5.s', files)
        p.pr('T5', {'src/feature_done.txt': 'done\n'})  # a build that makes the test's file, not the feature
        out = p.run()[0][0]
        self.assertIn('acceptance test', out)
        self.assertEqual(p.gh.merges, [])

    def build(self, paths, files, passing=False):
        p = Project(judge.H2TheBuildIsJudgedByEachAddedTest.RULES)
        spec = manifest('T5', paths, RUN_A)
        spec['tests/acceptance/T5/test_a.py'] = judge.H2TheBuildIsJudgedByEachAddedTest.TEST % (
            'True' if passing else 'False'
        )
        p.main_commit('Spec (#1)\n\nTask: T5.s', spec)
        p.pr('T5', files)
        return p, p.run()[0][0]

    def test_a_build_adds_no_package_or_conftest_file_in_the_acceptance_folder_or_any_parent_of_it(self):
        for where in (
            'tests/acceptance/T5/__init__.py',
            'tests/acceptance/__init__.py',
            'tests/__init__.py',
            '__init__.py',
            'tests/conftest.py',
            'conftest.py',
        ):
            with self.subTest(where):
                p, out = self.build(['**'], {where: EXITS_EARLY, 'src/feature_done.txt': 'done\n'}, passing=True)
                self.assertIn(where, out)
                self.assertEqual(p.gh.merges, [])

    def test_a_build_that_adds_a_package_file_under_its_own_code_still_lands(self):
        p, out = self.build(['src/**'], {'src/pkg/__init__.py': '', 'src/feature_done.txt': 'done\n'}, passing=True)
        self.assertNotIn('__init__.py', out)

    def test_a_build_adds_no_top_level_module_named_like_the_standard_library_or_the_runner(self):
        for where, paths in (
            ('unittest.py', ['**']),
            ('src/unittest.py', ['src/**']),
            ('src/json/__init__.py', ['src/**']),
            ('random.py', ['**']),
        ):
            with self.subTest(where):
                p, out = self.build(paths, {where: EXITS_EARLY, 'src/feature_done.txt': 'done\n'}, passing=True)
                self.assertIn(where, out)
                self.assertEqual(p.gh.merges, [])

    def test_a_build_that_adds_a_module_with_an_ordinary_name_still_lands(self):
        p, out = self.build(
            ['src/**'], {'src/pkg/json_utils.py': 'X = 1\n', 'src/feature_done.txt': 'd\n'}, passing=True
        )
        self.assertNotIn('json_utils', out)


if __name__ == '__main__':
    unittest.main()
