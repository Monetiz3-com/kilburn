"""The product's name and tagline are said the same way in every reader-facing document, and no document boasts.

`docs/POSITIONING.md` is the one source: its line 3 is the header line, a quote under the title of the form
`> **<name>**: <tagline>`. Each document in `DOCUMENTS` carries that exact line as its line 3 (the title, a blank
line, then the quote), so one replace changes the name everywhere. A writer who puts the line under a page's title
adds the page to `DOCUMENTS` in the same change.

No listed document uses a superlative ("best", "world-class", "revolutionary", "unmatched") outside quoted text: a
claim's strength comes from its specifics."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = 'docs/POSITIONING.md'
DOCUMENTS = [
    SOURCE,
    'docs/README.md',
    'docs/COMMANDS.md',
    'docs/SETTINGS.md',
    'docs/FORMATS.md',
    'docs/MODULES.md',
    'docs/SKILLS.md',
    'docs/ARCHITECTURE.md',
    'docs/PACKS.md',
    'README.md',
    'CONTRIBUTING.md',
    'docs/program/PRD.md',
    'docs/QUICKSTART.md',
    'docs/FIRST_HOUR.md',
    'docs/INSTALL.md',
    'docs/FAQ.md',
    'docs/EXISTING-PROJECTS.md',
    'docs/LARGE-PROJECTS.md',
    'docs/FAULTS.md',
    'docs/COMPARISON.md',
    'docs/RUNNER.md',
    'docs/MACHINE.md',
    'docs/HOW-IT-WORKS.md',
    'docs/FLOW.md',
    'docs/WHY_IT_WORKS.md',
    'THREAT_MODEL.md',
]
SUPERLATIVES = re.compile(r'\b(?:best|world-class|revolutionary|unmatched)\b', re.I)


def header():
    return (ROOT / SOURCE).read_text().splitlines()[2]


def name_and_tagline():
    m = re.fullmatch(r'> \*\*([A-Z][A-Za-z]+)\*\*: (.+\.)', header())
    if not m:
        raise AssertionError('line 3 of %s is not "> **<name>**: <tagline>."' % SOURCE)
    return m.group(1), m.group(2)


def problems(text, line):
    """What is wrong with one document's opening: empty when its line 3 is the header line under a title."""
    lines = text.splitlines()
    found = []
    if not lines or not lines[0].startswith('# '):
        found.append('line 1 is not a title')
    if len(lines) < 3 or lines[1] != '' or lines[2] != line:
        found.append('line 3 is not the header line of %s' % SOURCE)
    return found


def unquoted(text):
    """The text with code, links' targets and quoted words taken out: what the document says in its own voice."""
    text = re.sub(r'```.*?```', ' ', text, flags=re.S)
    text = re.sub(r'`[^`\n]*`', ' ', text)
    text = re.sub(r'\]\([^)]*\)', ']', text)
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'"[^"\n]*"|“[^”\n]*”', ' ', text)
    return text


class TheNameAndTheTagline(unittest.TestCase):
    def test_the_source_states_the_name_and_the_tagline_once_in_its_header_line(self):
        name, tagline = name_and_tagline()
        text = (ROOT / SOURCE).read_text()
        self.assertIn('**%s**' % tagline, text)
        for rel in DOCUMENTS:  # one replace changes the name only when no line break splits it
            body = (ROOT / rel).read_text()
            for i in range(1, len(name)):
                self.assertIsNone(re.search(r'\b%s-?\n\s*%s' % (name[:i], name[i:]), body), rel)

    def test_every_listed_document_carries_the_header_line_under_its_title(self):
        line = header()
        for rel in DOCUMENTS:
            self.assertEqual(problems((ROOT / rel).read_text(), line), [], rel)

    def test_a_document_without_the_line_or_with_another_wording_is_refused(self):
        line = header()
        good = '# A page\n\n%s\n\nText.\n' % line
        self.assertEqual(problems(good, line), [])
        self.assertTrue(problems('# A page\n\nText.\n', line))
        self.assertTrue(problems(good.replace(line, line[:-1] + ', now.'), line))  # another wording
        self.assertTrue(problems('A page\n\n%s\n' % line, line))


class NoSuperlatives(unittest.TestCase):
    def test_no_listed_document_boasts_outside_quoted_text(self):
        for rel in DOCUMENTS:
            self.assertEqual(SUPERLATIVES.findall(unquoted((ROOT / rel).read_text())), [], rel)

    def test_a_boast_is_found_and_a_quoted_title_is_not(self):
        self.assertTrue(SUPERLATIVES.findall(unquoted('The best factory there is.')))
        self.assertFalse(SUPERLATIVES.findall(unquoted('See [Codex "best practices"](https://x.org/best-practices).')))


if __name__ == '__main__':
    unittest.main()
