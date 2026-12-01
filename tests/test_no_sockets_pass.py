"""The fast set can be run with every socket refused (`--no-sockets`, a pass of the full set): the test process gets
tests/no_sockets on its path, whose `sitecustomize.py` makes a socket raise the permission error a sandbox gives, and a
test that needs one but does not say so fails there."""

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import fast
import full

TESTS = Path(__file__).resolve().parent


class TheFastSetWithEverySocketRefused(unittest.TestCase):
    def test_the_option_puts_the_refusing_folder_on_the_path_of_the_test_processes_and_only_with_it(self):
        refusing = str(TESTS / 'no_sockets')
        with mock.patch.dict(os.environ):
            os.environ.pop('PYTHONPATH', None)  # (this run may itself be the pass that has it)
            with_it = fast.process_env(['--no-sockets'])
            self.assertEqual(with_it['PYTHONPATH'].split(os.pathsep)[0], refusing)
            self.assertNotIn(refusing, fast.process_env([]).get('PYTHONPATH', ''))
            os.environ['PYTHONPATH'] = '/elsewhere'
            self.assertEqual(fast.process_env(['--no-sockets'])['PYTHONPATH'], refusing + os.pathsep + '/elsewhere')
        self.assertIn('--no-sockets', full.OPTIONS)

    def test_a_process_with_that_path_cannot_make_or_pair_a_socket(self):
        env = fast.process_env(['--no-sockets'])
        for call in ('socket.socket()', 'socket.socketpair()', 'socket.create_connection(("127.0.0.1", 9))'):
            r = subprocess.run(
                [sys.executable, '-c', 'import socket; %s' % call], env=env, capture_output=True, text=True
            )
            self.assertNotEqual(r.returncode, 0, call)
            self.assertIn('PermissionError', r.stderr, call)

    def test_the_full_set_runs_the_pass_and_it_ends_in_no_failure(self):
        source = (TESTS / 'full.py').read_text()
        self.assertIn("fast.main(['--no-sockets']", source)
        got = fast.in_a_process('test_sockets_helper', ['--no-sockets'])[1]
        self.assertEqual(got['failed'], [], got['report'])
        self.assertGreater(got['ran'], 0)

    def test_the_closing_line_of_the_pass_says_every_socket_was_refused(self):
        import contextlib
        import io

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fast.main(['--no-sockets', '--only', 'test_sockets_helper'])
        self.assertRegex(out.getvalue(), r'the fast set with every socket refused: \d+ tests')

    def test_a_test_that_needs_a_socket_and_is_not_marked_fails_in_the_pass(self):
        code = (
            'import socket, unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n'
            '        socket.socket().close()\nunittest.main(argv=["x"])'
        )
        r = subprocess.run(
            [sys.executable, '-c', code], env=fast.process_env(['--no-sockets']), capture_output=True, text=True
        )
        self.assertNotEqual(r.returncode, 0, r.stderr)
        self.assertIn('PermissionError', r.stderr)


if __name__ == '__main__':
    unittest.main()
