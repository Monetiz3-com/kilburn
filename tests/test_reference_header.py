"""The four reference pages open the same way: a title, three lines (what the page is, who it is for, how to find a
thing in it), then a contents by group that names every group of the page, and in COMMANDS every command."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_commands_doc import commands

ROOT = Path(__file__).resolve().parent.parent
PAGES = ['COMMANDS', 'SETTINGS', 'FORMATS', 'MODULES']
LABELS = ['**What this page is.**', '**Who it is for.**', '**How to find a thing.**']


def anchor(heading):
    return re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-')


def headings(text):
    out, fenced = [], False
    for line in text.splitlines():
        if line.startswith('```'):
            fenced = not fenced
        m = None if fenced else re.match(r'## (.+)$', line)
        if m:
            out.append(m[1])
    return out


def contents(text):
    return text.split('\n## Contents\n', 1)[1].split('\n## ', 1)[0]


class TheCommonHeader(unittest.TestCase):
    def text(self, name):
        return (ROOT / 'docs' / (name + '.md')).read_text()

    def test_each_page_opens_with_its_title_the_three_lines_and_the_contents_in_that_order(self):
        for name in PAGES:
            lines = [x for x in self.text(name).split('\n') if x.strip()]
            self.assertTrue(lines[0].startswith('# '), name)
            self.assertTrue(lines[1].startswith('> **Kilburn**: '), name)  # the product's line, under the title
            for want, line in zip(LABELS, lines[2:5]):
                self.assertTrue(line.startswith(want), '%s: %s' % (name, want))
                self.assertGreater(len(line), len(want) + 20, '%s: %s says nothing' % (name, want))
            self.assertEqual(lines[5], '## Contents', name)

    def test_the_contents_names_every_group_of_the_page_once_and_each_link_goes_to_it(self):
        for name in PAGES:
            text = self.text(name)
            groups = [h for h in headings(text) if h != 'Contents']
            body = contents(text)
            links = re.findall(r'^- \[(.+?)\]\(#([^)]+)\)', body, re.M)
            if name != 'COMMANDS':
                self.assertEqual([t for t, _ in links], groups, name)
            for _, target in links:
                self.assertIn(target, [anchor(h) for h in groups], '%s: %s goes nowhere' % (name, target))

    def test_the_commands_contents_lists_every_command_exactly_once_under_its_group(self):
        text = self.text('COMMANDS')
        listed = re.findall(r'`([\w-]+)`', contents(text).split('\n## ', 1)[0])
        self.assertEqual(sorted(listed), sorted(commands()))
        self.assertEqual(len(listed), len(set(listed)))
        order = [m for m in re.findall(r'^### `([\w-]+)`', text, re.M)]
        self.assertEqual(listed, order)  # the contents lists them in the order the page has them


if __name__ == '__main__':
    unittest.main()
