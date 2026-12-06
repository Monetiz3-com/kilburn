"""The analysis's step at the end of a runner pass never ends the runner's loop: a project whose main is not on GitHub
yet (no `origin/main`, so the code map has no commit to read) is said, and the pass goes on."""

import copy
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import tick

from fake import CFG


class NoMainYet(unittest.TestCase):
    def test_it_is_said_and_never_raised(self):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        said = []
        got = tick.maybe(root, dict(copy.deepcopy(CFG), analysis='on'), said.append, launch=lambda *a: (True, ''))
        self.assertIsNone(got)
        self.assertTrue(any(line.startswith('analysis not refreshed:') for line in said), said)


if __name__ == '__main__':
    unittest.main()
