"""`factory drill`: what each piece of local state is, whether it is here, and what a loss of it costs."""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from circling import drill


class TheDrillReport(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / '.factory' / 'records').mkdir(parents=True)

    def lines(self):
        return {x.split(':', 1)[0]: x for x in drill.report(self.root)}

    def test_a_piece_that_is_here_is_said_to_be_here(self):
        self.assertIn("the runner's run records: here", drill.report(self.root))

    def test_a_piece_that_is_rebuilt_says_where_from_and_costs_nothing(self):
        said = self.lines()['the team halt']
        self.assertIn('rebuilt from a mark on the page issue on GitHub', said)
        self.assertNotIn('is gone', said)

    def test_a_piece_only_this_computer_holds_says_in_three_sentences_what_its_loss_costs(self):
        said = self.lines()["the ledger of the owner's records already acted on"]
        self.assertEqual(said.count('. '), 2)  # three sentences, the last ends the line
        self.assertIn('already acted on can be read and acted on again', said)
        self.assertIn('anything done twice', said)

    def test_the_saved_infrastructure_plans_and_the_total_spent_are_a_piece_only_this_computer_holds(self):
        said = self.lines()['the saved infrastructure plans, and the total spent on applied ones']
        self.assertEqual(said.count('. '), 2)
        self.assertIn('must be planned again', said)
        self.assertIn("read back from GitHub's statuses", said)
        self.assertIn('the spend limit cannot be checked', said)
        (self.root / '.factory' / 'infra').mkdir()
        self.assertIn(
            'the saved infrastructure plans, and the total spent on applied ones: here', drill.report(self.root)
        )

    def test_the_report_changes_nothing(self):
        before = sorted(p.name for p in (self.root / '.factory').iterdir())
        drill.report(self.root)
        self.assertEqual(before, sorted(p.name for p in (self.root / '.factory').iterdir()))


if __name__ == '__main__':
    unittest.main()
