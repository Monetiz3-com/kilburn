"""`scan --history` keeps to its time limit inside one huge commit, and says it is still reading."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import leaks


class HistoryLimitTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.d, True)
        git = ['git', '-C', self.d, '-c', 'user.name=t', '-c', 'user.email=t@t']
        subprocess.run(git[:3] + ['init', '-q'], check=True)
        Path(self.d, 'big.txt').write_text(''.join('line %d\n' % i for i in range(200000)))
        subprocess.run(git + ['add', '-A'], check=True)
        subprocess.run(git + ['commit', '-qm', 'one huge root commit'], check=True)

    def test_the_limit_holds_inside_one_commit(self):
        ticks = iter([0.0, 0.0] + [100.0] * 100000)  # the clock: after the start, every read is past the limit
        said = []
        with mock.patch.object(leaks.time, 'monotonic', lambda: next(ticks)):
            hits, looked, why = leaks.scan_history(self.d, minutes=1, progress=said.append)
        self.assertIn('time limit', why)
        self.assertEqual((hits, looked), ([], 0))  # git was stopped inside the commit, not at the end of it

    def test_a_line_over_the_cap_is_refused_by_the_command_and_never_read_whole(self):
        from test_w19_scan import scan

        with mock.patch.object(leaks, 'HISTORY_LINE', 1 << 20):  # a megabyte, for the test
            Path(self.d, 'long.txt').write_text('x' * (3 << 20))  # one line, three times the cap, and no newline
            git = ['git', '-C', self.d, '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run(git + ['add', '-A'], check=True)
            subprocess.run(git + ['commit', '-qm', 'a very long line'], check=True)
            hits, looked, why = leaks.scan_history(self.d, minutes=10)
            self.assertIn('could not scan: a line is over 1 megabytes', why)
            rc, out = scan(Path(self.d), '--history')
        self.assertEqual(rc, 1)  # refused: a history that could not be read is not a clean one
        self.assertIn('could not scan', out)

    def test_a_small_history_is_read_whole(self):
        hits, looked, why = leaks.scan_history(self.d, minutes=10)
        self.assertEqual((looked, why), (1, ''))


if __name__ == '__main__':
    unittest.main()
