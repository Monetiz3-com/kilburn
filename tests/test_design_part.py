"""A contract's design part: the section `Design` lists, one name per line, what a task changes, adds, follows, which
data changes shape and where its tests live. `tasks.design_names` is what the map's check of the names reads."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import tasks
from sfk.common import DEFAULTS, kind_problems

KIT = Path(__file__).resolve().parent.parent
CONTRACT = """# Task

## Design

### Changes
- `src/billing/Invoice.scala::Invoice`
- src/billing/Totals.py

### Adds
- none

### Follows
* src/billing/Receipt.scala::Receipt.total

## Not building
- later things that are not names
"""


class DesignNames(unittest.TestCase):
    def test_the_names_are_the_text_after_the_dash_with_no_backticks(self):
        self.assertEqual(
            tasks.design_names(CONTRACT),
            {
                'Changes': ['src/billing/Invoice.scala::Invoice', 'src/billing/Totals.py'],
                'Adds': [],
                'Follows': ['src/billing/Receipt.scala::Receipt.total'],
            },
        )

    def test_headings_of_another_section_are_not_design_parts(self):
        self.assertEqual(tasks.design_names('## Tests\n- a b c\n\n### Changes\n- x.py\n'), {})
        self.assertEqual(tasks.design_names('# T\n\nplain\n'), {})

    def test_the_design_section_ends_at_the_next_heading_of_its_depth(self):
        text = '## Design\n### Changes\n- a.py\n## Other\n### Follows\n- b.py\n'
        self.assertEqual(tasks.design_names(text), {'Changes': ['a.py']})


class DesignProblems(unittest.TestCase):
    def test_a_well_formed_part_has_no_problem_and_an_absent_one_is_fine_when_nothing_exists_yet(self):
        self.assertEqual(tasks.design_problems(CONTRACT), [])
        self.assertEqual(tasks.design_problems('# T\n\nplain\n'), [])

    def test_a_line_that_is_not_one_name_is_a_problem(self):
        bad = tasks.design_problems('## Design\n### Changes\n- src/a.py and src/b.py\n')
        self.assertEqual(len(bad), 1)
        self.assertIn('one name per line', bad[0])

    def test_anything_in_the_design_section_that_is_not_one_of_the_lists_is_a_problem(self):
        prose = 'Rewrite the session layer too. ' * 80
        for text in (
            '## Design\n' + prose + '\n### Changes\n- a.py\n',
            '## Design\n### Changes\n- a.py\n#### Why\n' + prose + '\n',
            '## Design\n### Notes\n- a.py\n',
        ):
            found = tasks.design_problems(text)
            self.assertEqual(len(found), 1, text[:40])
            self.assertIn('holds only the lists', found[0])

    def test_one_name_of_five_thousand_characters_is_not_a_name(self):
        found = tasks.design_problems('## Design\n### Changes\n- src/%s.py\n' % ('x' * 5000))
        self.assertEqual(len(found), 1)
        self.assertIn('one name per line', found[0])

    def test_a_heading_inside_a_code_fence_is_text_not_a_heading(self):
        text = '## Design\n### Changes\n- a.py\n```\n# a shell comment\n```\n'
        self.assertEqual(tasks.design_names(text), {'Changes': ['a.py']})

    def test_a_list_and_the_whole_part_are_limited(self):
        many = '## Design\n' + ''.join(
            '### %s\n%s' % (part, ''.join('- f%d.py\n' % i for i in range(9)))
            for part in ('Changes', 'Adds', 'Follows', 'Data', 'Tests')
        )
        self.assertIn('the design part holds 45 names, at most 40', tasks.design_problems(many, True, 10))
        self.assertIn('holds 9 names, at most 5', tasks.design_problems(many, True, 5)[0])

    def test_a_task_that_changes_existing_files_needs_all_five_lists_and_off_looks_at_nothing(self):
        self.assertEqual(len(tasks.design_problems('# T\n', True, 10, True)), 1)
        self.assertEqual(len(tasks.design_problems('## Design\n### Changes\n- a.py\n', True, 10, True)), 4)
        self.assertEqual(tasks.design_problems('## Design\n### Changes\nprose\n', False, 10, True), [])

    def test_the_settings_and_the_page_agree(self):
        self.assertEqual((DEFAULTS['spec_design'], DEFAULTS['design_lines']), ('on', 10))
        self.assertTrue(kind_problems(dict(DEFAULTS, spec_design='check')))
        formats = (KIT / 'docs' / 'FORMATS.md').read_text()
        for part in tasks.DESIGN_PARTS:
            self.assertIn('**%s**' % part, formats)
        settings = (KIT / 'docs' / 'SETTINGS.md').read_text()
        self.assertIn('| `spec_design` |', settings)
        self.assertIn('| `design_lines` |', settings)


if __name__ == '__main__':
    unittest.main()
