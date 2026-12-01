"""Doctor says of the model levels that they are the kit's call and not measured, and which job runs at which level;
with no job at a level it says nothing of them. Through doctor's own entry."""

import copy
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from helpers import repo_with_origin


class TheLine(unittest.TestCase):
    def setUp(self):
        _, self.root = repo_with_origin()
        self.cfg = dict(copy.deepcopy(CFG), main='main')

    def lines(self):
        out = []
        setup.doctor(self.cfg, out.append, self.root)
        return [x for x in out if 'model levels' in x]

    def test_a_job_at_a_level_is_said_with_the_levels_being_the_kits_call_and_not_measured(self):
        self.cfg['jobs'] = dict(self.cfg['jobs'], builder={'side': 'secondary', 'model': '', 'tier': 'standard'})
        said = self.lines()
        self.assertEqual(len(said), 1)
        self.assertIn('builder at standard', said[0])
        self.assertIn("the kit's call, not measured", said[0])
        self.assertFalse(said[0].startswith('PROBLEM'))  # it is information, never a failure

    def test_no_job_at_a_level_says_nothing_of_levels(self):
        self.assertEqual(self.lines(), [])

    def test_a_job_with_a_model_of_its_own_is_not_at_a_level(self):
        self.cfg['jobs'] = dict(self.cfg['jobs'], builder={'side': 'secondary', 'model': 'x', 'tier': 'standard'})
        self.assertEqual(self.lines(), [])


if __name__ == '__main__':
    unittest.main()
