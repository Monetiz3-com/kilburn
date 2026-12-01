"""A Mac keeps Claude Code's sign-in in the Keychain: signed in for the owner, and no file or token for an agent's own
folder. Pre-check, doctor's probe and the page say so in one set of words, with a stand-in for the Keychain (a home
folder that holds no sign-in file), and an agent is given the token when there is one."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck
from freshstart import account
from reporting import pagenotes
from unfit import unfit

import fake
from sfk import adapters, runner, sandbox

CLAUDE, CODEX = adapters.RUNTIMES['claude-code'], adapters.RUNTIMES['codex']


class OnAMac(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())  # the Keychain stand-in: a home folder with no sign-in file in it
        patch = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)
        for k in ('CLAUDE_CODE_OAUTH_TOKEN', 'CLAUDE_CONFIG_DIR', 'CODEX_HOME'):
            os.environ.pop(k, None)

    def rows(self, platform='darwin', env=None):
        signed_in = (0, 'Logged in', ['Logged in'], '')
        with mock.patch.object(
            precheck, 'ask', lambda argv, e: signed_in if argv[0] in ('claude', 'codex') else (0, 'ok', ['ok'], '')
        ):
            return {r[0]: r for r in precheck.computer(self.home, env or {}, platform=platform, online=True)}

    def test_the_pre_check_says_it_before_set_up_in_plain_words_and_never_asks_for_the_token_in_a_chat(self):
        said = self.rows()['claude']
        self.assertEqual(said[1], 'other')
        for part in (
            'keeps its sign-in in the Keychain',
            '(claude setup-token)',
            '(export CLAUDE_CODE_OAUTH_TOKEN=<the token>)',
            'Never paste the token into a chat',
        ):
            self.assertIn(part, said[2])

    def test_a_token_a_sign_in_file_or_another_computer_is_signed_in_as_before(self):
        self.assertEqual(self.rows(env={'CLAUDE_CODE_OAUTH_TOKEN': 'x'})['claude'][1], 'ok')
        self.assertEqual(self.rows(platform='linux')['claude'][1], 'ok')
        (self.home / '.claude').mkdir()
        (self.home / '.claude' / '.credentials.json').write_text('{}')
        self.assertEqual(self.rows()['claude'][1], 'ok')

    def test_codex_is_told_where_its_sign_in_is_kept_unless_the_file_is_there(self):
        said = self.rows()['codex']
        self.assertEqual(said[1], 'other')
        self.assertIn('cli_auth_credentials_store', said[2])
        (self.home / '.codex').mkdir()
        (self.home / '.codex' / 'auth.json').write_text('{}')
        self.assertEqual(self.rows()['codex'][1], 'ok')

    def test_doctors_probe_says_the_same_words_and_not_to_sign_in_again(self):
        cfg = dict(fake.CFG, mode='practice')
        out = []
        gone = mock.Mock(returncode=1, stdout='', stderr='Not logged in. Please sign in')
        with (
            mock.patch.object(adapters.ClaudeCode, 'run', return_value=gone),
            mock.patch.object(precheck.sys, 'platform', 'darwin'),
            mock.patch.object(precheck, 'ask', return_value=(None, '', [], '')),  # the tool did not answer
        ):
            self.assertFalse(account.signed_in(cfg, 'secondary', cfg['models']['secondary'], out.append))
        said = ' '.join(out)
        self.assertIn('maybe signed in for you, and not for an agent', said)  # the tool was not asked: not claimed
        self.assertIn('claude setup-token', said)
        self.assertNotIn('Sign in to it on this computer', said)

    def test_when_the_tool_says_the_owner_is_signed_in_the_probe_says_so_flatly(self):
        cfg = dict(fake.CFG, mode='practice')
        out = []
        gone = mock.Mock(returncode=1, stdout='', stderr='Not logged in. Please sign in')
        with (
            mock.patch.object(adapters.ClaudeCode, 'run', return_value=gone),
            mock.patch.object(precheck.sys, 'platform', 'darwin'),
            mock.patch.object(precheck, 'ask', return_value=(0, 'Logged in', ['Logged in'], '')),
        ):
            account.signed_in(cfg, 'secondary', cfg['models']['secondary'], out.append)
        self.assertIn('is signed in for you, and not for an agent', ' '.join(out))

    def test_doctors_access_line_says_the_keychain_words_where_it_said_the_sign_ins_were_fine(self):
        from reporting import accessline

        cfg = dict(fake.CFG, mode='practice')
        with mock.patch.object(precheck.sys, 'platform', 'linux'):
            problem, line = accessline.access_line(cfg, {})
        self.assertFalse(problem)  # off a Mac: as before
        with mock.patch.object(precheck.sys, 'platform', 'darwin'):
            problem, line = accessline.access_line(cfg, {})
            self.assertTrue(problem)
            self.assertIn('Keychain', line)
            self.assertNotIn('your own tool sign-ins on this computer', line)
            self.assertFalse(
                accessline.access_line(cfg, {'CLAUDE_CODE_OAUTH_TOKEN': 'x', 'CODEX_HOME': 'x'})[0] and False
            )

    def test_when_the_tool_says_the_owner_is_signed_out_the_probe_says_installed_but_not_signed_in(self):
        cfg = dict(fake.CFG, mode='practice')
        out = []
        gone = mock.Mock(returncode=1, stdout='', stderr='Not logged in. Please sign in')
        with (
            mock.patch.object(adapters.ClaudeCode, 'run', return_value=gone),
            mock.patch.object(precheck.sys, 'platform', 'darwin'),
            mock.patch.object(precheck, 'ask', return_value=(1, 'Not logged in', ['Not logged in'], '')),
        ):
            account.signed_in(cfg, 'secondary', cfg['models']['secondary'], out.append)
        said = ' '.join(out)
        self.assertIn('installed but not signed in', said)
        self.assertNotIn('for you', said)
        self.assertIn('Sign in to it on this computer', said)

    def test_the_effect_in_practice_mode_is_that_no_agent_can_sign_in_and_a_container_keeps_its_own_words(self):
        from reporting import accessline

        lines = []
        cfg = dict(fake.CFG, mode='practice')
        with mock.patch.object(precheck.sys, 'platform', 'darwin'):
            accessline.doctor_lines(cfg, lines.append)
            self.assertIn('No agent can sign in to its model tool', ' '.join(lines))
            self.assertNotIn('An agent in a container', ' '.join(lines))
            lines.clear()
            accessline.doctor_lines(dict(cfg, sandbox={'runtime': 'docker', 'image': 'x'}), lines.append)
        self.assertIn('An agent in a container gets no sign-in', ' '.join(lines))

    def test_off_a_mac_the_probe_keeps_its_own_advice(self):
        cfg = dict(fake.CFG, mode='practice')
        out = []
        gone = mock.Mock(returncode=1, stdout='', stderr='Not logged in. Please sign in')
        with (
            mock.patch.object(adapters.ClaudeCode, 'run', return_value=gone),
            mock.patch.object(precheck.sys, 'platform', 'linux'),
        ):
            account.signed_in(cfg, 'secondary', cfg['models']['secondary'], out.append)
        self.assertIn('Sign in to it on this computer', ' '.join(out))

    def test_a_card_waiting_for_the_sign_in_is_told_the_same_on_the_page(self):
        cfg = dict(fake.CFG, mode='practice')
        with (
            mock.patch.object(runner, 'all_holds', return_value={'secondary': {'why': 'not signed in'}}),
            mock.patch.object(precheck.sys, 'platform', 'darwin'),
        ):
            notes = pagenotes.side_wait_notes(mock.Mock(login=lambda: 'me', issues=lambda label: []), cfg)
        self.assertIn('claude setup-token', ' '.join(notes))

    def test_an_agent_is_given_the_token_when_there_is_one_and_nothing_else_of_the_owners(self):
        cfg = dict(fake.CFG, mode='practice')
        run_dir = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN': 'the-token'}):
            got = sandbox.own_signin(cfg, 'builder', run_dir)
        self.assertEqual(got, {'CLAUDE_CODE_OAUTH_TOKEN': 'the-token'})

    def test_every_keychain_text_an_owner_meets_keeps_the_kits_rule_for_owner_messages_and_still_says_what_to_do(self):
        rows = self.rows()
        texts = {'claude row': rows['claude'][2], 'codex row': rows['codex'][2], 'gh': precheck.SAY['gh keychain']}
        cfg = dict(fake.CFG, mode='practice')
        out = []
        gone = mock.Mock(returncode=1, stdout='', stderr='Not logged in. Please sign in')
        with (
            mock.patch.object(adapters.ClaudeCode, 'run', return_value=gone),
            mock.patch.object(precheck.sys, 'platform', 'darwin'),
            mock.patch.object(precheck, 'ask', return_value=(0, 'Logged in', ['Logged in'], '')),
        ):
            account.signed_in(cfg, 'secondary', cfg['models']['secondary'], out.append)
            from reporting import accessline

            accessline.doctor_lines(cfg, out.append)
            with mock.patch.object(runner, 'all_holds', return_value={'secondary': {'why': 'not signed in'}}):
                out += pagenotes.side_wait_notes(mock.Mock(login=lambda: 'me', issues=lambda label: []), cfg)
        texts.update({'doctor %d' % i: x for i, x in enumerate(out)})
        for name, text in texts.items():
            self.assertEqual(unfit(text), [], (name, text))
        said = ' '.join(texts.values())
        for must in (
            '(claude setup-token)',
            '(export CLAUDE_CODE_OAUTH_TOKEN=<the token>)',
            '(cli_auth_credentials_store = "file")',
            '(codex login)',
            '(gh auth status)',
        ):
            self.assertIn(must, said)


if __name__ == '__main__':
    unittest.main()
