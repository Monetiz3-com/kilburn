"""Doctor says when `gh` is signed in as another account than the runner's: with two accounts signed in, a switch to
the builder would make the runner act as the builder."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from sfk.common import FactoryError


class Signed:
    def __init__(self, login):
        self.who = login

    def login(self):
        if isinstance(self.who, Exception):
            raise self.who
        return self.who


def cfg(runner='owner', token=''):
    return {'repo': 'org/practice', 'accounts': {'runner': runner}, 'tokens': {'runner': token}}


class TheRunnersSignIn(unittest.TestCase):
    def test_gh_switched_to_the_builder_is_a_problem_naming_both_and_the_switch_back(self):
        line = setup.runner_sign_in(cfg(), Signed('the-builder'))
        self.assertTrue(line.startswith('PROBLEM '), line)
        self.assertIn('signed in as the-builder', line)
        self.assertIn("the runner's account is owner", line)
        self.assertIn('Switch the GitHub command line tool back to owner', line)

    def test_the_runners_own_login_in_any_case_is_fine(self):
        self.assertEqual(setup.runner_sign_in(cfg(), Signed('Owner')), '')

    def test_a_runner_with_a_token_of_its_own_or_no_name_is_not_this_check(self):
        self.assertEqual(setup.runner_sign_in(cfg(token='RUNNER_TOKEN'), Signed('the-builder')), '')
        self.assertEqual(setup.runner_sign_in(cfg(runner=''), Signed('the-builder')), '')

    def test_no_answer_from_github_says_nothing_here(self):
        self.assertEqual(setup.runner_sign_in(cfg(), Signed(FactoryError('offline'))), '')


if __name__ == '__main__':
    unittest.main()
