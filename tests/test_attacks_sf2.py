"""An agent that fails by itself (changes nothing, crashes) goes up the same ladder as one whose change fails
the checks: the re-cut on the build side, the other model family, and only then the park. The park text says what
actually ran, and no local path reaches the card."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, runner


class AnAgentThatFailsByItself(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T00:00:00Z'}),  # restored: the tick sets the clock
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)

    def run_ticks(self, role, how, k=30):
        ran = []

        def launch(cfg, run, text, cwd, log_dir):
            ran.append(run)
            if run != role:
                return World(self.gh).launch(cfg, run, text, cwd, log_dir)
            if how == 'crash':
                log = self.root / 'agent.log'
                log.write_text('$ x\nexit 1\n--- prompt\n%s\n--- stdout\nboom\n--- stderr\nTraceback\n' % text)
                return False, log
            return True, None  # finishes and changes nothing

        for i in range(k):
            os.environ['FACTORY_NOW'] = '2026-11-22T%02d:00:00Z' % (i % 24)
            runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)
        return ran

    def said(self):
        return '\n'.join(c['body'] for c in self.gh.comments_[1])

    def test_a_builder_that_changes_nothing_or_crashes_gets_the_re_cut_and_the_other_family_before_the_park(self):
        for how in ('nothing', 'crash'):
            with self.subTest(how=how):
                self.setUp()
                self.gh.land_spec(1)
                ran = self.run_ticks('builder', how)
                self.assertEqual(ran[:5], ['builder'] * 3 + ['recut', 'builder'], ran)
                self.assertEqual(self.gh.stage(1), ['stage/human'])
                text = self.said()
                self.assertIn('a re-cut of the task', text)  # the park text says what ran
                self.assertIn('one more try by a different AI model', text)
                self.assertNotIn(str(self.root), text)  # no local path in the card
                self.assertNotIn('agent.log', text)

    def test_a_spec_writer_that_changes_nothing_or_crashes_gets_the_other_family_before_the_park(self):
        for how in ('nothing', 'crash'):
            with self.subTest(how=how):
                self.setUp()
                ran = self.run_ticks('spec_writer', how)
                self.assertEqual(ran[:4], ['spec_writer'] * 4, ran)
                self.assertEqual(self.gh.stage(1), ['stage/human'])
                self.assertIn('one more try by a different AI model', self.said())
                self.assertNotIn(str(self.root), self.said())


if __name__ == '__main__':
    unittest.main()
