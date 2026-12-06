"""A part of a functional specification that is not a list item or a paragraph is never dropped without a word: a
table is one requirement for each of its rows, a fenced block belongs to the sentence before it, and a part that cannot
be placed is named by `factory plan ids` and refused by `factory plan check` until the document's own file says it is
not a requirement. Through the command line, on a real repository. Nothing here runs in a real account."""

import json
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_w17_limits import project_with, run

from sfk import functional, plan

BASE = """# Pricing

## Tiers

The price depends on the tier.

- A gold customer pays 5 percent less.
"""
TABLE = """
| Tier | Discount |
|------|----------|
| Gold | 5% |
| Silver | 2% |
"""
FENCE = """
```
price = base * (1 - discount)
```
"""
DIR = Path(functional.DIR)


class Parts(unittest.TestCase):
    def setUp(self):
        self.root = project_with({})
        self.spec = Path(self.root) / 'given' / 'pricing.md'
        self.spec.parent.mkdir()

    def ids(self, text):
        self.spec.write_text(text)
        return run(self.root, 'plan', 'ids', str(self.spec))

    def prd(self):
        return (Path(self.root) / plan.PRD).read_text()

    def check(self):
        return run(self.root, 'plan', 'check')

    def test_a_table_is_one_requirement_for_each_of_its_rows_and_the_count_grows_by_the_rows(self):
        before = self.ids(BASE)[1]
        self.assertIn('plan ids: 2 requirement(s)', before)
        after = self.ids(BASE + TABLE)[1]
        self.assertIn('plan ids: 4 requirement(s)', after)  # one for each row; the header row is none
        (line,) = [x for x in self.prd().splitlines() if 'Gold | ' in x]
        self.assertIn('Tier: Gold | Discount: 5% (spec:', line)

    def test_ids_already_given_stay_when_a_table_is_added_and_only_its_rows_are_new(self):
        self.ids(BASE)
        first = dict(re.findall(r'- (R-\d+): (.*?) \(spec', self.prd()))
        said = self.ids(BASE + TABLE)[1]
        later = dict(re.findall(r'- (R-\d+): (.*?) \(spec', self.prd()))
        self.assertEqual({k: v for k, v in later.items() if k in first}, first)
        self.assertEqual(len(later), len(first) + 2)  # the table has two rows
        self.assertEqual(said.count(' new'), 2, said)

    def test_a_fenced_block_after_a_sentence_belongs_to_that_sentence_and_a_change_in_it_marks_that_unit(self):
        text = (
            BASE.replace('- A gold customer pays 5 percent less.\n', '')
            + FENCE
            + '\n- A gold customer pays 5 percent less.\n'
        )
        self.assertIn('plan ids: 2 requirement(s)', self.ids(text)[1])
        (line,) = [x for x in self.prd().splitlines() if 'price = base' in x]
        self.assertIn('The price depends on the tier. [price = base * (1 - discount)]', line)
        said = self.ids(text.replace('(1 - discount)', '(1 - rebate)'))[1]
        self.assertEqual(said.count('changed'), 1, said)

    def test_a_fenced_block_with_no_sentence_before_it_is_named_and_the_plan_check_refuses_it(self):
        text = '# Pricing\n\n## Tiers\n' + FENCE + '\n- A gold customer pays 5 percent less.\n'
        said = self.ids(text)[1]
        self.assertRegex(
            said, r'lines 5 to 7 were not made into a requirement: a fenced block with no sentence before it'
        )
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn('lines 5 to 7 were not made into a requirement', out)
        self.assertIn('pricing.not-requirements.json', out)

    def test_saying_in_the_documents_own_file_that_the_part_is_not_a_requirement_lets_the_plan_check_pass(self):
        text = '# Pricing\n\n## Tiers\n' + FENCE + '\n- A gold customer pays 5 percent less.\n'
        said = self.ids(text)[1]
        part = re.search(r'"hash": "(\w+)"', said).group(1)
        side = Path(self.root) / DIR / 'pricing.not-requirements.json'
        side.write_text(json.dumps({'parts': [{'hash': part, 'why': ''}]}))  # no reason: not said
        self.ids(text)
        self.assertIn('lines 5 to 7', self.check()[1])
        side.write_text(json.dumps({'parts': [{'hash': part, 'why': 'a formula for the reader, not a rule'}]}))
        self.assertIn('(said not to be)', self.ids(text)[1])
        self.assertNotIn('lines 5 to 7', self.check()[1])

    def test_a_flag_edited_into_the_sidecar_or_a_sidecar_with_the_part_removed_does_not_lift_the_refusal(self):
        text = '# Pricing\n\n## Tiers\n' + FENCE + '\n- A gold customer pays 5 percent less.\n'
        self.ids(text)
        side = Path(self.root) / DIR / 'pricing.ids.json'
        data = json.loads(side.read_text())
        self.assertNotIn('said', side.read_text())  # the sidecar keeps no verdict for a plant to flip
        data['unplaced'] = [{'lines': [5, 7], 'why': 'x', 'hash': 'x', 'said': True}]
        side.write_text(json.dumps(data))
        self.assertIn('lines 5 to 7', self.check()[1])
        data.pop('unplaced')
        side.write_text(json.dumps(data))
        self.assertIn('lines 5 to 7', self.check()[1])

    def test_a_fence_that_is_never_closed_names_what_it_swallowed(self):
        text = BASE + '\n```\nprice = 1\n\n- A silver customer pays 2 percent less.\n'
        said = self.ids(text)[1]
        self.assertIn('never closed', said)
        self.assertIn('plan ids: 2 requirement(s)', said)
        self.assertEqual(self.check()[0], 1)


if __name__ == '__main__':
    unittest.main()
