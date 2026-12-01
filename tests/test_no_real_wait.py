"""No test waits for real: the release's read-back asks again after a pause, and a test that reaches it with the real
`time.sleep` would stand still for minutes (a push timed out on one: a production that deploys nothing, asked again
every fifteen seconds for ten minutes). `tests/_paths.py` puts a pause that refuses in its place for every test; the
tests of the wait put their own clock there."""

import unittest
from unittest import mock

import _paths

from sfk import release


class NoTestWaitsForReal(unittest.TestCase):
    def test_the_release_pause_a_test_gets_refuses_to_wait(self):
        with self.assertRaises(_paths.WaitedForReal) as e:
            release.pause(15)
        self.assertIn('give it a clock', str(e.exception))
        self.assertNotIsInstance(e.exception, Exception)  # a step that catches errors does not swallow it

    def test_a_test_of_the_wait_puts_its_own_clock_in_and_the_guard_comes_back(self):
        waited = []
        with mock.patch.object(release, 'pause', waited.append):
            release.pause(15)
        self.assertEqual(waited, [15])
        with self.assertRaises(_paths.WaitedForReal):
            release.pause(1)


if __name__ == '__main__':
    unittest.main()
