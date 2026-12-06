"""The one helper that says whether this computer lets a test open or bind a socket (tests/helpers.py): where it does
not (a reviewer's sandbox), a test that needs one is skipped with the stated cause and nothing else is; where it does,
nothing is skipped. And the helper that binds a socket by its short name, so a long temporary folder cannot stop it."""

import os
import shutil
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers
from helpers import needs_sockets


def outcome(test_case):
    """The result of running one test case class: (tests run, [(test, reason)] skipped, failures and errors)."""
    result = unittest.TestResult()
    unittest.defaultTestLoader.loadTestsFromTestCase(test_case).run(result)
    return result.testsRun, result.skipped, result.failures + result.errors


def forbidden(*args, **kwargs):
    raise PermissionError(1, 'Operation not permitted')


class Probe(unittest.TestCase):
    def setUp(self):
        helpers._sockets.clear()  # the answer is asked once: each case asks again
        self.addCleanup(helpers._sockets.clear)

    def decorated(self):
        @helpers.needs_sockets
        class Needs(unittest.TestCase):
            def test_it(self):
                socket.socket().close()

        return Needs

    @needs_sockets
    def test_where_sockets_work_it_says_so_and_a_test_that_needs_one_is_not_skipped(self):
        self.assertTrue(helpers.sockets_allowed())
        ran, skipped, bad = outcome(self.decorated())
        self.assertEqual((ran, skipped, bad), (1, [], []))

    def test_where_a_socket_is_forbidden_it_says_so_and_the_test_is_skipped_with_the_stated_cause(self):
        with mock.patch.object(socket, 'socket', forbidden):
            self.assertFalse(helpers.sockets_allowed())
            ran, skipped, bad = outcome(self.decorated())
        self.assertEqual(bad, [])
        self.assertEqual([reason for _, reason in skipped], ['sockets are not allowed here'])

    def test_a_refusal_to_bind_alone_is_a_forbidden_socket_too(self):
        class NoBind(socket.socket):
            def bind(self, address):
                raise PermissionError(1, 'Operation not permitted')

        with mock.patch.object(socket, 'socket', NoBind):
            self.assertFalse(helpers.sockets_allowed())

    @needs_sockets
    def test_it_is_asked_once(self):
        helpers.sockets_allowed()
        with mock.patch.object(socket, 'socket', forbidden):
            self.assertTrue(helpers.sockets_allowed())  # the first answer stands


class Bind(unittest.TestCase):
    @needs_sockets
    def test_a_socket_is_bound_in_a_folder_whose_path_is_too_long_for_one(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(folder), True)
        deep = folder / ('d' * 40)  # at least one level, also when the temporary folder is already too long
        while len(str(deep / 'sock')) < 130:
            deep = deep / ('d' * 40)
        deep.mkdir(parents=True)
        here = os.getcwd()
        with self.assertRaises(OSError):  # the plain bind is refused for the length
            s = socket.socket(socket.AF_UNIX)
            self.addCleanup(s.close)
            s.bind(str(deep / 'sock'))
        held = socket.socket(socket.AF_UNIX)
        self.addCleanup(held.close)
        helpers.bind_unix(held, deep / 'sock')
        self.assertTrue((deep / 'sock').exists())
        self.assertEqual(os.getcwd(), here)  # and the process is where it was


if __name__ == '__main__':
    unittest.main()
