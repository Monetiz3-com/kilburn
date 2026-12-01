"""A7 (G5, audit): a usage-limit or sign-in wait never counts as an attempt, however many there are. (Only the fourth
network wait in a row counts: a lost connection is ambiguous. A usage limit and a missing sign-in are not.)"""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG, FakeGitHub
from sfk import agents, flow, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class AWaitThatIsNotTheTasksFault(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T00:00:00Z'}),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.cfg['wait_deadline_minutes'] = 10**6  # the deadline that parks a long wait is another rule
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.ran = 0
        self.hours = 0

    def failing(self, output):
        def launch(cfg, role, text, cwd, log_dir):
            self.ran += 1
            log = self.root / 'agent.log'
            log.write_text('$ x\nexit 1\n--- prompt\n%s\n--- stdout\n\n--- stderr\n%s\n' % (text, output))
            return False, log

        return launch

    def state(self):
        return flow.read_state(self.gh.comments(1), self.cfg['accounts']['runner'])[1]

    def waits(self, outputs):
        """One tick per output, each an hour after the last, so each wait has run out when the next tick comes."""
        for output in outputs:
            self.hours += 1
            day, hour = divmod(self.hours, 24)
            os.environ['FACTORY_NOW'] = '2026-11-%02dT%02d:00:00Z' % (22 + day, hour)
            runner.tick(self.gh, self.cfg, self.root, launch=self.failing(output), gate=no_gate)

    def test_twelve_usage_limits_and_twelve_sign_in_waits_never_count_and_never_park_the_card(self):
        self.waits(['Claude usage limit reached', 'Error: not signed in, please log in'] * 12)
        st = self.state()
        self.assertEqual(self.ran, 24)  # every one of them really ran, and every one was a wait
        self.assertEqual((st.get('spec_fails', 0), st.get('fails', 0), st.get('spec_rounds', 0)), (0, 0, 0), st)
        self.assertNotIn('parked', st)
        self.assertNotIn('net_waits', st)  # only a lost connection is counted toward an attempt
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/spec')

    def test_the_fourth_network_wait_in_a_row_counts_once_and_a_usage_limit_in_between_does_not_reset_or_add(self):
        self.waits(['connection lost'] * 3)
        self.assertEqual(self.state().get('spec_fails', 0), 0)
        self.waits(['connection lost'])
        self.assertEqual(self.state().get('spec_fails', 0), 1)  # the fourth: one attempt
        self.waits(['Claude usage limit reached'] * 5)
        self.assertEqual(self.state().get('spec_fails', 0), 1)  # the usage limits added nothing


if __name__ == '__main__':
    unittest.main()
