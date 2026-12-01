"""Each agent run has a tool folder of its own, in every mode: the run's own folder holds the sign-in of the one tool
its role runs and nothing else of the owner's folders, through the real launch with a stand-in tool."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from modelchoice import probe

from fake import CFG
from sfk import agents, sandbox

DUMP = str(Path(__file__).with_name('probe_env_dump.py'))


class RunFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.home = self.tmp / 'owner'
        for tool, name, body in (
            ('.claude', '.credentials.json', {'accessToken': 'claude-secret'}),
            ('.codex', 'auth.json', {'tokens': {'access_token': 'codex-secret'}}),
        ):
            (self.home / tool).mkdir(parents=True)
            (self.home / tool / name).write_text(json.dumps(body))
            (self.home / tool / 'CLAUDE.md' if tool == '.claude' else self.home / tool / 'AGENTS.md').write_text(
                'owner rules'
            )
            (self.home / tool / 'settings.json').write_text('{"hooks": {"owner": "hook"}}')
        (self.home / '.claude.json').write_text('{"remembered": "owner"}')
        self.cfg = json.loads(json.dumps(CFG))
        for side, runtime in (('primary', 'claude-code'), ('secondary', 'codex')):
            self.cfg['models'][side] = {
                'family': runtime,
                'runtime': runtime,
                'command': [sys.executable, DUMP, '{prompt}'],
                'prompt': 'arg',
            }
        self.cfg['models']['secondary']['command'] = [sys.executable, DUMP, str(self.tmp / 'dump-codex.json')]
        self.cfg['models']['primary']['command'] = [sys.executable, DUMP, str(self.tmp / 'dump-claude.json')]
        for side in ('primary', 'secondary'):
            self.cfg['models'][side]['prompt'] = 'stdin'
        self.env = mock.patch.dict(
            os.environ,
            {
                'HOME': str(self.home),
                'FACTORY_BUILDER_TOKEN': 'b',
                'FACTORY_REVIEWER_TOKEN': 'r',
                'CODEX_HOME': str(self.home / '.codex'),
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop('CLAUDE_CONFIG_DIR', None)

    def run_role(self, role, cfg=None):
        work = self.tmp / ('work-' + role)
        work.mkdir()
        ok, _log = agents.launch(cfg or self.cfg, role, 'go', work, self.tmp / 'logs')
        self.assertTrue(ok)
        side = agents.ROLES[role][0]
        return json.loads((self.tmp / ('dump-%s.json' % ('claude' if side == 'primary' else 'codex'))).read_text())

    def test_a_claude_role_sees_one_sign_in_and_none_of_the_owners_folders(self):
        seen = self.run_role('sorter')
        self.assertNotEqual(seen['env']['CLAUDE_CONFIG_DIR'], str(self.home / '.claude'))
        self.assertIn('.credentials.json', seen['files']['CLAUDE_CONFIG_DIR'])
        self.assertNotIn('CODEX_HOME', seen['env'])  # not the owner's, and none of the other tool's
        every = ' '.join(seen['files']['CLAUDE_CONFIG_DIR'] + seen['files']['HOME'])
        for planted in ('CLAUDE.md', 'AGENTS.md', 'settings.json', '.codex'):
            self.assertNotIn(planted, every)  # the owner's rules file, hooks file and remembered state
        state = Path(seen['env']['CLAUDE_CONFIG_DIR']) / '.claude.json'
        self.assertNotIn('remembered', state.read_text())  # the stand-in state, not the owner's file

    def test_a_codex_role_sees_its_own_folder_and_not_the_owners(self):
        seen = self.run_role('builder')
        self.assertNotEqual(seen['env']['CODEX_HOME'], str(self.home / '.codex'))  # the owner's is not passed through
        self.assertEqual(seen['files']['CODEX_HOME'], ['auth.json', 'config.toml', 'hooks.json'])  # and the kit's hook
        self.assertNotIn('CLAUDE_CONFIG_DIR', seen['env'])
        self.assertFalse([f for f in seen['files']['HOME'] if '.claude' in f or '.codex' in f])

    def test_the_agent_and_the_probe_read_the_folder_the_owner_named_for_a_side(self):
        other = self.tmp / 'other-codex'
        other.mkdir()
        (other / 'auth.json').write_text(json.dumps({'tokens': {'access_token': 'second-account'}}))
        self.cfg['signin_dirs'] = {'secondary': str(other)}
        seen = self.run_role('builder')
        copy = (Path(seen['env']['CODEX_HOME']) / 'auth.json').read_text()
        self.assertIn('second-account', copy)
        self.assertNotIn('codex-secret', copy)
        with tempfile.TemporaryDirectory() as tmp:  # the probe asks the tool in the folder an agent is given
            env = probe._env(self.cfg, 'codex', tmp)
            self.assertIn('second-account', (Path(env['CODEX_HOME']) / 'auth.json').read_text())
            self.assertNotEqual(env['CODEX_HOME'], str(other))  # a copy of its own, not the owner's folder
        with tempfile.TemporaryDirectory() as tmp:
            env = probe._env(dict(self.cfg, signin_dirs={}), 'codex', tmp)
            self.assertNotEqual(env['CODEX_HOME'], str(self.home / '.codex'))
            self.assertNotEqual(env['HOME'], str(self.home))

    def test_another_tools_sign_in_in_the_tool_folder_is_named(self):
        def planted(cfg, role, run):
            d = Path(run) / 'x'
            d.mkdir()
            (d / '.credentials.json').write_text('{}')
            return {'CODEX_HOME': str(d)}

        with mock.patch.object(sandbox, 'own_signin', side_effect=planted):
            self.assertTrue([x for x in agents.sign_in_leaks(self.cfg, 'builder') if '.credentials.json' in x])
        self.assertEqual(agents.sign_in_leaks(self.cfg, 'builder'), [])


if __name__ == '__main__':
    unittest.main()
