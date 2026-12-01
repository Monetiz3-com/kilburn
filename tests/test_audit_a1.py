"""A1 (T2, audit): the try the other model family gets once is given back when it ends in a wait. A usage limit during
that one run is not the try: the same try runs again after the wait, with the other family, and nothing is counted."""

import copy
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, flow, runner
from sfk.common import ROLES


class TheOtherFamilysTryAfterAWait(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T00:00:00Z'}),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)
        self.gh.land_spec(1)
        self.w = World(self.gh)

        def failing(text):  # a new failing head on every pass
            self.w._push(1, spec=False)
            self.gh.set_checks([p for p in self.gh.prs if p['state'] == 'open'][-1]['head']['sha'], 'failure')
            return True

        self.w.behave['builder'] = failing
        self.limit = False
        self.seen = []  # (role, model family)
        self.hours = 0

    def launch(self, cfg, role, text, cwd, log_dir):
        family = cfg['models'][ROLES[role][0]]['family']
        self.seen.append((role, family))
        if self.limit and role == 'builder' and family != 'claude':
            self.w.ran.append(role)
            log = self.root / 'agent.log'
            log.write_text('$ x\nexit 1\n--- prompt\n%s\n--- stdout\n\n--- stderr\nClaude usage limit reached\n' % text)
            return False, log
        return self.w.launch(cfg, role, text, cwd, log_dir)

    def tick(self):
        self.hours += 1
        os.environ['FACTORY_NOW'] = (
            datetime(2026, 11, 22, tzinfo=timezone.utc) + timedelta(hours=self.hours)
        ).strftime('%Y-%m-%dT%H:00:00Z')
        runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate)

    def state(self):
        return flow.read_state(self.gh.comments(1), self.cfg['accounts']['runner'])[1]

    def test_a_wait_in_the_other_familys_one_run_gives_the_try_back_and_counts_nothing(self):
        for _ in range(8):  # three attempts, the re-cut; then the other family is next
            self.tick()
            if self.w.ran == ['builder'] * 3 + ['recut']:
                break
        self.assertEqual(self.w.ran, ['builder'] * 3 + ['recut'])
        before = self.state()
        self.limit = True
        self.tick()  # the other family's one run ends in a usage limit
        self.assertEqual(self.seen[-1], ('builder', self.seen[-1][1]))
        self.assertNotEqual(self.seen[-1][1], 'claude')
        st = self.state()
        self.assertFalse(st.get('other_build'))  # the try is not spent
        for k in flow.COUNTERS:
            self.assertEqual(st.get(k, 0), before.get(k, 0), k)  # and nothing was counted for it
        self.limit = False
        self.hours += 24
        self.tick()
        self.assertEqual(self.seen[-1], ('builder', self.seen[-1][1]))
        self.assertNotEqual(self.seen[-1][1], 'claude')  # the same try again, with the other family
        self.assertTrue(self.state().get('other_build'))  # spent now that it ran to its end


if __name__ == '__main__':
    unittest.main()
