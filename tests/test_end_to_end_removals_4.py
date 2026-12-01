"""Removal cases 4 of 6: each takes away the code of one piece and the whole walk must stop at the step that needs it
and say which. The rows are shared out by tests/test_end_to_end.py (removals_slice), six modules so that the runner
spreads them over the cores; this one runs its own, `pool_width()` at a time."""

import unittest

from _paths import slow

from test_end_to_end import run_removals


@slow
class RemovingAStepsCodeFailsTheWalkAtThatStep(unittest.TestCase):
    def setUp(self):
        from helpers import need_openssl

        need_openssl()  # the walks sign the owner's approvals with the real openssl

    def test_each_removal_stops_the_walk_at_the_step_named(self):
        self.assertEqual(run_removals(4), [])


if __name__ == '__main__':
    unittest.main()
