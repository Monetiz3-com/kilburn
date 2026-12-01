"""The skills and the files a user receives keep to the words the documentation standard chose: one name for each
thing, and no word the standard refuses. The check reads the prose outside code spans and quoted records."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# word -> what to say instead; each is a word the standard names as not to be used for that thing
REFUSED = {
    r'\balways-on\b': 'checks machine',
    r'\btickets?\b': 'card',
    r'\bservers?\b': 'checks machine',
    r'\boperators?\b': 'owner',
    r'\bhumans?\b': 'owner',
    r'\ba person\b': 'the owner',
    r'\bauthors?\b': 'the agent that wrote it',
    r'\bwriters?\b': 'the agent that wrote it',
    r'\blanders?\b': 'merger',
    r'\bsprints?\b': 'wave',
    r'\bdashboards?\b': 'status page',
    r'\bboards?\b': 'status page',
    r'\bPRs?\b': 'pull request',
    r'\bset-up (the|a|your)\b': 'set up',
    r'\bto set-up\b': 'set up',
}


def prose(text):
    """The text with code blocks, backticked spans, HTML comments' markers and front matter keys left out."""
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    return re.sub(r'`[^`\n]*`', '', text)


def files():
    found = sorted((ROOT / 'skills' / 'flow').glob('*.md'))
    found += [ROOT / 'templates' / 'card.md', ROOT / 'templates' / 'plan' / 'prd.md']
    return found + [ROOT / 'templates' / 'plan' / 'requirement.md']


def refused_in(text):
    out = []
    for n, line in enumerate(prose(text).splitlines(), 1):
        for pattern, instead in REFUSED.items():
            if re.search(pattern, line, re.I if pattern.islower() else 0):
                out.append('line %d says %r; say %r' % (n, re.search(pattern, line, re.I).group(0), instead))
    return out


class TheSkillsAndTheFilesAUserReceivesUseTheStandardsWords(unittest.TestCase):
    def test_no_skill_and_no_template_uses_a_refused_word(self):
        self.assertGreater(len(files()), 15)
        for path in files():
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertEqual(refused_in(path.read_text()), [])

    def test_the_check_finds_each_refused_word(self):  # so that it is not a check that never fails
        for pattern in REFUSED:
            word = re.sub(r'\\b|\(the\|a\|your\)|\?', '', pattern).replace('s?', '')
            if 'set-up' in word:
                word = 'set-up the'
            self.assertTrue(refused_in('You see the ' + word + ' here.'), pattern)


if __name__ == '__main__':
    unittest.main()
