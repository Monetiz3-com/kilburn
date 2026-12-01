"""A new Python acceptance test is refused when the files it imports, or a helper beside it, reach the code its task's
build writes through other files that no change touches: a test that imports an unchanged module which imports the
task's file, a helper that imports it, or a chain of three; an import put together at run time in a file it reaches is
refused as well. A test that reaches only code with no path to the task still lands. Through the merge job's grade of
a spec, the map on."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import HEAD

from repo_helpers import Project, manifest
from sfk.common import DEFAULTS

BODY = HEAD + 'class A(unittest.TestCase):\n    def test_a(self):\n        self.fail("x")\n'


class ImportClosure(unittest.TestCase):
    def graded(self, test, others=None, base=None):
        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
                'map': 'on',
            },
            files=dict({'src/__init__.py': '', 'src/other.py': 'Y = 2\n'}, **(base or {})),
        )
        files = manifest('T5', ['src/greet.py'], 'python3 -m unittest tests/acceptance/T5/test_a.py')
        files['tests/acceptance/T5/test_a.py'] = test
        files.update(others or {})
        p.pr('T5.s', files)
        return p.run()[0][0]

    def test_a_test_that_imports_an_unchanged_module_that_imports_the_tasks_file_is_refused(self):
        base = {'src/greet.py': 'X = 1\n', 'src/app.py': 'from src import greet\n'}
        said = self.graded('from src import app\n' + BODY, base=base)
        self.assertIn('reaches code of its task', said)
        self.assertIn('src/app.py', said)

    def test_a_chain_of_three_is_followed(self):
        base = {'src/greet.py': 'X = 1\n', 'src/a.py': 'from src import b\n', 'src/b.py': 'from src import greet\n'}
        self.assertIn('reaches code of its task', self.graded('from src import a\n' + BODY, base=base))

    def test_a_helper_beside_the_test_that_imports_the_tasks_file_is_refused(self):
        base = {'src/greet.py': 'X = 1\n'}
        helper = {'tests/acceptance/T5/helper.py': 'from src import greet\n'}
        said = self.graded('import helper\n' + BODY, helper, base)
        self.assertIn('reaches code of its task', said)

    def test_a_star_import_is_refused_because_a_packages_all_names_modules_nothing_here_follows(self):
        base = {'src/greet.py': 'X = 1\n', 'src/__init__.py': '__all__ = ["greet"]\n'}
        said = self.graded('from src import *\n' + BODY, base=base)
        self.assertIn('imports or reads code under the paths of task T5', said)

    def test_a_package_file_that_imports_the_tasks_file_is_in_the_closure_of_any_module_of_the_package(self):
        base = {'src/greet.py': 'X = 1\n', 'src/__init__.py': 'from src import greet\n', 'src/other.py': 'Y = 2\n'}
        said = self.graded('from src import other\n' + BODY, base=base)
        self.assertIn('reaches code of its task', said)

    def test_relative_imports_in_the_chain_are_followed(self):
        for line in ('from . import greet\n', 'from .greet import X\n'):
            with self.subTest(line):
                base = {'src/greet.py': 'X = 1\n', 'src/app.py': line}
                self.assertIn('reaches code of its task', self.graded('from src import app\n' + BODY, base=base))

    def test_a_helper_reached_by_putting_its_folder_on_the_path_is_refused(self):
        base = {'src/greet.py': 'X = 1\n', 'lib/helper.py': 'from src import greet\n'}
        test = 'import sys\n\nsys.path.insert(0, "lib")\nimport helper\n' + BODY
        self.assertIn('imports or reads code under the paths of task T5', self.graded(test, base=base))

    def test_a_test_that_reaches_only_code_with_no_path_to_the_task_is_not_refused_for_it(self):
        base = {'src/greet.py': 'X = 1\n'}
        said = self.graded('from src import other\n' + BODY, base=base)
        self.assertNotIn('reaches code', said)
        self.assertNotIn('cannot follow', said)

    def test_an_import_put_together_at_run_time_in_a_file_the_test_reaches_is_refused(self):
        app = 'import importlib\nname = "sr" + "c.greet"\nimportlib.import_module(name)\n'
        said = self.graded('from src import app\n' + BODY, base={'src/app.py': app})
        self.assertIn('reaches code of its task', said)


if __name__ == '__main__':
    unittest.main()
