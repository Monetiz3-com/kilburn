"""With several agents running, the cards' git steps take turns in the runner's one copy of the project: two of them at
once fail on git's own locks (`could not lock config file`, `bad object .../HEAD`) and a card loses its turn. The
agent's own long run, in its own working copy, stays in parallel (the runner's tick, a real project and origin, and
stand-in agents)."""

import copy
import threading
import time
import unittest
from unittest import mock

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import common, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class OneGitAtATime(unittest.TestCase):
    def setUp(self):
        _tmp, self.root = repo_with_origin()
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['parallel'] = 4
        for n in range(1, 5):
            self.gh.add_issue(n, CARD)
        self.inside, self.most, self.guard = 0, 0, threading.Lock()
        self.real_run = common.run

    def slow_git(self, cmd, *a, **k):
        """Every git command, held open a little so two that are allowed to overlap do overlap."""
        if cmd[:1] != ['git']:
            return self.real_run(cmd, *a, **k)
        with self.guard:
            self.inside += 1
            self.most = max(self.most, self.inside)
        time.sleep(0.02)
        try:
            return self.real_run(cmd, *a, **k)
        finally:
            with self.guard:
                self.inside -= 1

    def test_four_cards_with_four_agents_never_run_two_git_commands_in_the_shared_copy_at_once(self):
        ran, lock = [], threading.Lock()
        together = threading.Barrier(
            4, timeout=600
        )  # a bound for a hang only: a slow machine takes longer, never fails

        def launch(cfg, role, text, cwd, log_dir):
            with lock:
                ran.append(role)
            together.wait()  # all four agents are running at the same time, each in its own working copy
            return True, None

        with mock.patch.object(common, 'run', self.slow_git):
            out = runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)
        self.assertEqual(len(ran), 4, out)  # nobody lost a turn
        self.assertFalse([x for x in out if 'error' in x or 'could not' in x], out)
        self.assertEqual(self.most, 1)  # one git command at a time; the four agents' runs overlapped (the barrier)


if __name__ == '__main__':
    unittest.main()
