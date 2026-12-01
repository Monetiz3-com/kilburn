"""The first hour: set-up needs only the owner's own answers, and the owner's own login can be the account that lands
work, so a first run needs two agent accounts."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from onboarding import setup, wizard

from fake import CFG, FakeGitHub
from sfk.common import FactoryError

OWNERS_OWN = {'repo': 'acme/practice', 'project': 'new', 'builder': 'bot-b', 'reviewer': 'bot-r', 'owners': 'owner'}


class TheOwnerAnswersOnlyTheirOwnQuestions(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp
    written = test_wizard.NineQuestions.written

    def run_with(self, answers):
        lines = []
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        code = wizard.run(
            self.root,
            out=lines.append,
            answers=dict({'runner': runner.login()}, **dict(answers, write='y', doctor='n')),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        return code, lines, runner.login()

    def test_the_owners_answers_alone_and_their_own_login_as_the_lander_set_up_and_pass_the_doctor(self):
        _code, lines, me = self.run_with(dict(OWNERS_OWN, logins_in='config', merger='owner-login'))
        cfg = dict(CFG, **self.written())
        cfg['tokens'] = dict(CFG['tokens'])
        self.assertEqual((cfg['accounts']['builder'], cfg['accounts']['reviewer']), ('bot-b', 'bot-r'))
        said = []
        with (
            mock.patch('onboarding.setup.GitHub') as gh,
            mock.patch('onboarding.setup.lander_on_main', return_value='old'),
        ):
            gh.return_value.login.return_value = me
            cfg['accounts']['merger'] = me
            bad = setup.merge_checks(cfg, said.append)
        self.assertNotIn('merger', bad, said)
        self.assertTrue([x for x in said if x.startswith('ok      merger acts as')], said)

    def test_the_owners_login_as_the_lander_is_accepted_but_not_as_the_approving_name(self):
        _code, _lines, me = self.run_with(dict(OWNERS_OWN, logins_in='config', merger='owner-login'))
        with self.assertRaises(FactoryError) as why:
            self.run_with(dict(OWNERS_OWN, logins_in='config', merger='owner-login', owners='owner-login'))
        self.assertIn('owners', str(why.exception))


class TheOwnersOwnLoginLandsWorkInPracticeOnly(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def go(self, **answers):
        runner = FakeGitHub()
        return wizard.run(
            self.root,
            out=lambda *_: None,
            answers=dict(OWNERS_OWN, logins_in='config', runner=runner.login(), merger=runner.login(), **answers),
            env={},
            prove=lambda *a: [],
            gh=(runner, FakeGitHub()),
        )

    def test_set_up_refuses_it_for_real_work_and_takes_it_for_practice(self):
        with self.assertRaises(FactoryError) as why:
            self.go(mode='real', understood='yes')
        self.assertIn('needs its own landing account', str(why.exception))
        self.go(mode='practice')  # the same answers in practice are taken

    def test_the_doctor_says_so_in_practice_and_calls_it_a_problem_in_real_mode(self):
        def lines(mode):
            cfg = dict(CFG, merge_mode='job', mode=mode, tokens=dict(CFG['tokens']))
            cfg['accounts'] = dict(CFG['accounts'], merger='me', runner='me')
            said = []
            with (
                mock.patch('onboarding.setup.GitHub') as gh,
                mock.patch('onboarding.setup.lander_on_main', return_value='old'),
            ):
                gh.return_value.login.return_value = 'me'
                bad = setup.merge_checks(cfg, said.append)
            return bad, said

        bad, said = lines('practice')
        self.assertEqual(bad, [])
        self.assertTrue([x for x in said if 'landed under your own login: practice only' in x], said)
        bad, said = lines('real')
        self.assertEqual(bad, ['merger'])
        self.assertTrue([x for x in said if x.startswith('PROBLEM') and 'your own login' in x], said)


if __name__ == '__main__':
    unittest.main()
