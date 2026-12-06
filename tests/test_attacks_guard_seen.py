"""`doctor` says a guard is "installed, not yet seen working" until it has been seen to stop something in a
real run: never "supported"."""

import copy
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_owner_messages import Doctor

from fake import CFG


class TheGuardLine(unittest.TestCase):
    setUp = Doctor.setUp

    def lines(self, root):
        out = []
        setup.doctor(dict(copy.deepcopy(CFG), mode='practice'), out=out.append, root=root)
        return [x for x in out if 'check of each action' in x]

    def event(self, root, decision):
        d = Path(root) / '.factory' / 'runs' / '7' / 'turn-1'
        d.mkdir(parents=True)
        (d / 'events.jsonl').write_text(json.dumps({'call': {}, 'decision': {'decision': decision}}) + '\n')

    def test_before_any_run_the_guard_is_installed_and_not_yet_seen_working(self):
        for line in self.lines(Path(self.tmp)):
            self.assertNotIn('supported', line)
        hooked = [x for x in self.lines(Path(self.tmp)) if 'claude-code' in x]
        self.assertEqual(len(hooked), 1)
        self.assertIn('has not yet been seen to stop anything', hooked[0])

    def test_a_tool_with_no_proven_hook_is_not_counted_whatever_was_seen(self):
        self.event(self.tmp, 'block')
        bare = [x for x in self.lines(Path(self.tmp)) if 'runs on codex' in x]
        self.assertIn(
            'not yet run against the real tool', bare[0]
        )  # wired, tested with a stand-in: not counted as guarded
        self.assertNotIn('has stopped', bare[0])

    def test_a_recorded_block_makes_it_seen_working(self):
        self.event(self.tmp, 'block')
        hooked = [x for x in self.lines(Path(self.tmp)) if 'claude-code' in x]
        self.assertIn('has stopped 1 action', hooked[0])
        self.assertNotIn('not yet been seen', hooked[0])

    def test_calls_that_were_only_allowed_do_not_count(self):
        self.event(self.tmp, 'allow')
        hooked = [x for x in self.lines(Path(self.tmp)) if 'claude-code' in x]
        self.assertIn('has not yet been seen to stop anything', hooked[0])


del mock, os

if __name__ == '__main__':
    unittest.main()
