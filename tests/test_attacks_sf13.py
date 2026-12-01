"""The owner's set of choices on a parked card is one definition (common.CHOICES), and the comment, the page, the
record values, the machine's reader and `release` all agree with it."""

import copy
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from management import choicewords, pagewords
from reporting import pagerender

from fake import CFG, FakeGitHub
from sfk import approvals, common, decisions, flow, runner
from sfk.common import FactoryError

WORDS = {
    'drop': ('drop it',),
    'simpler': ('simpler',),
    'more': ('more effort', 'keep going'),
    'retry': ('try again',),
    'accept': ('accept',),
    'restore': ('restore',),
}
STATES = (
    {'parked': 'build', 'parked_from': 'build', 'fails': 4},
    {'parked': 'build', 'parked_from': 'build', 'parked_why': 'wait', 'wait_why': 'network unreachable'},
    {'parked': 'spec', 'parked_from': 'spec', 'parked_why': 'plan'},
    {'parked': 'build', 'parked_from': 'build', 'parked_why': 'dropped_dep', 'dropped_deps': ['1']},
)


class OneSetOfChoices(unittest.TestCase):
    def test_every_place_that_names_the_choices_agrees_with_the_one_definition(self):
        want = set(common.CHOICES)
        self.assertEqual(set(runner.CHOICES), want)
        self.assertEqual(set(decisions.CHOICES), want - {'accept'})  # a plan's accept is read on the plan's own item
        self.assertTrue(want <= set(approvals.VALUES))
        self.assertEqual(set(pagewords.CHOICE_WORDS), want)  # the sentence the page says for each
        self.assertTrue(want <= set(pagerender.BUTTONS))  # and the button it shows

    def test_every_choice_a_state_offers_is_a_choice_and_is_put_in_the_comment_the_owner_reads(self):
        cfg = dict(CFG, approval_source='records')
        for st in STATES:
            offered = flow.allowed_choices(st, cfg)
            self.assertTrue(offered and set(offered) <= set(common.CHOICES), (st, offered))
            lines = [x for x in choicewords.choices_text(1, st, cfg).splitlines() if x.startswith('- ')]
            self.assertEqual(len(lines), len(offered), (st, lines))  # one line for each choice, and no other
            self.assertEqual(len(offered), len(lines))
            for choice, line in zip(offered, lines):
                self.assertTrue(any(w in line.lower() for w in WORDS[choice]), (choice, line))

    def test_a_record_for_every_choice_is_a_valid_record_and_has_a_button(self):
        for choice in common.CHOICES:
            rec = {'item': 'card/1', 'version': 'state:abc', 'value': choice, 'who': 'o', 'at': 'x', 'via': 'page'}
            self.assertFalse([p for p in approvals.problems(rec) if 'value' in p], choice)
            self.assertIn(choice, pagerender.BUTTONS)

    def test_release_knows_exactly_these_choices(self):
        gh = FakeGitHub()
        cfg = copy.deepcopy(CFG)
        gh.add_issue(1, 'x', labels=('factory', 'stage/human'))
        with self.assertRaises(FactoryError) as e:
            runner.release(gh, cfg, 1, choice='bogus')
        for choice in common.CHOICES:
            self.assertIn(choice, str(e.exception))
        _ = Path(tempfile.mkdtemp())


if __name__ == '__main__':
    unittest.main()
