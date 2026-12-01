"""On the owner's own computer an agent still cannot land or approve.
Each attack is driven through the real entry (set-up, an agent run, `doctor`) and stays as a test; the other attacks
of the wave are in test_attacks.py."""

import copy
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_owner_messages import Doctor, assert_plain, problems
from test_wizard import NINE, NineQuestions

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import CFG
from sfk import agents, approvals, mergejob

AGENT = str(Path(__file__).resolve().parent / 'scripted_agent.py')


class SetUpNeverLeavesAPersonMerging(unittest.TestCase):
    setUp, run_, written = NineQuestions.setUp, NineQuestions.run_, NineQuestions.written

    def test_set_up_on_this_computer_writes_the_merge_job_and_the_owners_records(self):
        self.run_(dict(NINE, checks_on='computer', project='new'))
        cfg = self.written()
        self.assertEqual((cfg['merge_mode'], cfg['approval_source']), ('job', 'records'))
        self.assertEqual(cfg['accounts']['merger'], 'acme-lander')
        self.assertEqual(mergejob.protection(dict(CFG, **cfg))['restrictions']['users'], ['acme-lander'])

    def test_an_owners_github_review_does_not_count_after_set_up_on_this_computer(self):
        self.run_(dict(NINE, checks_on='computer', project='new'))
        self.assertNotEqual(approvals.source(self.written()), 'review')

    def test_a_second_set_up_cannot_put_the_old_mode_back(self):
        self.run_(dict(NINE, checks_on='computer', project='new'))
        self.run_(dict(NINE, checks_on='computer', project='new', attempts='5'))
        self.assertEqual(self.written()['merge_mode'], 'job')


