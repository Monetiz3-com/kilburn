"""A lost sign-in needs the owner, so it is a first item on the page at once; a usage limit says there is nothing
to do and when the factory tries again, in the computer's local time. Through the runner step and the page."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_runner import CARD, no_gate

from fake import CFG, FakeGitHub
from helpers import not_a_mac
from sfk import agents, page, runner


class ASignInOrALimit(unittest.TestCase):
    def setUp(self):
        not_a_mac(self)
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T10:00:00Z', 'TZ': 'Etc/GMT-2'}),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)

    def tick_with(self, said):
        def launch(cfg, role, text, cwd, log_dir):
            log = self.root / 'agent.log'
            log.write_text('$ x\nexit 1\n--- prompt\n%s\n--- stdout\n\n--- stderr\n%s\n' % (text, said))
            return False, log

        runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)

    def first(self):
        return [text for _, text in page.first_items(self.gh, self.cfg, self.root, '')]

    def test_a_lost_sign_in_is_a_first_item_at_once_naming_what_to_do(self):
        self.tick_with('Please run /login to sign in')
        (item,) = [x for x in self.first() if 'signed out' in x]
        self.assertIn('Sign in again on the computer that runs the factory', item)
        self.assertTrue(item.startswith('The building'), item)

    def test_a_usage_limit_says_nothing_is_needed_and_when_it_tries_again_in_local_time(self):
        self.tick_with('Claude usage limit reached')
        (item,) = [x for x in self.first() if 'usage limit' in x]
        self.assertIn('nothing to do', item)
        self.assertIn('12:30', item)  # 10:00 UTC plus the 30 minute wait, on a computer two hours ahead
        self.assertNotIn('signed out', item)
        self.assertNotIn('2026-11-22T', item)  # no raw time stamp


if __name__ == '__main__':
    unittest.main()
