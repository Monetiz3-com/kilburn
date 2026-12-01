"""Which account runs what: one table in doctor: each role's tool, its GitHub account, the account its tool is signed
in as (or that the tool does not show it) and where that sign-in is kept."""

import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import account
from onboarding import setup

from fake import CFG
from helpers import fake_bin
from sfk import agents


def folder(name, body):
    d = Path(tempfile.mkdtemp())
    (d / name).write_text(json.dumps(body))
    return str(d)


class TheTable(unittest.TestCase):
    def cfg(self, dirs=None):
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary'].update(family='claude', command=['claude', '-p'])
        cfg['models']['primary'].update(family='gpt', command=['codex', 'exec', '-'])
        cfg['signin_dirs'] = dirs or {}
        return cfg

    def doctor(self, cfg):
        lines = []
        setup.doctor(cfg, out=lines.append)
        return [x for x in lines if 'who runs what' in x or ' | ' in x]

    def test_doctor_prints_one_table_with_each_roles_tool_and_accounts(self):
        dirs = {
            'secondary': folder('.credentials.json', {'email': 'the-tools-account'}),
            'primary': folder('auth.json', {'tokens': {}}),
        }
        said = '\n'.join(self.doctor(self.cfg(dirs)))
        self.assertIn('who runs what: role | tool', said)
        for role in ('builder', 'reviewer', 'merger', 'runner'):
            self.assertIn('info    %s | ' % role, said)
        self.assertIn('the-tools-account', said)  # a tool that names its account

    def test_a_tool_whose_file_names_no_account_says_so_and_names_where_the_sign_in_is_kept(self):
        dirs = {'secondary': folder('.credentials.json', {'claudeAiOauth': {}}), 'primary': tempfile.mkdtemp()}
        said = '\n'.join(self.doctor(self.cfg(dirs)))
        self.assertIn(account.NOT_SHOWN, said)
        self.assertIn('the folder you named', said)
        self.assertIn('holds no sign-in file', said)  # the codex folder holds none

    def test_a_token_in_the_environment_is_the_route_and_its_value_is_never_shown(self):
        cfg = self.cfg()
        rows = account.rows(cfg, {'CLAUDE_CODE_OAUTH_TOKEN': 'secret-value'})
        text = repr(rows)
        self.assertIn('the variable CLAUDE_CODE_OAUTH_TOKEN', text)
        self.assertNotIn('secret-value', text)


class TheAgentsOwnFolder(unittest.TestCase):
    """Doctor runs each model tool in the folder an agent is given, so the account that answers is the account an agent
    would use: with a stand-in tool that reads the sign-in it is given and answers with the account it names."""

    TOOL = 'echo "$CLAUDE_CONFIG_DIR" >> LOG; cat "$CLAUDE_CONFIG_DIR/.credentials.json" >> LOG; echo ok'

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.log = self.tmp / 'log.txt'
        self.owner = self.tmp / 'owner-claude'  # the owner's own tool folder, named by the variable the tool reads
        self.owner.mkdir()
        (self.owner / '.credentials.json').write_text(json.dumps({'email': 'owners-own-account'}))
        self.named = folder('.credentials.json', {'email': 'the-agents-account'})
        bins = fake_bin(self.tmp, 'claude', self.TOOL.replace('LOG', str(self.log)))
        fake_bin(self.tmp, 'codex', 'echo ok')
        fake_bin(
            self.tmp, 'gh', 'echo \'{"login":"x"}\''
        )  # doctor goes on to the model tools only where gh is installed
        env = {
            'PATH': bins + ':/usr/bin:/bin',
            'HOME': str(self.tmp / 'home'),
            'CLAUDE_CONFIG_DIR': str(self.owner),
            'FACTORY_BUILDER_TOKEN': 'b1',
        }
        (self.tmp / 'home').mkdir()
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)
        self.cfg = copy.deepcopy(CFG)
        self.cfg['models']['secondary'].update(family='claude', command=['claude', '-p'])
        self.cfg['signin_dirs'] = {'secondary': self.named}

    def seen(self):
        return self.log.read_text() if self.log.exists() else ''

    def test_the_table_shows_the_account_an_agent_would_use_not_the_owners_own(self):
        said = '\n'.join(account.lines(self.cfg))
        self.assertIn('the-agents-account', said)
        self.assertNotIn('owners-own-account', said)

    def test_doctors_check_of_a_tool_and_an_agent_are_given_the_same_folder(self):
        lines = []
        setup.doctor(self.cfg, out=lines.append)
        self.assertTrue(any('secondary model is signed in and answered' in x for x in lines), lines)
        doctor_saw = self.seen()
        self.log.unlink()
        work = self.tmp / 'work'
        work.mkdir()
        ok, _ = agents.launch(self.cfg, 'builder', 'x', work, work / 'logs')
        agent_saw = self.seen()
        for saw in (doctor_saw, agent_saw):
            self.assertIn('the-agents-account', saw)  # the tool read the sign-in the settings name for the agent
            self.assertNotIn('owners-own-account', saw)
            self.assertNotIn(self.named + '\n', saw)  # a copy of it in the run's own folder, not the named folder
            self.assertNotIn(str(self.owner), saw)  # and not the owner's
            self.assertIn('signin', saw.splitlines()[0])  # the run's own tool folder (`.factory/signin/signin`)

    def test_the_probe_of_levels_runs_a_tool_in_the_same_folder(self):
        from modelchoice import probe

        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            env = probe._env(self.cfg, 'claude', one)
            same = account.agent_env(self.cfg, 'secondary', two)
        self.assertEqual(
            Path(env['CLAUDE_CONFIG_DIR']).relative_to(one), Path(same['CLAUDE_CONFIG_DIR']).relative_to(two)
        )
        self.assertNotEqual(env['CLAUDE_CONFIG_DIR'], str(self.owner))
        self.assertNotEqual(env['HOME'], os.environ['HOME'])

    def test_the_environment_an_agent_runs_its_tool_in_holds_no_github_key(self):
        with mock.patch.dict(os.environ, {'GH_TOKEN': 'x', 'GITHUB_TOKEN': 'y', 'FACTORY_BUILDER_TOKEN': 'b1'}):
            with tempfile.TemporaryDirectory() as tmp:
                env = account.agent_env(self.cfg, 'secondary', tmp)
        for name in ('GH_TOKEN', 'GITHUB_TOKEN', 'FACTORY_BUILDER_TOKEN', 'FACTORY_REVIEWER_TOKEN'):
            self.assertNotIn(name, env)
        self.assertEqual(env['HOME'].rsplit('/', 1)[-1], 'home')  # a home of the run's own, under the folder made

    def test_a_tool_that_shows_no_account_says_so_and_names_the_route_that_answered(self):
        self.cfg['signin_dirs'] = {'secondary': folder('.credentials.json', {'claudeAiOauth': {}})}
        said = '\n'.join(account.lines(self.cfg))
        self.assertIn(account.NOT_SHOWN, said)
        self.assertIn('the folder you named', said)

    def test_swapping_the_helper_for_the_real_home_shows_the_owners_own_account(self):
        real = lambda cfg, side, tmp: dict(os.environ)  # noqa: E731  (what the doctor did: the owner's variables)
        with mock.patch.object(account, 'agent_env', real):
            said = '\n'.join(account.lines(self.cfg))
        self.assertIn('owners-own-account', said)  # the proof that the test above would catch it


if __name__ == '__main__':
    unittest.main()
