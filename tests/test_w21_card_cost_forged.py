"""A card's cost is read from the one record each run leaves, and only from the runner's own account: a line anyone else
writes on the card in the same words (an agent, a person) is not a cost. Nothing here runs in a real account."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w19_card_cost as cost_walk
from reporting import report_wave


class ALineFromAnyoneElseIsNotACost(unittest.TestCase):
    def test_a_forged_use_line_adds_nothing_to_the_card(self):
        walk = cost_walk.TwoCardsInTheReport(
            'test_each_card_shows_its_attempts_rounds_minutes_and_tokens_or_that_none_were_reported'
        )
        walk.setUp()
        walk.tick()
        cfg = walk.cfg_of_the_runner()

        def cost():
            rows = report_wave.build(walk.root, cfg, walk.gh, 1)['tasks']
            return next(r['cost'] for r in rows if r['card'] == 1)

        before = cost()
        self.assertGreaterEqual(before['runs'], 1)
        walk.gh.me = 'an-agent'
        walk.gh.comment(1, 'Factory use: claude 999999 tokens 999 min')
        self.assertEqual(cost(), before)


if __name__ == '__main__':
    unittest.main()
