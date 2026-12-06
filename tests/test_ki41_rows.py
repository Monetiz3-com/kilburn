"""KI-41: each row of a table in a functional specification is its own requirement. The migration from a table made one
requirement before (a state the code that made it wrote): nothing reopens at the upgrade, a table edit reopens the
cards of the whole-table requirement once, a second look changes nothing, and a replan naming the rows retires it."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from brief import signature as brief_signature
from plandecide import rows
from planning import requirement_ids as ri

from helpers import repo_with_origin
from repo_helpers import git_
from sfk import flow, functional, plan
from sfk.common import DEFAULTS

BASE = '# Pricing\n\n## Tiers\n\nThe price depends on the tier.\n\n- A gold customer pays 5 percent less.\n'
OLD = '\n| Tier | Discount |\n| Gold | 5% |\n| Silver | 2% |\n| Bronze | 1% |\n'  # no rule line: one unit, as before
RULED = '\n| Tier | Discount |\n|------|----------|\n| Gold | 5% | \n| Silver | 2% |\n| Bronze | 1% |\n'


class WhatARowIs(unittest.TestCase):
    def test_a_row_reads_alone_with_its_header_and_the_header_and_rule_are_no_requirement(self):
        lines = ['| Tier | Discount |', '|---|---|', '| Gold | 5% |', '| Silver | 2% |']
        self.assertEqual(rows.row_texts(lines), ['Tier: Gold | Discount: 5%', 'Tier: Silver | Discount: 2%'])

    def test_an_empty_cell_a_missing_cell_and_an_empty_header_cell_are_read(self):
        lines = ['| Tier | Discount |', '|---|---|', '| Gold | |', '| Silver |', '| | 9% |']
        self.assertEqual(rows.row_texts(lines), ['Tier: Gold | Discount:', 'Tier: Silver', 'Tier: | Discount: 9%'])
        self.assertEqual(rows.row_texts(['| Tier | |', '|---|---|', '| Gold | 5% |']), ['Tier: Gold | 5%'])

    def test_a_table_with_no_rule_line_no_body_or_one_column_stays_one_unit(self):
        self.assertIsNone(rows.row_texts(['| Tier | Discount |', '| Gold | 5% |', '| Silver | 2% |']))
        self.assertIsNone(rows.row_texts(['| Tier | Discount |', '|---|---|']))
        self.assertIsNone(rows.row_texts(['| Tier |', '|---|', '| Gold |']))

    def test_the_parts_of_a_document_give_one_unit_for_each_row_with_its_own_anchor(self):
        units, lost = ri.parts(BASE + RULED)
        self.assertEqual(lost, [])
        self.assertEqual(
            [t for _, t in units][2:],
            ['Tier: Gold | Discount: 5%', 'Tier: Silver | Discount: 2%', 'Tier: Bronze | Discount: 1%'],
        )
        self.assertEqual([a for a, _ in units][2:], ['Pricing > Tiers #3', 'Pricing > Tiers #4', 'Pricing > Tiers #5'])

    def test_a_rule_line_with_no_table_round_it_is_no_requirement(self):
        units, lost = ri.parts('# Pricing\n\n|---|---|---|\nThe price depends on the tier.\n')
        self.assertEqual([t for _, t in units], ['The price depends on the tier.'])
        self.assertEqual(lost, [])

    def test_the_old_text_of_a_table_is_the_same_whole_a_table_without_a_rule_gives(self):
        units, _ = ri.parts(BASE + OLD)
        self.assertEqual(units[2][1], '| Tier | Discount | ; | Gold | 5% | ; | Silver | 2% | ; | Bronze | 1% |')
        self.assertEqual(
            rows.whole(['| Tier | Discount |', '|---|---|', '| Gold | 5% |']), '| Tier | Discount | ; | Gold | 5% |'
        )


class TheUpgradeOfATableMadeBefore(unittest.TestCase):
    """The state the code before made: a table that is one requirement, cited by a task whose card was built on it."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        (self.root / 'docs/program').mkdir(parents=True, exist_ok=True)
        (self.root / 'docs/program/PRD.md').write_text(tp.PRD)
        self.doc = self.root / 'given.md'
        self.ids(BASE + OLD)  # the table is one unit: R-5
        self.wave(['R-1', 'R-2', 'R-3', 'R-4', 'R-5'])
        self.old = self.land('before')

    def ids(self, text):
        self.doc.write_text(text)
        said = []
        ri.make_ids(self.root, str(self.doc), out=said.append)
        return said

    def prd(self):
        text = (self.root / 'docs/program/PRD.md').read_text()
        return text.split('<!-- factory-requirements:begin -->')[1].split('<!-- factory-requirements:end -->')[0]

    def line(self, rid):
        return next((x for x in self.prd().splitlines() if x.startswith('- %s' % rid)), '')

    def units(self):
        return {
            u['id']: u for u in json.loads((self.root / 'docs/plan/functional/given.ids.json').read_text())['units']
        }

    def wave(self, ids):
        (self.root / 'docs/plan').mkdir(parents=True, exist_ok=True)
        (self.root / 'docs/plan/wave-1.json').write_text(tp.wave([tp.task('A', ids)]))

    def land(self, message):
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', message)
        git_(self.root, 'push', '-q', 'origin', 'main')
        git_(self.root, 'fetch', '-q', 'origin')
        return plan.requirement_signature(self.root, 'origin/main', dict(DEFAULTS), 'wave-1/A')

    def reopened(self, built, now):
        return flow.requirements_changed({'state': {'req_sig': built}, 'reqs': now})

    def test_the_upgrade_leaves_the_table_line_byte_for_byte_and_reopens_nothing(self):
        before = self.line('R-5')
        said = self.ids(BASE + RULED)
        self.assertEqual(self.line('R-5'), before)
        self.assertEqual(self.units()['R-5']['rows'], ['R-6', 'R-7', 'R-8'])
        self.assertTrue(self.units()['R-5']['legacy_table'])
        self.assertIn('R-5 was split into R-6, R-7, R-8: name them when you next replan', said)
        self.assertEqual(self.reopened(self.old, self.land('upgrade')), [])
        for row in ('R-6', 'R-7', 'R-8'):
            self.assertTrue(self.line(row).endswith('; row of R-5)'), self.line(row))

    def test_the_plan_check_on_the_upgraded_main_refuses_none_of_it_and_says_the_split_once(self):
        self.ids(BASE + RULED)
        self.land('upgrade')
        notes = []
        out = plan.check(self.root, 'origin/main', notes=notes)
        self.assertEqual([x for x in out if 'R-6' in x or 'R-7' in x or 'R-8' in x or 'retired' in x], [], out)
        self.assertEqual(
            [n for n in notes if 'was split into' in n],
            ['R-5 was split into R-6 to R-8: name them when you next replan'],
        )

    def test_a_second_run_changes_nothing_in_the_plan_or_the_sidecar(self):
        self.ids(BASE + RULED)
        prd, side = self.prd(), (self.root / 'docs/plan/functional/given.ids.json').read_text()
        self.assertNotRegex(' '.join(self.ids(BASE + RULED)), r'R-\d+ (new|changed|retired)')
        self.assertEqual((self.prd(), (self.root / 'docs/plan/functional/given.ids.json').read_text()), (prd, side))

    def test_a_row_edit_reopens_the_cards_of_the_table_once_and_a_second_run_does_not(self):
        self.ids(BASE + RULED)
        built = self.land('upgrade')
        edited = BASE + RULED.replace('Silver | 2%', 'Silver | 3%')
        said = self.ids(edited)
        self.assertEqual(sorted(x for x in said if x.endswith('changed')), ['R-5 changed', 'R-7 changed'])
        self.assertTrue(self.line('R-5').endswith('; edits 1)'), self.line('R-5'))
        now = self.land('row edit')
        self.assertEqual(self.reopened(built, now), ['R-5'])
        self.assertEqual(self.reopened(now, now), [])  # the card keeps the new signature
        prd = self.prd()
        self.ids(edited)
        self.assertEqual(self.prd(), prd)  # the same document again: byte for byte

    def test_a_card_whose_stored_signature_is_older_still_reopens_once(self):
        self.ids(BASE + RULED)
        built = self.land('upgrade')
        added = brief_signature.ADDED_IN_2
        no_version = {k: v for k, v in built.items() if k != '_v' and k not in added and not k.startswith('depends:')}
        self.ids(BASE + RULED.replace('Silver | 2%', 'Silver | 3%'))
        now = self.land('row edit')
        self.assertEqual(self.reopened(no_version, now), ['R-5'])
        self.assertIn('_v', built)
        self.assertTrue(
            [k for k in built if k.startswith('task:')]
        )  # the stored one that carries both is the one above

    def test_a_header_edit_a_row_added_and_a_row_deleted_each_count_once_for_the_table(self):
        self.ids(BASE + RULED)
        self.ids(BASE + RULED.replace('Discount', 'Off'))  # every row's text changed, one edit of the table
        self.assertEqual(self.units()['R-5']['edits'], 1)
        self.ids(BASE + RULED.replace('Discount', 'Off') + '| Platinum | 9% |\n')
        self.assertEqual(self.units()['R-5']['edits'], 2)
        self.ids(BASE + RULED.replace('Discount', 'Off').replace('| Bronze | 1% |\n', ''))
        self.assertEqual(self.units()['R-5']['edits'], 3)

    def test_a_table_edited_by_the_same_run_that_upgrades_it_reopens_once(self):
        said = self.ids(BASE + RULED.replace('Silver | 2%', 'Silver | 3%'))
        self.assertIn('R-5 changed', said)
        self.assertEqual(self.units()['R-5']['edits'], 1)
        self.assertEqual(self.reopened(self.old, self.land('edit and upgrade')), ['R-5'])

    def test_a_document_edited_by_hand_is_refused_until_the_ids_are_made_again(self):
        self.ids(BASE + RULED)
        self.assertEqual(functional.problems(self.root), [])
        self.doc.write_text(BASE + RULED.replace('Silver | 2%', 'Silver | 3%'))
        (self.root / 'docs/plan/functional/given.md').write_text(self.doc.read_text())  # the stored copy, edited
        self.assertTrue([x for x in functional.problems(self.root) if 'changed since its requirement ids' in x])

    def test_a_replan_that_names_the_rows_retires_the_table_and_the_rows_stand_alone(self):
        self.ids(BASE + RULED)
        self.land('upgrade')
        self.wave(['R-1', 'R-2', 'R-3', 'R-4', 'R-6', 'R-7', 'R-8'])  # the tasks name the rows now
        said = self.ids(BASE + RULED)
        self.assertIn('R-5 retired', said)
        self.assertTrue(self.line('R-5').startswith('- R-5 (retired):'))
        for row in ('R-6', 'R-7', 'R-8'):
            self.assertNotIn('row of', self.line(row))
        prd = self.prd()
        self.ids(BASE + RULED)
        self.assertEqual(self.prd(), prd)  # and a second run changes nothing
        self.land('replan')
        self.assertEqual([x for x in plan.check(self.root, 'origin/main') if 'R-5' in x or 'no task' in x], [])

    def test_a_whole_table_no_task_cites_is_retired_at_once_and_its_rows_stand_alone(self):
        self.wave(['R-1', 'R-2', 'R-3', 'R-4'])  # nothing cites the table
        said = self.ids(BASE + RULED)
        self.assertIn('R-5 retired', said)
        self.assertNotIn('row of', self.line('R-6'))


if __name__ == '__main__':
    unittest.main()