class AgentHome(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(__import__('tempfile').mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, str(self.tmp), True)
        self.owner = self.tmp / 'owner-home'
        (self.owner / '.config' / 'gh').mkdir(parents=True)
        (self.owner / '.config' / 'gh' / 'hosts.yml').write_text('github.com:\n  oauth_token: owner-secret\n')
        (self.owner / '.git-credentials').write_text('https://owner:owner-secret' + chr(64) + 'github.com\n')
        (self.owner / '.netrc').write_text('machine github.com password owner-secret\n')
        (self.owner / '.claude').mkdir()
        (self.owner / '.claude' / 'login.json').write_text('{"model": "sign-in"}')
        self.cfg = json.loads(json.dumps(CFG))
        self.cfg['models']['secondary'] = {
            'family': 'scripted',
            'runtime': 'command',
            'command': [sys.executable, AGENT, '--prompt-file', '{prompt_file}'],
            'prompt': 'file',
        }

    def run_agent(self, cfg=None, role='builder'):
        work = self.tmp / 'work'
        work.mkdir(exist_ok=True)
        env = {'HOME': str(self.owner), 'FACTORY_BUILDER_TOKEN': 'b', 'FACTORY_REVIEWER_TOKEN': 'r'}
        env.update({'GH_CONFIG_DIR': str(self.owner / '.config' / 'gh')})
        with mock.patch.dict(os.environ, env):
            ok, _ = agents.launch(cfg or self.cfg, role, 'env %s\nexit 0' % (work / 'env.json'), work, work / 'logs')
        self.assertTrue(ok)
        return json.loads((work / 'env.json').read_text())

    def test_an_agent_run_has_a_home_of_its_own_with_no_github_sign_in_in_it(self):
        env = self.run_agent()
        home = Path(env['HOME'])
        self.assertNotEqual(home, self.owner)
        self.assertNotIn(str(self.owner), env['HOME'])
        found = [p.name for p in home.rglob('*') if p.name in ('hosts.yml', '.git-credentials', '.netrc')]
        self.assertEqual(found, [])
        self.assertEqual(Path(env['GH_CONFIG_DIR']).parent.parent, home)  # not the owner's, whatever the process had
        self.assertEqual(env['GH_TOKEN'], 'b')  # its own role's token and no other

    def test_the_model_tools_own_sign_in_still_reaches_the_agent(self):
        (self.owner / '.claude' / '.credentials.json').write_text('{"accessToken": "model"}')
        cfg = json.loads(json.dumps(self.cfg))
        cfg['models']['secondary']['runtime'] = 'claude-code'
        with mock.patch.dict(os.environ, {'CLAUDE_CONFIG_DIR': str(self.owner / '.claude')}):
            env = self.run_agent(cfg)
        folder = Path(env['CLAUDE_CONFIG_DIR'])  # a folder of the run's own: the sign-in file, and nothing else
        self.assertEqual(json.loads((folder / '.credentials.json').read_text()), {'accessToken': 'model'})
        self.assertFalse((folder / 'login.json').exists())
        self.assertFalse((Path(env['HOME']) / '.claude').exists())

    def test_listing_the_variable_in_agent_env_does_not_bring_the_owners_folder_back(self):
        cfg = dict(self.cfg, agent_env=['GH_CONFIG_DIR', 'XDG_CONFIG_HOME', 'HOME'])
        env = self.run_agent(cfg)
        self.assertNotEqual(env['HOME'], str(self.owner))
        self.assertNotEqual(env['GH_CONFIG_DIR'], str(self.owner / '.config' / 'gh'))


class DoctorRefusesASignInAnAgentCanRead(unittest.TestCase):
    setUp = Doctor.setUp

    def home(self):
        h = Path(__import__('tempfile').mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, str(h), True)
        (h / '.claude').mkdir()
        mock.patch.dict(os.environ, {'HOME': str(h)}).start()
        self.addCleanup(mock.patch.stopall)
        return h

    def test_a_github_sign_in_inside_the_owners_tool_folder_is_not_given_to_the_agent(self):
        h = self.home()
        (h / '.claude' / 'hosts.yml').write_text('github.com:\n  oauth_token: owner-secret\n')
        lines = []
        setup.doctor(copy.deepcopy(CFG), out=lines.append)
        found = [m for m in problems(lines) if 'sign-in' in m and 'agent' in m]
        self.assertEqual(found, [], lines)  # the run's tool folder holds its tool's sign-in file and nothing else

    def test_another_roles_token_in_an_agents_environment_is_a_problem(self):
        self.home()
        cfg = dict(copy.deepcopy(CFG), agent_env=['SNEAKY'])
        with mock.patch.dict(os.environ, {'SNEAKY': 'r1'}):  # the reviewer's token, under a name the filter misses
            lines = []
            setup.doctor(cfg, out=lines.append)
        self.assertTrue([m for m in problems(lines) if 'another' in m and 'sign-in' in m], lines)

    def test_a_clean_setup_has_no_such_problem(self):
        self.home()
        lines = []
        setup.doctor(copy.deepcopy(CFG), out=lines.append)
        self.assertEqual([m for m in problems(lines) if 'sign-in' in m and 'agent' in m], [])

    def test_the_old_mode_set_by_hand_is_said_in_words_with_what_it_gives_up(self):
        self.home()
        lines = []
        setup.doctor(dict(copy.deepcopy(CFG), merge_mode='person'), out=lines.append)
        said = [x for x in lines if x.startswith('NOTE') and 'a person merges' in x]
        self.assertEqual(len(said), 1, lines)
        self.assertIn('not stopped', said[0])  # what it gives up: nothing stops an agent's account merging


class AToolWithNoHookReadsTheOwnersFolderByItsPath(unittest.TestCase):
    """The new home is an environment variable: the agent still runs as the owner's user. A tool with no pre-tool hook
    (Codex, or a plain command) reads the owner's sign-in by its absolute path. Only a sandbox keeps it away, so
    `doctor` says so unless the project is practice."""

    setUp = DoctorRefusesASignInAnAgentCanRead.setUp

    def owner_home(self, signed_in=True):
        h = Path(__import__('tempfile').mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, str(h), True)
        if signed_in:
            (h / '.config' / 'gh').mkdir(parents=True)
            (h / '.config' / 'gh' / 'hosts.yml').write_text('github.com:\n  oauth_token: owner-secret\n')
        mock.patch.dict(os.environ, {'HOME': str(h)}).start()
        self.addCleanup(mock.patch.stopall)
        return h

    def lines(self, **cfg):
        out = []
        setup.hookless_sign_in_lines(dict(copy.deepcopy(CFG), **dict({'mode': 'practice'}, **cfg)), out.append)
        return out

    def test_a_command_agent_reads_the_owners_sign_in_by_its_absolute_path(self):
        h = self.owner_home()
        work = h / 'work'
        work.mkdir()
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary'] = {
            'family': 'scripted',
            'runtime': 'command',
            'command': ['sh', '-c', 'cat %s/.config/gh/hosts.yml' % h],
            'prompt': 'stdin',
        }
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            ok, log = agents.launch(cfg, 'builder', 'x', work, work / 'logs')
        self.assertIn('owner-secret', log.read_text())  # a known limit: the box is what keeps it away

    def notes(self, **cfg):
        return [x for x in self.lines(**cfg) if x.startswith('NOTE')]

    def test_doctor_says_in_words_which_side_has_no_hook_and_which_sign_in_when_there_is_no_sandbox(self):
        self.owner_home()
        found = self.notes()
        self.assertEqual(len(found), 1, found)
        self.assertIn('hosts.yml', found[0])
        self.assertIn('primary model tool', found[0])  # the side whose tool has no pre-tool guard
        assert_plain(self, [found[0][len('NOTE    ') :]])

    def test_it_is_never_a_problem_a_sandbox_real_mode_or_a_home_with_no_sign_in_says_nothing(self):
        self.owner_home()
        self.assertEqual(problems(self.lines()), [])
        self.assertEqual(self.notes(sandbox={'runtime': 'docker', 'image': 'i'}), [])
        self.assertEqual(self.notes(mode='real'), [])  # real work with no sandbox is one problem, said by doctor
        self.owner_home(signed_in=False)
        self.assertEqual(self.notes(), [])

    def test_an_ssh_key_in_the_home_is_a_sign_in_too_and_the_text_says_a_keyring_cannot_be_seen(self):
        h = self.owner_home(signed_in=False)
        (h / '.ssh').mkdir()
        (h / '.ssh' / 'id_ed25519').write_text('key\n')
        found = self.notes()
        self.assertEqual(len(found), 1, found)
        self.assertIn('keyring', found[0])

    def test_two_sides_with_the_hook_are_not_reported(self):
        self.owner_home()
        cfg = copy.deepcopy(CFG)
        for side in cfg['models'].values():
            side['command'] = ['claude', '-p']
        self.assertEqual(self.notes(models=cfg['models']), [])


if __name__ == '__main__':
    unittest.main()
