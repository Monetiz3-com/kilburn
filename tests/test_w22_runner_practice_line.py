"""`factory run` says the practice line at every start of a practice run, and only then: the one sentence is the core's
(`approvals.PRACTICE_LINE`), not one read from another package."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import Project

from sfk import approvals, runner


def started(mode):
    p = Project({'mode': mode})
    said = []
    with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
        runner.loop(p.gh, p.cfg(), p.root, once=True, out=said.append, gate=lambda *a: False)
    return '\n'.join(said)


class ThePracticeLine(unittest.TestCase):
    def test_a_practice_run_says_it_at_its_start(self):
        self.assertIn(approvals.PRACTICE_LINE, started('practice'))

    def test_a_real_run_does_not(self):
        self.assertNotIn(approvals.PRACTICE_LINE, started('real'))


if __name__ == '__main__':
    unittest.main()
