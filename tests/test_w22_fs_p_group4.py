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
            [('Is this the repository you mean', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')]
        )
        self.assertTrue([q for q in self.asked if q.startswith('Your remote is https://github.com/acme/widgets')])
        self.assertIn('wrote .factory/config.json', self.said())  # a typed yes goes on to the write

    def enter_then(self, word):
        """An owner who presses Enter first, and types `word` when the same question comes again."""
        replies = iter(['', word])
        return lambda: next(replies)

    def test_an_ask_that_only_ever_answers_with_enter_is_refused_after_exactly_the_bound_and_not_before(self):
        asked = []

        def enter(prompt):
            asked.append(prompt)
            return ''

        a = wizard.Asker(ask=enter, out=lambda *_: None)
        with self.assertRaises(FactoryError) as e:
            a('deploy_goes_live', 'a question', '', None, blank='Please type y or n.')
        self.assertEqual(len(asked), wizard.BLANK_ASKS)
        self.assertEqual(wizard.BLANK_ASKS, 50)
        self.assertIn('nothing was typed', str(e.exception))

    def test_forty_nine_enters_and_then_a_typed_answer_still_goes_on(self):
        replies = iter([''] * 49 + ['no'])
        a = wizard.Asker(ask=lambda _: next(replies), out=lambda *_: None)
        self.assertEqual(a('deploy_goes_live', 'a question', '', None, blank='Please type y or n.'), 'no')

    def test_enter_at_the_remote_question_asks_again_and_a_typed_yes_goes_on(self):
        self.remote('https://github.com/acme/widgets.git')
        self.by_hand(
            [('Is this the repository you mean', self.enter_then('y')), ('When a change', 'no'), ('Write it', 'y')]
        )
        asked = [q for q in self.asked if q.startswith('Your remote is https://github.com/acme/widgets.git.')]
        self.assertEqual(len(asked), 2)  # Enter did not end set-up: the question came again
        self.assertIn('Please type y or n (n stops set-up).', self.said())
        self.assertIn('Is this the repository you mean? (type y or n)', asked[0])
        self.assertIn('wrote .factory/config.json', self.said())

    def test_enter_at_the_goes_live_question_asks_again_and_a_typed_answer_goes_on(self):
        self.remote('https://github.com/acme/widgets.git')
        self.by_hand(
            [('Is this the repository you mean', 'y'), ('When a change', self.enter_then('no')), ('Write it', 'y')]
        )
        self.assertEqual(len([q for q in self.asked if q.startswith('When a change')]), 2)
        self.assertIn('Please type y or n (n says nothing goes live here; not sure counts as yes).', self.said())
        self.assertIn('wrote .factory/config.json', self.said())

    def test_enter_at_the_cloud_reach_question_asks_again_and_a_typed_answer_goes_on(self):
        self.remote('https://github.com/acme/widgets.git')
        self.by_hand(
            [
                ('Is this the repository you mean', 'y'),
                ('Can this project', self.enter_then('not sure')),
                ('When a change', 'no'),
                ('Write it', 'y'),
            ]
        )
        self.assertEqual(len([q for q in self.asked if q.startswith('Can this project')]), 2)
        self.assertIn(
            'Please type y or n (n says nothing here reaches a cloud or a server; not sure counts as yes).', self.said()
        )
        self.assertIn('wrote .factory/config.json', self.said())

    def test_a_no_stops_set_up_and_nothing_is_written(self):
        self.remote('https://github.com/acme/widgets.git')
        with self.assertRaises(FactoryError):
            self.by_hand([('Is this the repository you mean', 'n'), ('Write it', 'y')])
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
