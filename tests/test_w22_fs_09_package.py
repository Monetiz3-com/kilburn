"""The words that say which repository set-up acts on live in `freshstart/repo.py`, and set-up still uses them."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import repo
from onboarding import setup

from helpers import repo_with_origin, sh


class WhichRepository(unittest.TestCase):
    def scratch(self, url='https://github.com/acme/widgets.git'):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', url)
        return tmp, root

    def test_set_up_and_doctor_use_the_functions_of_the_package(self):
        self.assertIs(setup.detect_repo, repo.detect_repo)
        self.assertIs(setup.repo_address_problems, repo.repo_address_problems)

    def test_init_writes_the_repository_of_the_folders_address(self):
        tmp, root = self.scratch()
        setup.init(root, apply=True, out=lambda *_: None)
        self.assertEqual(json.loads((root / '.factory' / 'config.json').read_text())['repo'], 'acme/widgets')

    def test_a_settings_file_that_names_another_repository_is_named_with_both(self):
        tmp, root = self.scratch()
        said = []
        bad = setup.repo_address_problems({'repo': 'other/thing'}, root, said.append)
        self.assertEqual(bad, ['repo address'])
        self.assertIn('acme/widgets', said[0])
        self.assertIn('other/thing', said[0])

    def test_a_matching_settings_file_goes_on_whatever_the_letter_case(self):
        tmp, root = self.scratch()
        said = []
        self.assertEqual(setup.repo_address_problems({'repo': 'ACME/Widgets'}, root, said.append), [])
        self.assertEqual(said, [])


if __name__ == '__main__':
    unittest.main()
