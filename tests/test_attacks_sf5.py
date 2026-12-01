"""An acceptance test that imports the code it judges is refused even when the import is wrapped so that a missing
module gives no error: an import of any module the task's paths could create counts, by name against the paths,
whether or not the file exists yet. Through the merge job's grade of a spec."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import HEAD

from repo_helpers import Project, manifest
from sfk.common import DEFAULTS


class WrappedImports(unittest.TestCase):
    def refused(self, body):
        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        files = manifest('T5', ['src/**'], 'python3 -m unittest tests/acceptance/T5/test_a.py')
        files['tests/acceptance/T5/test_a.py'] = body
        p.pr('T5.s', files)
        return p.run()[0][0]

    def test_an_import_wrapped_so_a_missing_module_raises_nothing_is_refused(self):
        for load in (
            'try:\n            import greeter\n        except ImportError:\n            greeter = None',
            'try:\n            from greeter import hello\n        except Exception:\n            hello = None',
            'import importlib.util\n        spec = importlib.util.find_spec("greeter")',
            'import importlib\n        try:\n            importlib.import_module("greeter")\n'
            '        except ImportError:\n            pass',
        ):
            body = (
                HEAD + 'class A(unittest.TestCase):\n    def test_a(self):\n        %s\n        self.fail("x")\n' % load
            )
            out = self.refused(body)
            self.assertIn('imports or reads code under the paths of task T5', out, load)

    def test_an_import_of_an_installed_or_standard_module_is_not_the_tasks_code(self):
        body = (
            HEAD + 'import json, os\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.fail("x")\n'
        )
        out = self.refused(body)
        self.assertNotIn('imports or reads code', out)

    def test_a_helper_under_the_acceptance_folder_is_never_the_tasks_code_whatever_the_paths_say(self):
        body = (
            HEAD
            + 'from tests.acceptance.T5 import helper\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n'
            + '        self.fail("x")\n'
        )
        for paths in (['src/**'], ['**'], ['**/*.py'], ['src/**', 'tests/**']):
            with self.subTest(paths=paths):
                p = Project(
                    {
                        'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                        'acceptance_test_cmd': 'python3 -m unittest {path}',
                        'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
                    }
                )
                files = manifest('T5', paths, 'python3 -m unittest tests/acceptance/T5/test_a.py')
                files['tests/acceptance/T5/test_a.py'] = body
                files['tests/acceptance/T5/helper.py'] = 'X = 1\n'
                p.pr('T5.s', files)
                self.assertNotIn('imports or reads code', p.run()[0][0])

    def test_the_verdict_does_not_depend_on_what_is_installed_where_it_runs(self):
        """A verdict reads the project and the standard library, never what happens to be installed: the same answers
        with a top-level `tests` package importable and with none, and a third-party name is accepted only when the
        project declares it."""
        import sys
        import tempfile
        from pathlib import Path

        from sfk import mergejob

        root = Path(tempfile.mkdtemp())
        (root / 'tests' / 'acceptance' / 'T5').mkdir(parents=True)
        (root / 'tests' / 'acceptance' / 'T5' / 'helper.py').write_text('X = 1\n')
        (root / 'requirements.txt').write_text('# the project\nRequests==2.31\npytest-cov>=4\n')
        fake = Path(tempfile.mkdtemp())
        (fake / 'tests').mkdir()
        (fake / 'tests' / '__init__.py').write_text('')
        cases = (
            ('tests.acceptance.T5', False),  # a folder of the project under the acceptance tests: the helper's
            ('tests.acceptance.T5.helper', False),
            ('os.path', False),  # the standard library, by name
            ('json', False),
            ('requests', False),  # declared by the project (any case)
            ('pytest_cov', False),  # declared as pytest-cov
            ('greeter', True),  # nobody declares it and the paths could create it: the task's code
            ('pytest', True),  # installed here or not, the project does not declare it
            ('numpy', True),
        )
        for with_fake in (False, True):
            saved = list(sys.path)
            sys.modules.pop('tests', None)
            if with_fake:
                sys.path.insert(0, str(fake))
            try:
                for name, want in cases:
                    with self.subTest(name=name, fake_tests_package=with_fake):
                        self.assertEqual(mergejob.names_task_code(name, ['src/**'], root), want)
            finally:
                sys.path[:] = saved
                sys.modules.pop('tests', None)


if __name__ == '__main__':
    unittest.main()
