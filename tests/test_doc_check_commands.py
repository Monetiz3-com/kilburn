"""The README and CONTRIBUTING each say, in one short paragraph, the command for the demo and for the fast set, how long
they take, and that the full set takes much longer and what it needs. Every command those paragraphs name exists: the
`factory` command is one the parser knows, and each `tests/` program is a file of the tests."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from commandline import parser

ROOT = Path(__file__).resolve().parent.parent
PAGES = ('README.md', 'CONTRIBUTING.md')


def paragraph(page):
    """The paragraph of `page` that gives the commands for checking the kit: the one that names `tests/fast.py` and the
    demo together."""
    found = [p for p in (ROOT / page).read_text().split('\n\n') if 'tests/fast.py' in p and 'factory.py demo' in p]
    return found


class TheCommandsThatCheckTheKitAreSaid(unittest.TestCase):
    def test_each_page_has_one_paragraph_naming_the_demo_the_fast_set_and_the_full_set(self):
        for page in PAGES:
            (text,) = paragraph(page)  # one, and no more
            said = ' '.join(text.split())
            for part in ('python3 tests/full.py', 'much longer', 'sockets', 'git', '3.9.6', 'minutes'):
                self.assertIn(part, said, page)
            self.assertIn('sockets are not allowed here', said, page)
            self.assertIn('git fetch origin main', said, '%s: the one command that fetches main' % page)
            ranges = re.findall(r'about (\w+) to (\w+) minutes', said)
            self.assertEqual(len(ranges), 1, '%s: the fast set is a range of minutes' % page)
            self.assertIn('five minutes, up to about eight on a busy machine', said, '%s: the demo' % page)
            self.assertNotRegex(said, r'about (three|seven) minutes', page)  # the shorter times were too optimistic
            self.assertLessEqual(len(said.split()), 150, '%s: one short paragraph' % page)

    def test_every_command_the_paragraphs_name_exists(self):
        tool = parser.build_parser('x', '0')
        for page in PAGES:
            for command in re.findall(r'`(python3 [^`]+)`', paragraph(page)[0]):
                words = command.split()
                path = ROOT / words[1]
                self.assertTrue(path.is_file(), '%s names %s, which is not there' % (page, command))
                if words[1] == 'scripts/factory.py':
                    tool.parse_args(words[2:])  # a command the parser does not know exits
                else:
                    self.assertEqual(path.parent.name, 'tests', command)

    def test_the_helper_the_paragraph_names_is_there(self):
        from helpers import needs_sockets, sockets_allowed

        self.assertIn('needs_sockets', (ROOT / 'CONTRIBUTING.md').read_text())
        self.assertTrue(callable(needs_sockets) and callable(sockets_allowed))


if __name__ == '__main__':
    unittest.main()
