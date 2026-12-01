"""The set-up question about the analysis, through the real interview of an existing project: nothing is asked where no
model tool is signed in; where one is, what describing the code would take is said first, then that it starts model runs
on the subscription, and Enter means no (nothing is written); yes writes the setting."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_adopt as tad
from analysis import setup as analysis_setup


class TheSetUpQuestion(unittest.TestCase):
    setUp = tad.AD4NothingAsksTheOwnerToEditAFile.setUp
    project = tad.AD4NothingAsksTheOwnerToEditAFile.project
    run_set_up = tad.AD4NothingAsksTheOwnerToEditAFile.run_set_up

    def signed(self, yes=True):
        patch = mock.patch.object(analysis_setup, 'signed_in', lambda cfg: yes)
        patch.start()
        self.addCleanup(patch.stop)

    def test_nowhere_a_model_tool_is_signed_in_nothing_is_asked_and_nothing_is_written(self):
        self.signed(False)
        self.project()
        cfg, said = self.run_set_up(analysis='y')  # an answer nobody asked for is not read
        self.assertNotIn('analysis', cfg)
        self.assertNotIn('I read your code', said)  # not even what it would take: nothing is asked

    def test_where_one_is_the_cost_is_said_first_then_the_question_and_yes_writes_the_setting(self):
        self.signed()
        self.project()
        cfg, said = self.run_set_up(analysis='y')
        self.assertEqual(cfg['analysis'], 'on')
        self.assertIn('I read your code:', said)
        self.assertIn('To describe the other', said)
        self.assertIn('starts model runs on your subscription', analysis_setup.QUESTION)  # the cost, before it runs

    def test_enter_means_no_and_no_is_not_written(self):
        self.signed()
        self.project()
        for answer in ({}, {'analysis': 'n'}):
            cfg, said = self.run_set_up(**answer)
            self.assertNotIn('analysis', cfg, answer)
            self.assertIn('I read your code:', said)  # what it would take was said before the question

    def test_when_what_it_would_take_cannot_be_told_nothing_is_asked(self):
        self.signed()
        self.project()
        with mock.patch.object(analysis_setup.report, 'report', side_effect=OSError('no map here')):
            cfg, said = self.run_set_up(analysis='y')
        self.assertNotIn('analysis', cfg)
        self.assertIn('I could not tell what describing the code would take (no map here), so I do not ask.', said)

    def test_when_git_cannot_list_the_files_it_is_said_plainly_and_nothing_is_asked(self):
        from codemap import MapError

        self.signed()
        self.project()
        with mock.patch.object(analysis_setup.report, 'report', side_effect=MapError('git ls-tree failed: simulated')):
            cfg, said = self.run_set_up(analysis='y')
        self.assertNotIn('analysis', cfg)
        self.assertNotIn('Traceback', said)
        self.assertIn('I could not read the files of the project (git ls-tree failed: simulated)', said)

    def test_a_tool_with_no_sign_in_file_is_not_signed_in_and_one_with_a_file_is(self):
        import tempfile
        from pathlib import Path

        folder = Path(tempfile.mkdtemp())

        class Tool:
            @classmethod
            def signin_source(cls):
                return folder / 'creds.json'

        class Bare:
            @classmethod
            def signin_source(cls):
                return None

        cfg = {'models': {'primary': {}}}
        with mock.patch.object(analysis_setup.adapters, 'for_model', lambda side: Tool()):
            self.assertFalse(analysis_setup.signed_in(cfg))
            (folder / 'creds.json').write_text('{}')
            self.assertTrue(analysis_setup.signed_in(cfg))
        with mock.patch.object(analysis_setup.adapters, 'for_model', lambda side: Bare()):
            self.assertFalse(analysis_setup.signed_in(cfg))  # a tool with no sign-in to look for is not signed in


if __name__ == '__main__':
    unittest.main()
