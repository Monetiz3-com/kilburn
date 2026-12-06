"""The review of set-up's wiring: a typed answer needs a terminal (a pipe is refused), the deploy "no" is recorded only
after the yes to writing, hooks are quoted, the table of accounts is complete and confirmed, and the cost is said
before the first question."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import account, githooks, older
from onboarding import wizard
from test_chat_words_in_setup import FILE, Setup
from test_wizard import FACTORY

from helpers import sh
from sfk import common
from sfk.common import FactoryError

CFG = {
    'accounts': {'builder': 'acme-b', 'reviewer': 'acme-r', 'merger': 'acme-m', 'runner': 'acme-u'},
    'tokens': {},
    'models': {
        'secondary': {'family': 'claude', 'command': ['claude', '-p']},
        'primary': {'family': 'gpt', 'command': ['codex', 'exec', '-']},
    },
}


class APipeIsNotTheOwner(Setup):
    def piped(self, args, text):
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['FACTORY_ROOT'] = str(self.root)
        return subprocess.run(
            [sys.executable, str(FACTORY), 'setup'] + args,
            env=env,
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )

    def test_the_typed_words_given_through_a_pipe_are_refused_in_plain_words_and_nothing_is_written(self):
        answers = self.root.parent / 'answers.json'
        answers.write_text(json.dumps({k: v for k, v in FILE.items() if k not in ('write',)}))
        for args in (['--answers', str(answers)], []):
            with self.subTest(args=args):
                r = self.piped(args, 'go on\npractice\nno\ny\nn\n')
                self.assertNotEqual(r.returncode, 0, r.stdout)
                self.assertTrue(args == [] or common.CHAT_SAYS in r.stdout + r.stderr, r.stdout + r.stderr)
                self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_typed_question_asked_through_real_input_on_a_pipe_is_refused_before_it_is_answered(self):
        import io

        with mock.patch('sys.stdin', io.StringIO('practice\ny\n')), self.assertRaises(FactoryError) as e:
            wizard.run(
                self.root, ask=input, out=self.lines.append, answers=dict(FILE, project='existing'), file=True, env={}
            )
        self.assertIn(common.CHAT_SAYS, str(e.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_the_computer_check_stop_is_not_lifted_by_a_pipe(self):
        with mock.patch('chatstart.precheck.report', return_value=(['PROBLEM (git): git is missing'], 1)):
            with mock.patch.object(wizard, 'input', create=True), self.assertRaises(FactoryError) as e:
                wizard.run(
                    self.root,
                    ask=input,
                    out=self.lines.append,
                    answers=dict(FILE, project='existing'),
                    file=True,
                    env=None,
                )
        self.assertIn(common.CHAT_SAYS, str(e.exception))


class TheDeployNoIsRecordedAfterTheYes(Setup):
    def approvals(self):
        return self.root.parent / '.factory-records' / 'widgets' / 'approvals'

    def test_nothing_is_recorded_while_write_is_asked_nor_after_a_no(self):
        self.deploy_workflow()
        seen = []

        def says(prompt):
            if prompt.startswith('\nWrite'):
                seen.append(self.approvals().exists() and list(self.approvals().iterdir()))
                return 'n'
            return None

        with mock.patch('sfk.common.owner_asks'):
            self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', lambda: 'n')])
        self.assertFalse(self.approvals().exists() and list(self.approvals().iterdir()))
        self.assertIn('Nothing is recorded before that', self.said())
        self.assertIn('nothing written', self.said())

    def test_the_answer_is_recorded_after_the_yes_and_the_file_says_no(self):
        self.deploy_workflow()
        with mock.patch('sfk.common.owner_asks'):
            self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertTrue(list(self.approvals().iterdir()))
        self.assertEqual(self.written()['deploy_goes_live'], 'no')

    def test_a_failed_typing_after_the_yes_writes_not_sure_with_a_matching_stamp(self):
        self.deploy_workflow()
        with mock.patch('sfk.common.owner_asks', side_effect=FactoryError('type it yourself')):
            with self.assertRaises(FactoryError) as stop:  # kept as not sure: the unguarded second tool is a stop
                self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('No tool may run these jobs', str(stop.exception))
        self.assertIn('I keep your answer as "not sure"', self.said())
        self.assertFalse(
            (self.root / '.factory' / 'config.json').exists() and self.written()['deploy_goes_live'] == 'no'
        )

    def test_an_owner_who_types_no_at_the_terminal_on_the_answers_route_is_not_told_it_came_from_a_file(self):
        self.deploy_workflow()
        replies = iter(['no', 'n'])  # deploy, write (a new folder has the practice default)
        said = []

        def ask(prompt):
            said.append(prompt)
            return next(replies) if prompt.startswith(('When a change', '\nWrite')) else ''

        with mock.patch('sfk.common.owner_asks'), self.assertRaises(FactoryError) as stop:
            wizard.run(
                self.root, ask=ask, out=self.lines.append, answers=dict(FILE, project='existing'), file=True, env={}
            )  # a file cannot say that nothing reaches a cloud: the unguarded second tool is a stop, said before Write
        self.assertIn('No tool may run these jobs', str(stop.exception))
        self.assertNotIn('not from a file', self.said())
        self.assertIn('Nothing is recorded before that', self.said())

    def test_the_same_with_one_family_allowed_runs_to_its_end_and_records_nothing_before_the_write(self):
        self.deploy_workflow()
        replies = {'Allow one model family': 'y', 'When a change': 'no', '\nWrite': 'n'}  # typed: one family, no, no
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next((v for k, v in replies.items() if prompt.startswith(k)), '')

        with mock.patch('sfk.common.owner_asks'):
            code = wizard.run(
                self.root,
                ask=ask,
                out=self.lines.append,
                answers=dict(FILE, project='existing', reviewer_model='claude'),
                file=True,
                env={},
            )
        self.assertNotEqual(code, 0)  # the owner said no to writing: it ran to that question, and wrote nothing
        self.assertTrue([q for q in asked if q.startswith('\nWrite')], asked)
        self.assertNotIn('not from a file', self.said())
        self.assertIn('Nothing is recorded before that', self.said())
        self.assertFalse(self.approvals().exists() and list(self.approvals().iterdir()))


class Hooks(Setup):
    def test_a_name_is_quoted_and_a_name_with_a_control_character_is_not_offered(self):
        found = ['.git/hooks/commit-msg; echo X', '.git/hooks/a\nb', '.git/hooks/ok']
        self.assertEqual(githooks.commands(found), ["sh '.git/hooks/commit-msg; echo X'", 'sh .git/hooks/ok'])
        said = '\n'.join(githooks.lines(found))
        self.assertIn('a\\nb', said)
        self.assertIn('not offered as a check', said)

    def test_a_hooks_path_set_in_an_included_file_is_noticed(self):
        home = Path(tempfile.mkdtemp())
        (home / 'more.conf').write_text('[core]\n\thooksPath = /elsewhere\n')
        (home / '.gitconfig').write_text('[include]\n\tpath = more.conf\n')
        with mock.patch.dict(os.environ, {'HOME': str(home), 'XDG_CONFIG_HOME': str(home)}):
            self.assertIn(githooks.OUTSIDE, githooks.lines([], self.root))

    def test_a_hooks_folder_named_outside_the_project_is_said(self):
        conf = Path(tempfile.mkdtemp()) / 'gitconfig'
        conf.write_text('[core]\n\thooksPath = /elsewhere\n')
        with mock.patch.dict(os.environ, {'HOME': str(conf.parent), 'XDG_CONFIG_HOME': str(conf.parent)}):
            conf.rename(conf.parent / '.gitconfig')
            self.assertIn(githooks.OUTSIDE, githooks.lines([], self.root))
        with mock.patch.dict(os.environ, {'HOME': tempfile.mkdtemp()}):
            self.assertNotIn(githooks.OUTSIDE, githooks.lines([], self.root))


class TheTable(unittest.TestCase):
    def text(self, cfg):
        return '\n'.join(account.lines(cfg, {}))

    def test_the_default_settings_say_not_set_for_a_token_with_no_name_and_include_the_second_reviewer(self):
        import copy

        cfg = copy.deepcopy(CFG)
        self.assertIn('no variable is set for it', self.text(cfg))
        self.assertIn('info    reviewer2 | ', self.text(cfg))

    def test_accounts_of_the_wrong_type_are_could_not_be_shown_not_a_crash(self):
        self.assertIn('could not be shown', self.text(dict(CFG, accounts=['a', 'b'])))
        for bad in (7, ['x'], {'k': 1}):
            accounts = dict(CFG['accounts'], reviewer=bad)
            self.assertIn('could not be shown', self.text(dict(CFG, accounts=accounts)), bad)

    def test_one_login_in_two_roles_is_said_with_the_roles_and_the_reason(self):
        one = dict(CFG, accounts=dict(CFG['accounts'], reviewer='acme-b'))
        said = self.text(one)
        self.assertIn('builder, reviewer (acme-b)', said)
        self.assertIn('the settings will be refused', said)
        pooled = dict(CFG, accounts=dict(CFG['accounts'], reviewer='acme-m'), accounts_pool='two')
        self.assertNotIn('by your choice of two accounts', self.text(one))  # the builder never shares
        self.assertIn('by your choice of two accounts', self.text(pooled))
        self.assertIn('the settings will be refused', self.text(dict(one, accounts_pool='two')))
        self.assertNotIn('One login holds', self.text(CFG))

    def test_your_own_login_landing_the_work_is_said_true_for_the_mode(self):
        own = dict(CFG, accounts=dict(CFG['accounts'], merger='acme-owner', runner='acme-owner'))
        practice = self.text(dict(own, mode='practice'))
        self.assertIn('merger, runner (acme-owner)', practice)
        self.assertIn('practice mode accepts that, real work refuses it', practice)
        self.assertNotIn(
            'the settings will be refused', practice
        )  # practice accepts it: the table does not say it won't
        real = self.text(dict(own, mode='real'))
        self.assertIn('the settings will be refused', real)
        self.assertNotIn('practice mode accepts that', real)

    def test_a_sign_in_file_value_that_is_not_a_name_or_an_address_is_not_printed(self):
        from sfk import adapters

        tool = adapters.ClaudeCode
        for bad in ('has some spaces in it', 'x' * 120, 'ghp_' + 'a1' * 20, 'a@b@c', 'ab12' * 12, 'q+w/e=' * 3):
            folder = Path(tempfile.mkdtemp())
            (folder / '.credentials.json').write_text(json.dumps({'email': bad}))
            self.assertEqual(account.shown(tool, str(folder)), account.NOT_SHOWN, bad)
        (folder / '.credentials.json').write_text(json.dumps({'email': 'a-name-of-an-account'}))
        self.assertEqual(account.shown(tool, str(folder)), 'a-name-of-an-account')


class TheTableIsConfirmedAndTheCostSaidFirst(Setup):
    def test_the_table_is_confirmed_only_in_the_owners_typed_words_a_file_may_only_say_no(self):
        with self.assertRaises(FactoryError) as e:
            wizard.run(
                self.root,
                out=self.lines.append,
                answers=dict(FILE, project='existing', accounts_ok='y'),
                file=True,
                env={},
            )
        self.assertIn('"accounts_ok" must be typed by you', str(e.exception))
        with self.assertRaises(FactoryError) as e:
            wizard.run(
                self.root,
                ask=lambda p: 'no' if 'When a change' in p else '',
                out=self.lines.append,
                answers=dict(FILE, project='existing', accounts_ok='n'),
                file=True,
                env={},
            )
        self.assertIn(account.STOP, str(e.exception))
        self.assertFalse((self.root / '.factory').exists())

    def test_a_no_to_the_table_stops_set_up_with_what_to_change_and_writes_nothing(self):
        with self.assertRaises(FactoryError) as e:
            self.by_hand([('Is this table right', 'n'), ('Write it', 'y')])
        self.assertIn(account.STOP, str(e.exception))
        self.assertFalse((self.root / '.factory').exists())

    def test_the_cost_is_said_before_the_first_question_known_or_not(self):
        heard = []

        def ask(prompt):
            heard.append((prompt[:20], len(self.lines)))
            return 'acme/widgets' if prompt.startswith('GitHub repository') else ''

        with self.assertRaises(FactoryError):
            wizard.run(self.root, ask=ask, out=self.lines.append, env={})
        self.assertIn('not known yet', '\n'.join(self.lines[: heard[0][1]]))  # no test command is known here
        self.setUp()
        (self.root / 'package.json').write_text('{"scripts": {"test": "jest"}}\n')
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'a test command', cwd=self.root)
        heard.clear()
        with self.assertRaises(FactoryError):
            wizard.run(self.root, ask=ask, out=self.lines.append, env={})
        first = '\n'.join(self.lines[: heard[0][1]])
        self.assertIn('set-up runs your tests up to %d times' % older.RUNS, first)


if __name__ == '__main__':
    unittest.main()
