"""No test changes the process environment for the next: `tests/_paths.py` runs every test so that the environment is
the same after it as before (a `patch.dict(os.environ, ...).start()` that nobody stops was found in about forty files:
the clock, the scan and the grade wrapper stayed set, and a later test saw them)."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401


class AnEnvironmentPatchNobodyStopsDoesNotOutliveItsTest(unittest.TestCase):
    leaked = 'A_VARIABLE_THIS_TEST_FILE_SETS'

    def test_a_test_that_starts_a_patch_and_never_stops_it_leaves_nothing_behind(self):
        class Leaky(unittest.TestCase):
            def test_it(self):
                mock.patch.dict(os.environ, {AnEnvironmentPatchNobodyStopsDoesNotOutliveItsTest.leaked: '1'}).start()
                os.environ['A_SECOND_ONE'] = '2'

        result = unittest.TestResult()
        Leaky('test_it').run(result)
        self.assertTrue(result.wasSuccessful())
        self.assertNotIn(self.leaked, os.environ)
        self.assertNotIn('A_SECOND_ONE', os.environ)

    def test_what_a_test_found_set_is_still_set_after_it(self):
        os.environ['KEPT_FOR_THE_NEXT'] = '1'  # set before the inner test: the inner run restores to this
        self.addCleanup(os.environ.pop, 'KEPT_FOR_THE_NEXT', None)

        class Quiet(unittest.TestCase):
            def test_it(self):
                self.assertEqual(os.environ['KEPT_FOR_THE_NEXT'], '1')

        result = unittest.TestResult()
        Quiet('test_it').run(result)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(os.environ['KEPT_FOR_THE_NEXT'], '1')


if __name__ == '__main__':
    unittest.main()
