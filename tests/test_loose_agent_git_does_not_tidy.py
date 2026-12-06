"""An agent's own `git` gets the same "no background tidying" settings as the kit's own git (gc.auto=0 and
maintenance.auto=false), through GIT_CONFIG_* in the environment the agent is started with, in practice mode and in
real mode, and the settings that were already there (a credential helper, the hooks folder) are kept."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_adapters import CFG
from test_real_signin import cfg_real

from sfk import adapters, agents, relay


def seen(env, key, cwd):
    """What a `git` started with this environment reads for `key` (the adapter starts it, as for any process)."""
    r = adapters.run_tracked(['git', 'config', '--get', key], cwd, env, record=False)
    return r.stdout.strip()


class AnAgentsGitDoesNotTidy(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.repo, True)
        adapters.run_tracked(['git', 'init', '-q', self.repo], None, dict(os.environ), record=False)

    def test_in_practice_mode_the_agents_git_sees_both_settings_and_keeps_its_hooks_and_helper(self):
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            env = agents.role_env(CFG, 'builder')
        self.assertEqual(seen(env, 'gc.auto', self.repo), '0')
        self.assertEqual(seen(env, 'maintenance.auto', self.repo), 'false')
        self.assertEqual(seen(env, 'core.hooksPath', self.repo), str(agents.HOOKS))
        self.assertEqual(seen(env, 'credential.helper', self.repo), '!gh auth git-credential')

    def test_in_real_mode_the_agents_git_sees_both_settings_and_keeps_its_empty_helper(self):
        env = relay.agent_env(cfg_real(), '/s')
        self.assertEqual(seen(env, 'gc.auto', self.repo), '0')
        self.assertEqual(seen(env, 'maintenance.auto', self.repo), 'false')
        self.assertEqual(env['GIT_CONFIG_KEY_0'], 'credential.helper')

    def test_the_count_always_covers_every_numbered_pair(self):
        env = {'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'a.b', 'GIT_CONFIG_VALUE_0': 'x'}
        from sfk import common

        common.git_settings(env, *common.AGENT_GIT)
        self.assertEqual(env['GIT_CONFIG_COUNT'], '3')
        self.assertEqual([env['GIT_CONFIG_KEY_%d' % i] for i in range(3)], ['a.b', 'gc.auto', 'maintenance.auto'])
        self.assertTrue(Path(self.repo).is_dir())


if __name__ == '__main__':
    unittest.main()
