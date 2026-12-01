"""`scan` and `scan-diff` need no settings: garbled or unusable ones do not stop them."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

FACTORY = str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py')


class ScanNoSettingsTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.d, True)
        subprocess.run(['git', 'init', '-q', self.d], check=True)
        Path(self.d, '.factory').mkdir()
        Path(self.d, '.factory', 'config.json').write_text('{ not json')  # the project's settings, garbled
        Path(self.d, 'a.txt').write_text('nothing here\n')

    def factory(self, *args):
        return subprocess.run(
            [sys.executable, FACTORY, *args],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=self.d,
            stdin=subprocess.DEVNULL,
        )

    def test_scan_goes_on_with_garbled_settings(self):
        r = self.factory('scan', '.')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('0 file(s) with hits', r.stdout)

    def test_scan_diff_goes_on_with_garbled_settings(self):
        for cmd in (['add', '-A'], ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'one']):
            subprocess.run(['git', '-C', self.d, *cmd], check=True, capture_output=True)
        r = self.factory('scan-diff', 'HEAD', 'HEAD')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn('not valid JSON', r.stdout + r.stderr)

    def test_the_gates_own_scan_does_not_go_on_without_settings(self):
        from sfk import leaks
        from sfk.common import FactoryError

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': self.d}), self.assertRaises(FactoryError):
            leaks.scan_paths([self.d], self.d)
        git = ['git', '-C', self.d, '-c', 'user.name=t', '-c', 'user.email=t@t']
        for text in ('one\n', 'two\n'):
            Path(self.d, 'b.txt').write_text(text)
            subprocess.run(git + ['add', '-A'], check=True, capture_output=True)
            subprocess.run(git + ['commit', '-qm', text], check=True, capture_output=True)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': self.d}), self.assertRaises(FactoryError):
            leaks.scan_diff('HEAD~1', 'HEAD', self.d)

    def test_another_command_still_stops_on_them(self):
        r = self.factory('status')
        self.assertNotEqual(r.returncode, 0)


if __name__ == '__main__':
    unittest.main()
