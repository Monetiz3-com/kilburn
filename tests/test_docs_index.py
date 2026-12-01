"""docs/README.md is the index of the documents: every top-level page of docs/ is in its table, every row's file exists,
and each row says who reads it in the words the page defines."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
TEXT = (DOCS / 'README.md').read_text()
READERS = {'owner', 'engineer', 'maintainer'}
ROW = re.compile(r'^\| \[([^\]]+)\]\(([^)]+)\) \| (.+?) \| ([a-z, ]+) \|$', re.M)
GROUPS = ['Start here', 'How it works', 'Guides', 'Reference', 'Safety and limits', 'The project']


class TheIndex(unittest.TestCase):
    def rows(self):
        return ROW.findall(TEXT)

    def test_every_page_is_in_the_table_exactly_once_and_every_row_is_a_page(self):
        listed = [target for _, target, _, _ in self.rows()]
        pages = sorted(p.name for p in DOCS.glob('*.md') if p.name != 'README.md')
        self.assertEqual(sorted(listed), pages)
        for name, target, _, _ in self.rows():
            self.assertEqual(name, target)
            self.assertTrue((DOCS / target).is_file(), target)

    def test_each_row_says_what_the_page_is_for_and_who_reads_it(self):
        for name, _, what, who in self.rows():
            self.assertGreater(len(what), 20, name)
            self.assertTrue(what.endswith('.'), name)
            self.assertTrue(set(x.strip() for x in who.split(',')) <= READERS, '%s: %s' % (name, who))

    def test_the_groups_are_these_in_this_order(self):
        found = re.findall(r'^\| \*\*(.+?)\*\* \| \| \|$', TEXT, re.M)
        self.assertEqual(found, GROUPS)

    def test_the_readers_the_page_names_are_the_three_it_defines(self):
        for word in READERS:
            self.assertIn('**%s**' % word, TEXT.split('| Document')[0])


if __name__ == '__main__':
    unittest.main()
