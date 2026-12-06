"""0.9.3, native Windows (KI-39): a model tool installed as an npm `.cmd` shim is found and started. On Windows a
program is started by `CreateProcess`, which adds `.exe` and no other ending, so a tool the search path finds as
`claude.cmd` must be started by the path the search found, not by its bare name; else the precheck says it is missing
while it is installed. The first test shows the path is what is started (here, with a stand-in for the run); the
second, on Windows only, makes a real shim."""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck

from helpers import windows_only


class TheToolIsStartedByTheFoundPath(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_what_is_run_is_the_path_the_search_found_and_no_tool_is_missing_when_one_is_found(self):
        seen = []

        def spy(argv, **kw):
            seen.append(argv)
            import subprocess

            return subprocess.CompletedProcess(argv, 0, 'ok', '')

        env = {'PATH': str(self.tmp)}
        with (
            mock.patch('shutil.which', lambda name, path=None: str(self.tmp / (name + '.cmd'))),
            mock.patch('sfk.common.run', spy),
        ):
            code, first, _, _ = precheck.ask(['claude', 'auth', 'status'], env)
        self.assertEqual(code, 0)
        self.assertEqual(seen, [[str(self.tmp / 'claude.cmd'), 'auth', 'status']])
        with mock.patch('shutil.which', lambda name, path=None: None):
            self.assertEqual(precheck.ask(['claude', 'auth', 'status'], env), (None, '', [], ''))

    @windows_only('a real `.cmd` shim is started')
    def test_a_real_shim_is_started(self):
        (self.tmp / 'claude.cmd').write_text('@echo off\r\necho logged in as someone\r\n', encoding='utf-8')
        env = dict(os.environ, PATH=str(self.tmp) + os.pathsep + os.environ.get('PATH', ''))
        code, first, _, _ = precheck.ask(['claude', 'auth', 'status'], env)
        self.assertEqual(code, 0)
        self.assertIn('logged in', first)


if __name__ == '__main__':
    unittest.main(argv=sys.argv)
