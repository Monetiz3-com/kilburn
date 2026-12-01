"""docs/FAULTS.md names, for each fault, the test that fails if its mechanism is removed. Those names are claims: every
test it names must exist where it says, and every fault in the table must have its section with all four parts."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAULTS = ROOT / 'docs' / 'FAULTS.md'


def defined():
    """{test file: set of test names it defines}, read as text: nothing is imported or run."""
    found = {}
    for p in (ROOT / 'tests').glob('test_*.py'):
        found[p.name] = set(re.findall(r'^\s*def (test_\w+)\(', p.read_text(), re.M))
    return found


class TheFaultsPage(unittest.TestCase):
    def setUp(self):
        self.text = FAULTS.read_text()
        self.tests = defined()

    def test_every_test_it_names_with_its_file_exists_in_that_file(self):
        named = re.findall(r'`tests/(test_\w+\.py)::(test_\w+)`', self.text)
        self.assertGreater(len(named), 50)
        missing = ['%s::%s' % (f, n) for f, n in named if n not in self.tests.get(f, set())]
        self.assertEqual(missing, [])

    def test_every_test_the_large_projects_page_names_exists(self):
        text = (ROOT / 'docs' / 'LARGE-PROJECTS.md').read_text()
        names = re.findall(r'`(test_\w+)`', text)
        self.assertTrue(names)
        every = set().union(*self.tests.values())
        self.assertEqual([n for n in names if n not in every], [])

    def test_every_test_the_table_names_exists_somewhere(self):
        table = self.text.split('## The list')[1].split('\n## ')[0]
        names = re.findall(r'`(test_\w+)`', table)
        self.assertTrue(names)
        every = set().union(*self.tests.values())
        self.assertEqual([n for n in names if n not in every], [])

    def test_each_fault_in_the_table_has_a_section_with_its_four_parts(self):
        rows = re.findall(r'^\| (\d+) \| ', self.text, re.M)
        sections = re.split(r'^## (?=\d+\. )', self.text, flags=re.M)[1:]
        self.assertGreaterEqual(len(rows), 15)
        self.assertEqual([s.split('.')[0] for s in sections], rows)
        for s in sections:
            for part in ('**Fault.**', '**Mechanism.**', '**Proof.**', '**Not stopped.**'):
                self.assertIn(part, s, s.splitlines()[0])
            self.assertRegex(s.split('**Proof.**')[1], r'`tests/test_\w+\.py::test_\w+`', s.splitlines()[0])


if __name__ == '__main__':
    unittest.main()
