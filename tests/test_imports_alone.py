"""A test file must import, and so run, the same alone as in the full run: each tests/test_*.py is imported in a fresh
process on its own, so an import that works only when another test file was loaded first fails here by name."""

import subprocess
import sys
import unittest
from pathlib import Path

from _paths import slow

TESTS = Path(__file__).resolve().parent


@slow
class ImportsAlone(unittest.TestCase):
    def test_every_test_file_imports_in_a_fresh_process(self):
        bad = []
        for path in sorted(TESTS.glob('test_*.py')):
            code = 'import sys; sys.path.insert(0, %r); import %s' % (str(TESTS), path.stem)
            r = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, cwd=str(TESTS.parent))
            if r.returncode != 0:
                bad.append('%s: %s' % (path.name, (r.stderr.strip().splitlines() or ['?'])[-1]))
        self.assertEqual(bad, [], 'test files that need another one loaded first')


if __name__ == '__main__':
    unittest.main()
