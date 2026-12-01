"""A functional specification has a home: kept as given under docs/plan/functional/, its requirements given their ids
by `factory plan ids`, and a changed document marks exactly the requirements that changed, which the change path
(`factory change impact`) then follows to tasks. Through the command line and the plan check, on real repositories."""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from planning import requirement_ids as planning_ids
from test_change_path import Repo
from test_w17_limits import project_with, run

from repo_helpers import commit_all, git_, write
from sfk import functional, plan

SPEC = """# Invoicing

## Totals

- The invoice shows the total with tax.
- A credit note reduces the total.

The customer may pay in two parts.

## Reminders
1. A reminder is sent after 14 days.
"""
DIR = Path(functional.DIR)


def lines_of(root, fragment):
    return [x for x in (Path(root) / plan.PRD).read_text().splitlines() if fragment in x]


class Ids(unittest.TestCase):
    def setUp(self):
        self.root = project_with({})
        self.spec = Path(self.root) / 'given' / 'invoicing.md'
        self.spec.parent.mkdir()
        self.spec.write_text(SPEC)

    def ids(self):
        return run(self.root, 'plan', 'ids', str(self.spec))

    def test_the_document_is_kept_as_given_and_each_unit_gets_an_id_and_a_prd_line(self):
        code, said = self.ids()
        self.assertEqual(code, 0, said)
        self.assertEqual((Path(self.root) / DIR / 'invoicing.md').read_bytes(), SPEC.encode())
        self.assertEqual(said.count(' new'), 4, said)
        found = lines_of(self.root, 'spec: docs/plan/functional/invoicing.md')
        self.assertEqual(len(found), 4)
        self.assertIn(
            'R-3: The invoice shows the total with tax. '
            '(spec: docs/plan/functional/invoicing.md > Invoicing > Totals #1)',
            found[0],
        )
        self.assertTrue(found[3].startswith('- R-6: A reminder is sent after 14 days.'))  # a list item and a paragraph

    def test_a_second_run_changes_nothing_and_says_nothing_is_new(self):
        self.ids()
        before = [
            (p, p.read_bytes()) for p in sorted(Path(self.root).rglob('*')) if p.is_file() and '.git' not in p.parts
        ]
        code, said = self.ids()
        self.assertEqual(code, 0)
        self.assertNotIn(' new', said)
        self.assertNotIn('changed', said)
        self.assertEqual(before, [(p, p.read_bytes()) for p, _ in before])

    def test_an_edited_unit_keeps_its_id_and_is_marked_changed_and_no_other_is(self):
        self.ids()
        self.spec.write_text(SPEC.replace('after 14 days', 'after 21 days'))
        said = self.ids()[1]
        self.assertIn('R-6 changed', said)
        self.assertEqual(said.count('changed'), 1, said)
        self.assertEqual(len(lines_of(self.root, 'R-6:')), 1)
        self.assertIn('after 21 days', lines_of(self.root, 'R-6:')[0])

    def test_an_inserted_unit_is_new_and_moves_no_other_id(self):
        self.ids()
        self.spec.write_text(SPEC.replace('- A credit note', '- A new first line.\n- A credit note'))
        said = self.ids()[1]
        self.assertIn('R-7 new', said)
        self.assertNotIn('changed', said)
        self.assertIn('R-4: A credit note reduces the total.', lines_of(self.root, 'R-4:')[0])

    def test_a_removed_unit_is_retired_not_deleted_and_its_id_is_never_given_again(self):
        self.ids()
        self.spec.write_text(SPEC.replace('The customer may pay in two parts.\n', ''))
        said = self.ids()[1]
        self.assertIn('R-5 retired', said)
        self.assertIn('R-5 (retired): The customer may pay in two parts.', lines_of(self.root, 'R-5')[0])
        self.spec.write_text(SPEC.replace('The customer may pay in two parts.', 'Something quite different.'))
        self.assertIn('R-7 new', self.ids()[1])  # the same place, new words after a retirement: a new id

    def test_the_plan_check_refuses_a_document_whose_ids_were_not_made_after_its_last_change(self):
        self.ids()
        stored = Path(self.root) / DIR / 'invoicing.md'
        stored.write_text(SPEC + '\n- Late addition.\n')
        said = run(self.root, 'plan', 'check')[1]
        self.assertIn('run `factory plan ids docs/plan/functional/invoicing.md`', said)
        self.ids_for(stored)
        self.assertNotIn('requirement ids were made', run(self.root, 'plan', 'check')[1])

    def ids_for(self, path):
        self.assertEqual(run(self.root, 'plan', 'ids', str(path))[0], 0)

    def test_a_plan_without_a_requirements_section_is_refused_before_anything_is_printed_or_stored(self):
        prd = Path(self.root) / plan.PRD
        prd.write_text(
            prd.read_text()
            .replace('<!-- factory-requirements:begin -->', '')
            .replace('<!-- factory-requirements:end -->', '')
        )
        code, said = self.ids()
        self.assertNotEqual(code, 0)
        self.assertNotIn(' new', said)
        self.assertIn('keeps its master requirements document', said)
        self.assertFalse((Path(self.root) / DIR).exists())  # not even the copy of the document

    def test_without_a_document_to_read_it_says_what_to_give(self):
        code, said = run(self.root, 'plan', 'ids')
        self.assertNotEqual(code, 0)
        self.assertIn('functional specification', said)


class TheChangePathFollowsAChangedDocument(Repo):
    def test_one_changed_unit_lists_exactly_the_tasks_that_serve_its_requirement(self):
        doc = (
            '# Export\n\n- A user can export a report as CSV.\n'
            '- An export of 10,000 rows finishes in 5 seconds.\n- An export keeps the column order.\n'
        )
        empty = tp.PRD.replace(
            '- R-1: a user can export a report as CSV\n- R-2: an export of 10,000 rows finishes in 5 seconds\n', ''
        )
        self.repo(**{plan.PRD: empty, 'docs/plan/wave-1.json': json.dumps({'wave': 1, 'requirements': []})})
        stored = self.root / functional.DIR / 'export.md'
        stored.parent.mkdir(parents=True, exist_ok=True)
        stored.write_text(doc)
        planning_ids.make_ids(self.root, str(stored), out=lambda x: None)
        wave = tp.wave(
            [tp.task('A', ['R-1']), tp.task('B', ['R-2']), tp.task('C', ['R-3'])], reqs=('R-1', 'R-2', 'R-3')
        )
        write(self.root, {'docs/plan/wave-1.json': wave})
        commit_all(self.root, 'the document, its ids and the tasks')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        stored.write_text(doc.replace('5 seconds', '3 seconds'))
        said = []
        planning_ids.make_ids(self.root, str(stored), out=said.append)
        self.assertEqual(said[0], 'R-2 changed')
        lines = plan.impact(self.root, dict(self.cfg, project='new'), None, out=lambda x: None)
        self.assertEqual(lines[0], 'R-2 changed')
        self.assertIn('task wave-1/B', lines[1])
        self.assertEqual(len(lines), 2)  # R-1 and R-3 did not change: their tasks are not listed


if __name__ == '__main__':
    unittest.main()
