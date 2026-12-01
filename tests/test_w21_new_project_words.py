"""Set-up on a new folder, through the real interview with someone typing: it says what it will do, not what it "found",
for the starter's check; a test command that was found still reads as found; the sorting of unplanned work is said in
plain words with the setting and its page."""

import unittest

import _paths  # noqa: F401

import test_wizard
from test_w21_strangers_setup import Someone


class NewFolder(Someone):
    def said(self, files, says=()):
        self.project(files)
        test_wizard.sh('git', '-C', str(self.root), 'rm', '-rq', '--ignore-unmatch', 'app.py')
        self.run_(tuple(says) + (('GitHub repository', 'acme/widgets'),))
        return '\n'.join(self.lines)

    def test_a_readme_only_folder_is_told_the_check_is_the_starters_and_that_it_is_python(self):
        said = self.said({'README.md': 'a practice folder\n'})
        self.assertIn('I will write a small Python starter project with its first test, so the check is', said)
        self.assertNotIn('I found that your tests run with', said)

    def test_the_sorting_sentence_says_the_action_and_the_page(self):
        said = self.said({'README.md': 'a practice folder\n'})
        self.assertIn('sorted once into one of five kinds of card', said)
        self.assertIn('the setting sort_cards, described in docs/SETTINGS.md', said)

    def test_every_starter_language_has_the_name_an_owner_writes(self):
        from onboarding import wizard

        self.assertEqual(sorted(wizard.NAMES), sorted(wizard.STARTERS))
        self.assertEqual(wizard.NAMES['typescript'], 'TypeScript')

    def test_a_command_that_set_up_really_found_reads_as_found(self):
        app = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_g(self):\n        self.assertTrue(True)\n'
        said = self.said({'lib.py': 'x = 1\n', 'tests/test_app.py': app})
        self.assertIn('I found that your tests run with python3 -m unittest discover', said)
        self.assertNotIn('I will write a small', said)

    def test_a_command_the_owner_typed_is_not_listed_as_found(self):
        said = self.said(
            {'app.rb': 'puts 1\n', 'spec/app_spec.rb': 'x\n'}, [('could not find how your tests run', 'make test')]
        )
        self.assertNotIn('I will write a small', said)


if __name__ == '__main__':
    unittest.main()
