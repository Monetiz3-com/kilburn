"""The model probe after review: nothing of the owner's environment reaches a tool in either branch, the tool runs in
an empty folder and not in the project, an old answer is read as not asked yet, and a tool that is not there stops a
tier at its first request."""

import copy
import os
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from modelchoice import probe

from fake import CFG

TOKENS = {
    var: 'tok-' + var for var in CFG['tokens'].values() if var
}  # the roles' own GitHub keys, set as in the runner
OWNER = {
    'GH_TOKEN': 'g1',
    'GITHUB_TOKEN': 'g2',
    'GH_ENTERPRISE_TOKEN': 'g3',
    'MY_SERVICE_SECRET': 's1',
    'CLAUDE_CONFIG_DIR': '/owner/claude',
    'CODEX_HOME': '/owner/codex',
    'AWS_SECRET_ACCESS_KEY': 'a1',
    'ANTHROPIC_API_KEY': 'k1',
    'OPENAI_API_KEY': 'k2',
    'GOOGLE_APPLICATION_CREDENTIALS': '/owner/g.json',
}
SPEC = {'command': ['claude'], 'model_flag': ['--model', '{model}'], 'tiers': {'quick': [{'name': 'a'}, {'name': 'b'}]}}


class Seen:
    """A runtime stand-in: keeps what each request was given and answers with `code`."""

    def __init__(self, code=0, out='ok'):
        self.calls, self.code, self.out = [], code, out

    def run(self, prompt, cwd, env, cfg, timeout=None):
        self.calls.append({'cwd': cwd, 'env': dict(env), 'empty': not os.listdir(cwd)})
        return subprocess.CompletedProcess([], self.code, self.out, '')


class TheProbe(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        Path(self.root, 'CLAUDE.md').write_text('the project instructions\n')
        self.addCleanup(__import__('shutil').rmtree, self.root, True)

    def run_probe(self, cfg, seen, spec=SPEC, tool='claude'):
        real = probe.adapters.for_model

        def for_model(model):  # the real runtime, with only its request replaced: the environment is made as ever
            rt = real(model)
            rt.run = seen.run
            return rt

        patch = mock.patch.object(probe.adapters, 'for_model', for_model)
        with patch, mock.patch.dict(os.environ, dict(OWNER, **TOKENS)):
            return probe.probe(cfg, self.root, tool, spec=spec)

    def test_none_of_the_owners_variables_reaches_the_tool_in_either_branch(self):
        with_side = copy.deepcopy(CFG)  # its primary side runs claude
        for name, cfg in (('a side runs that tool', with_side), ('no side does', {'models': {}})):
            with self.subTest(name):
                seen = Seen()
                real = probe.adapters.for_model
                with mock.patch.dict(os.environ, dict(OWNER, **TOKENS)):
                    # the branch is chosen by the kinds of the adapters: the side's own, and the tool named
                    got = probe._env(cfg, 'claude', tempfile.mkdtemp())
                    self.assertEqual(sorted(k for k, v in dict(OWNER, **TOKENS).items() if v in got.values()), [], name)
                    self.assertNotIn('GH_TOKEN', got)
                self.assertIs(real, probe.adapters.for_model)
                self.run_probe(cfg, seen)
                for call in seen.calls:
                    self.assertEqual(
                        [k for k, v in OWNER.items() if v in call['env'].values()], [], name
                    )  # an own folder is set
                    self.assertFalse({'GH_TOKEN', 'GITHUB_TOKEN', 'MY_SERVICE_SECRET'} & set(call['env']), name)

    def test_the_tool_runs_in_an_empty_folder_and_not_in_the_project(self):
        seen = Seen()
        self.run_probe({'models': {}}, seen)
        for call in seen.calls:
            self.assertNotEqual(os.path.realpath(call['cwd']), os.path.realpath(self.root))
            self.assertTrue(call['empty'])  # it reads no instruction file of the project

    def test_an_answer_older_than_the_stated_days_is_not_asked_yet(self):
        seen = Seen()
        self.run_probe({'models': {}}, seen)
        today = date.today()
        self.assertEqual(probe.working(self.root, 'claude', today), {'quick': 'a'})
        later = date.fromordinal(today.toordinal() + probe.STALE_DAYS + 1)
        self.assertEqual(probe.working(self.root, 'claude', later), {})
        self.assertEqual(probe.levels_of(self.root, {'models': {'p': {'command': ['claude']}}}) != {}, True)

    def test_a_tool_that_is_not_there_is_asked_once_and_not_again_for_the_other_levels(self):
        spec = dict(SPEC, tiers={t: [{'name': 'a'}, {'name': 'b'}] for t in ('quick', 'standard', 'strongest')})
        seen = Seen(code=127, out='')
        got = self.run_probe({'models': {}}, seen, spec=spec)
        self.assertEqual(len(seen.calls), 1)  # one request in all, not one for each level
        self.assertEqual({v['answer'] for v in got.values()}, {probe.NO_TOOL})
        self.assertEqual(set(got), {'quick', 'standard', 'strongest'})

    def test_with_no_role_token_the_owners_variables_still_do_not_reach_the_tool(self):
        from freshstart import account

        owner = dict(
            OWNER, SSH_AUTH_SOCK='/owner/agent.sock', FACTORY_RECORDS_KEY='records-key', AWS_ACCESS_KEY_ID='x1'
        )
        cfg = copy.deepcopy(CFG)
        gone = {v: None for v in CFG['tokens'].values() if v}  # the owner's own terminal sets no role's token variable
        for side in ('primary', 'secondary'):
            with self.subTest(side), mock.patch.dict(os.environ, owner):
                for var in gone:
                    os.environ.pop(var, None)
                env = account.agent_env(cfg, side, tempfile.mkdtemp())
                self.assertEqual([k for k, v in owner.items() if v in env.values()], [], side)
                self.assertFalse({'GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'FACTORY_RECORDS_KEY'} & set(env), side)
                self.assertTrue(env.get('HOME'))  # the agent's own home, not the owner's

    def test_a_tool_that_is_not_there_stops_the_tier_at_its_first_request(self):
        seen = Seen(code=127, out='')
        got = self.run_probe({'models': {}}, seen)
        self.assertEqual(len(seen.calls), 1)  # the second name is not asked
        self.assertEqual(got['quick']['answer'], probe.NO_TOOL)


if __name__ == '__main__':
    unittest.main()
