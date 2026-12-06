"""docs/COMPARISON.md compares the kit with other projects. It must say first that the kit is in beta, has not yet
run on a real project and has no users, date its sources, give every project it describes a source link, and end with
when to use something else. Nothing here reaches the network: the links are checked by reading, not fetched."""

import re
import unittest
from pathlib import Path

TEXT = (Path(__file__).resolve().parent.parent / 'docs' / 'COMPARISON.md').read_text()


class TheComparison(unittest.TestCase):
    def test_the_first_paragraph_says_it_is_in_beta_with_no_real_run_yet_and_no_users(self):
        first = TEXT.split('\n\n')[2]  # after the title and the header line
        self.assertIn('Kilburn is in beta', first)
        self.assertIn('has not yet run on a real project and has no users', ' '.join(first.split()))
        self.assertNotIn('has not yet had a real run', TEXT)
        self.assertEqual(TEXT.count('| Maturity | Beta; not yet run on a real project, no users'), 2)
        self.assertNotIn('Agents cannot push', TEXT)
        self.assertIn('Agents may not push to `main` or merge', TEXT)

    def test_the_use_something_else_section_points_a_real_project_at_a_practice_one_first(self):
        section = TEXT.split('## When to use something else')[1].split('## Limits')[0]
        self.assertIn('start on a practice project', section)
        self.assertIn('use a mature tool', section)

    def test_the_sources_carry_the_date_they_were_read(self):
        self.assertRegex(TEXT, r'read on \*\*\d{1,2} \w+ 20\d\d\*\*')

    def test_every_project_described_has_a_source_link(self):
        projects = re.split(r'(?m)^### ', TEXT)[1:]
        self.assertGreaterEqual(len(projects), 10)
        for p in projects:
            self.assertRegex(p, r'\]\(https://', p.splitlines()[0])

    def test_it_ends_with_when_to_use_something_else(self):
        # the last section of the body; the standard's Limits and See also follow every explanation
        self.assertEqual(re.findall(r'(?m)^## (.+)$', TEXT)[-3:], ['When to use something else', 'Limits', 'See also'])


if __name__ == '__main__':
    unittest.main()
