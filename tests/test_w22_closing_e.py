"""A machine with less free disk than one agent's budget starts no agent: the card waits, and the reason holds the
figures (the free disk and each agent's share), through the runner's own tick."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_budget import CARD, GB, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, budget, runner


class WhenTheDiskIsTooSmallForOneAgent(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['parallel'] = 3
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)

    def tick(self, disk_mb):
        host = {'memory_mb': 64 * GB, 'cpus': 16, 'disk_mb': disk_mb}
        started = []
        out = runner.tick(
            self.gh,
            self.cfg,
            self.root,
            launch=lambda *a: started.append(1) or (True, None),
            gate=no_gate,
            budget=budget.Budget(self.cfg, self.root, host),
        )
        return started, out

    def test_no_agent_starts_and_the_card_waits_with_the_figures(self):
        started, out = self.tick(1000)  # an agent's share of disk is 4096 MB
        self.assertEqual(started, [])
        waits = [x for x in out if 'no free agent slot' in x]
        self.assertEqual(len(waits), 1, out)
        self.assertIn('disk for 0 (1000 MB free, 4096 MB each)', waits[0])

    def test_with_room_for_one_the_same_card_starts(self):
        started, _ = self.tick(5000)
        self.assertEqual(started, [1])


if __name__ == '__main__':
    unittest.main()
