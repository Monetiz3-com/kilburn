"""The attack that got through, driven through the real entry."""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk import machine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))  # the approval function's own folder


class H1MachineIdle(unittest.TestCase):
    """H1: with one change waiting for the owner and nothing else to do, the loop exits idle."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.p = Project(
            {'owner_approval': 'every', 'owners': ['the-owner'], 'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.clock = [0.0]
        self.passes = 0

    def sleep(self, seconds):
        if self.clock[0] > 200 * 60:  # more than 200 passes of a minute: fail with a message, never hang
            raise AssertionError('the machine loop: more than 200 passes and it has not stopped')
        self.clock[0] += seconds

    def test_a_change_waiting_for_the_owner_is_not_activity_and_the_loop_exits_idle(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        for ctx in ('factory/scan', 'factory/test'):
            self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        cfg = dict(self.p.cfg(), machine_interval_seconds=60, machine_idle_minutes=15)
        real = machine.mergejob.machine_once

        def once(*a, **k):
            self.passes += 1
            self.assertLess(self.passes, 100, 'the loop never went idle')  # a regression fails instead of hanging
            return real(*a, **k)

        with mock.patch.object(machine.mergejob, 'machine_once', once):
            got = machine.loop(
                self.p.gh, cfg, self.p.root, sleep=self.sleep, clock=lambda: self.clock[0], out=lambda *_: None
            )
        self.assertEqual(got, 'idle')
        self.assertLess(self.passes, 40)  # 15 idle minutes at one pass a minute, and not two hundred
        self.assertEqual(self.p.gh.merges, [])  # it really was waiting for the owner


if __name__ == '__main__':
    unittest.main()
