"""The remote is the repository the owner named (a typed yes), the two accounts' second sentence, and doctor's line when
the guard's look at the project's scripts did not finish."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import hookprobe, runsigns
from onboarding import setup, wizard
from projectasks import projectqs
from test_chat_words_in_setup import FILE, Setup, second_tools_guard_shown

from fake import CFG
from helpers import sh
from sfk.common import FactoryError


class TheRemoteIsTheRepositoryNamed(Setup):
    def setUp(self):
        second_tools_guard_shown(self)  # this test is about something else than the arrangement of tools
        super().setUp()
        real = _paths.real_same_repository()
        real.__enter__()
        self.addCleanup(real.__exit__, None, None, None)

    def remote(self, url):
        sh('git', 'remote', 'set-url', 'origin', url, cwd=self.root)

    def test_the_same_repository_asks_a_typed_question_and_goes_on_with_a_yes(self):
        self.remote('https://github.com/acme/widgets.git')
        self.by_hand(
            [('is this the same repository', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')]
        )
        self.assertTrue([q for q in self.asked if q.startswith('Your remote is https://github.com/acme/widgets')])
        self.assertIn('wrote .factory/config.json', self.said())  # a typed yes goes on to the write

    def test_a_no_stops_set_up_and_nothing_is_written(self):
        self.remote('https://github.com/acme/widgets.git')
        with self.assertRaises(FactoryError):
            self.by_hand([('is this the same repository', 'n'), ('Write it', 'y')])
        self.assertFalse((self.root / '.factory').exists())

    def test_another_repository_stops_before_any_question(self):
        self.remote('https://github.com/acme/other.git')
        with self.assertRaises(FactoryError) as e:  # the owner named acme/widgets, in the answers
            wizard.run(self.root, ask=self.asked.append, out=self.lines.append, answers=dict(FILE), env={})
        self.assertIn('Two repositories are named here', str(e.exception))
        self.assertEqual(self.asked, [])  # nothing was asked

    def test_an_answers_file_cannot_give_the_yes(self):
        self.remote('https://github.com/acme/widgets.git')
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, out=self.lines.append, answers=dict(FILE, repo_same='y'), file=True, env={})
        self.assertIn('"repo_same" must be typed by you', str(e.exception))


class TwoAccountsSecondSentence(unittest.TestCase):
    def test_the_words_say_a_review_from_your_own_login_is_not_your_approval(self):
        self.assertIn('never counts as your approval as the owner', projectqs.POOL_SAYS)
        self.assertIn('the press on the status page, or the typed command', projectqs.POOL_SAYS)


class DoctorSaysTheLookDidNotFinish(unittest.TestCase):
    def doctor(self, root):
        lines = []
        with mock.patch.dict(os.environ, {'HOME': tempfile.mkdtemp()}):
            setup.doctor(dict(copy.deepcopy(CFG), chat_family='claude'), out=lines.append, root=root)
        return [x for x in lines if 'script and build files' in x]

    def project(self, n):
        root = Path(tempfile.mkdtemp())
        sh('git', 'init', '-q', cwd=root)
        for i in range(n):
            (root / ('s%d.sh' % i)).write_text('echo %d\n' % i)
        return root

    def test_a_look_that_tripped_its_bound_is_a_problem_and_a_small_project_is_not(self):
        self.assertEqual(self.doctor(self.project(2)), [])
        with mock.patch.object(runsigns, 'named_why', return_value=[runsigns.INCOMPLETE + 'files:5:5']):
            said = self.doctor(self.project(2))
        self.assertEqual(len(said), 1, said)
        self.assertIn('no script, target or recipe is run by name', said[0])
        self.assertIn('look_files', said[0])
        self.assertEqual(hookprobe.scripts_problem(self.project(1)), '')


if __name__ == '__main__':
    unittest.main()
