"""a named pipe in the tree must not hang a scan: it is named and not read; a guard scan refuses it by name."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import leaks
from sfk.common import FactoryError

FACTORY = str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py')


class PipeTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.d, True)
        Path(self.d, 'a.txt').write_text('nothing here\n')
        os.mkfifo(os.path.join(self.d, 'pipe'))

    def test_whole_tree_scan_names_the_pipe_and_ends(self):
        r = subprocess.run(
            [sys.executable, FACTORY, 'scan', self.d],
            capture_output=True,
            text=True,
            timeout=30,
            cwd=self.d,
            stdin=subprocess.DEVNULL,
        )
        self.assertIn('pipe', r.stdout)
        self.assertIn('could not be read', r.stdout)
        self.assertIn('not a regular file', r.stdout)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)  # not all scanned: never a clean 0

    def test_a_pipe_named_to_a_guard_scan_is_refused_not_waited_for(self):
        with self.assertRaises(FactoryError) as e:
            leaks.scan_paths([os.path.join(self.d, 'pipe')], self.d)
        self.assertIn('not a regular file', str(e.exception))

    def test_a_link_to_a_pipe_is_not_waited_for_either(self):
        os.symlink('pipe', os.path.join(self.d, 'link'))
        with self.assertRaises(FactoryError):
            leaks.scan_paths([os.path.join(self.d, 'link')], self.d)


if __name__ == '__main__':
    unittest.main()
