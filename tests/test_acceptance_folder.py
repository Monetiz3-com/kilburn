"""Where a project keeps its acceptance tests is its setting (`acceptance_paths`, `acceptance_tests`): a helper that
lives there is never the code the task builds, in whichever folder the project put it. Through the merge job's pass."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from repo_helpers import Project, manifest

HELPER = 'def one():\n    return 1\n'
TEST = (
    'import unittest\nfrom %s import helper\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n'
    '        self.assertEqual(helper.one(), 2)\n'
)


@slow
class AHelperUnderTheProjectsOwnAcceptanceFolder(unittest.TestCase):
    def graded(self, folder, helper):
        """A spec whose acceptance test (in `folder`, which the project set) imports `helper`'s package."""
        rules = {
            'acceptance_paths': [folder + '/**'],
            'acceptance_tests': [folder + '/**/test_*.py'],
            'acceptance_test_cmd': 'python3 -m unittest {path}',
            'acceptance_ran_patterns': ['^Ran [1-9]'],
        }
        p = Project(rules=rules, files={helper + '/helper.py': HELPER, helper + '/__init__.py': ''})
        files = dict(
            manifest('T5', ['**'], 'python3 -m unittest %s/T5/test_a.py' % folder),
            **{folder + '/T5/__init__.py': '', folder + '/T5/test_a.py': TEST % helper.replace('/', '.')},
        )
        files.update({folder + '/__init__.py': ''} if folder != helper else {})
        p.pr('T5.s', files)
        return p.run()[0][0]

    def test_in_the_default_folder_the_helper_is_not_the_task_code(self):
        said = self.graded('tests/acceptance', 'tests/acceptance')
        self.assertNotIn('imports or reads code under the paths', said)
        self.assertIn('graded', said)

    def test_in_a_folder_the_project_set_it_is_not_either(self):
        said = self.graded('qa', 'qa')
        self.assertNotIn('imports or reads code under the paths', said)
        self.assertIn('graded', said)

    def test_a_helper_outside_the_acceptance_folder_is_still_the_task_code(self):
        said = self.graded('qa', 'lib')  # the paths of the task are `**`: lib/ is what its build writes
        self.assertIn('imports or reads code under the paths', said)


if __name__ == '__main__':
    unittest.main()
