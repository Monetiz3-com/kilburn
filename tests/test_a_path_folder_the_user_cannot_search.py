"""A folder on PATH that the user cannot search (what `sudo -u user` leaves when it keeps a PATH with /root/...) makes
Python raise PermissionError for a command it cannot find. The kit's command runner says "command not found" with the
reason and exit code 127, as for any missing program, and never a traceback."""

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import adapters, common

SCRIPTS = str(Path(common.__file__).resolve().parent.parent)


def nobody():
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)


class AFolderTheUserCannotSearch(unittest.TestCase):
    def test_a_refused_start_is_told_with_its_reason_and_no_traceback(self):
        with mock.patch.object(adapters, 'CommandPopen', side_effect=PermissionError(13, 'Permission denied')):
            done = common.run(['some-command'])
        self.assertEqual(done.returncode, 127)
        self.assertEqual(done.stderr, 'some-command: command not found (Permission denied)')

    def test_a_program_by_path_that_cannot_run_is_told_as_a_shell_does(self):
        program = Path(tempfile.mkdtemp()) / 'prog'
        program.write_text('#!/bin/sh\n')
        program.chmod(0o644)  # there, but not executable
        done = common.run([str(program)])
        self.assertEqual(done.returncode, 126)
        self.assertIn('cannot be run (Permission denied)', done.stderr)

    def test_a_missing_program_is_told_as_before_with_its_reason(self):
        done = common.run(['no-such-command-here'])
        self.assertEqual(
            (done.returncode, done.stderr.split(' (')[0]), (127, 'no-such-command-here: command not found')
        )

    @unittest.skipUnless(os.geteuid() == 0, 'a folder is closed to a user only when the test is not root')
    def test_a_path_with_a_closed_folder_as_a_user_that_is_not_root(self):
        closed = Path(tempfile.mkdtemp()) / 'closed'
        closed.mkdir()
        closed.chmod(0)
        self.addCleanup(closed.chmod, stat.S_IRWXU)
        for flag, path in ('-x', sys.executable), ('-r', SCRIPTS + '/sfk/common.py'):
            if subprocess.run(['test', flag, path], preexec_fn=nobody).returncode:
                self.skipTest(
                    'the other user cannot reach %s here (it is under a folder only its owner may enter)' % path
                )
        code = (
            'import sys; sys.path.insert(0, %r); from sfk import common; '
            'r = common.run(["no-such-command-here"]); print(r.returncode, r.stderr)'
        )
        r = subprocess.run(
            [sys.executable, '-c', code % SCRIPTS],
            capture_output=True,
            text=True,
            preexec_fn=nobody,
            env=dict(os.environ, PATH='%s:%s' % (closed, os.environ['PATH'])),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith('127 no-such-command-here: command not found'), r.stdout)


if __name__ == '__main__':
    unittest.main()
