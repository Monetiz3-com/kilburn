"""docs/DEMO.md is built only from what the two adoption walks prove: every `factory` command it names is one the parser
knows and COMMANDS.md describes, every flag it gives that command takes, every line it says the owner sees is a string
one of the walks asserts is in the output (`'text' in out`; numbers aside), and the page is linked from the README, the
index and EXISTING-PROJECTS."""

import ast
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from commandline import parser

ROOT = Path(__file__).resolve().parent.parent
DEMO = (ROOT / 'docs' / 'DEMO.md').read_text()
WALKS = ('test_the_whole_adoption.py', 'test_the_whole_adoption_large.py')
INLINE = re.compile(r'`factory ([a-z][a-z-]*(?: [^`]*)?)`')
BLOCK = re.compile(r'^```\n(.*?)^```', re.M | re.S)


def same(text):
    """`text` with its numbers and its format marks alike, to compare a line the page quotes with the walk's own."""
    return re.sub(r'\d+', 'N', text.replace('%d', 'N').replace('%s', 'N'))


def asserted():
    """What the walks assert about the output, as one text: each string a walk tests for with `in` (`'text' in out`,
    `'text %d' % n in page`), and no other string of the walks' source."""
    found = []
    for name in WALKS:
        for node in ast.walk(ast.parse((ROOT / 'tests' / name).read_text())):
            if isinstance(node, ast.Compare) and any(isinstance(op, ast.In) for op in node.ops):
                left = node.left.left if isinstance(node.left, ast.BinOp) else node.left
                if isinstance(left, ast.Constant) and isinstance(left.value, str):
                    found.append(left.value)
    return '\n'.join(same(x) for x in found)


class TheDemoIsWhatTheWalksProve(unittest.TestCase):
    def commands(self):
        found = INLINE.findall(DEMO)
        for block in BLOCK.findall(DEMO):
            found += [x[len('factory ') :] for x in block.split('\n') if x.startswith('factory ')]
        return [c.split() for c in found if c.strip()]

    def test_every_command_it_names_is_one_the_kit_has_and_describes(self):
        tool = parser.build_parser('x', '0')
        sub = next(a for a in tool._actions if getattr(a, 'choices', None))
        described = set(re.findall(r'^### `([a-z-]+)`', (ROOT / 'docs' / 'COMMANDS.md').read_text(), re.M))
        self.assertGreater(len(self.commands()), 8)
        for words in self.commands():
            self.assertIn(words[0], sub.choices, ' '.join(words))
            self.assertIn(words[0], described, ' '.join(words))

    def test_every_flag_it_gives_a_command_is_one_that_command_takes(self):
        tool = parser.build_parser('x', '0')
        sub = next(a for a in tool._actions if getattr(a, 'choices', None))
        for words in self.commands():
            takes = {o for a in sub.choices[words[0]]._actions for o in a.option_strings}
            for flag in (w for w in words[1:] if w.startswith('--')):
                self.assertIn(flag, takes, ' '.join(words))

    def test_every_line_it_says_the_owner_sees_is_a_line_a_walk_checks(self):
        lines = [x for x in DEMO.split('\n') if x.startswith('**You see:**')]
        self.assertGreaterEqual(len(lines), 8)
        said = asserted()
        for line in lines:
            for quote in re.findall(r'`([^`]+)`', line):
                self.assertIn(same(quote), said, quote)

    def test_the_page_is_linked_from_the_readme_the_index_and_the_existing_projects_page(self):
        for page, link in (
            ('README.md', '](docs/DEMO.md)'),
            ('docs/README.md', '[DEMO.md](DEMO.md)'),
            ('docs/EXISTING-PROJECTS.md', '[DEMO.md](DEMO.md)'),
        ):
            self.assertIn(link, (ROOT / page).read_text(), page)

    def test_a_paragraph_on_the_cut_scan_is_there_only_while_a_walk_marks_the_fault(self):
        """The page says what is wrong with a copy so large that the scan for what goes live is cut only while the
        large walk holds that fault as a mark (`known_fault`): a paragraph with no mark is a claim no test holds, and
        a fixed fault leaves no paragraph."""
        large = (ROOT / 'tests' / 'test_the_whole_adoption_large.py').read_text()
        marked = '@known_fault(' in large or '= known_fault(' in large
        said = 'scan for what goes live is cut' in DEMO
        self.assertEqual(
            said, marked, 'the page says the cut scan has a fault: %s; a walk marks it: %s' % (said, marked)
        )

    def test_it_says_how_long_it_takes_and_links_the_known_issues(self):
        self.assertIn('(about 45 minutes of your own work)', DEMO.split('\n')[0])
        self.assertIn('](KNOWN-ISSUES.md', DEMO)
        self.assertIn('](REAL-RUN.md)', DEMO)


if __name__ == '__main__':
    unittest.main()
