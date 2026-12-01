"""What the kit prints keeps to the words the documentation standard chose. A string the kit prints (not a docstring or
a comment) names the machine that tests and lands a change the checks machine, the one whose recorded decision counts
the owner, and the agent that built a change the builder; the words that the standard keeps for other things stay.
The words are compared without regard to capitals, so a sentence that starts with one is held too. The check reads the
Python files under `scripts/` only: the text the kit prints from a template or a skill is held by
`tests/test_w22_vocabulary_skills.py`."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# printed words (as plain text) -> what is said instead
REFUSED = {
    'always-on': 'checks machine',
    'the author says': 'the builder says',
    'one lander': 'merge job',
    'the operator': 'the owner',
    "operator's": "the owner's",
    'before a person is asked': 'before the owner is asked',
    'config problems': 'settings problems',
    '^a person: ': 'the owner:',  # at the start of a line (the core's cards say "by a person:", inside one)
}


def printed(source):
    """The string literals of one source file that are printed, not the docstrings."""
    tree = ast.parse(source)
    docs = {
        id(n.body[0].value)
        for n in ast.walk(tree)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(n.body[0].value, ast.Constant)
        and isinstance(n.body[0].value.value, str)
    }
    return [
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
    ]


def found(text, word):
    """Whether `word` is in `text` (a `^` word: at the start of any line of it), without regard to capitals."""
    text, word = text.casefold(), word.casefold()
    if word.startswith('^'):
        return any(line.startswith(word[1:]) for line in text.splitlines())
    return word in text


def refused_in(source):
    return [
        '%r says %r; say %r' % (text[:60], word, instead)
        for text in printed(source)
        for word, instead in REFUSED.items()
        if found(text, word)
    ]


class WhatTheKitPrintsUsesTheStandardsWords(unittest.TestCase):
    def test_no_printed_string_uses_a_refused_word(self):
        files = sorted((ROOT / 'scripts').rglob('*.py'))
        self.assertGreater(len(files), 100)
        for path in files:
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertEqual(refused_in(path.read_text()), [])

    def test_the_check_finds_each_refused_word_and_leaves_a_docstring_alone(
        self,
    ):  # so it is not a check that never fails
        for word in REFUSED:
            said = word[1:] if word.startswith('^') else 'so ' + word + ' here'
            self.assertTrue(refused_in('print(%r)\n' % (said,)), word)
        self.assertEqual(refused_in('"""the always-on machine"""\nx = 1\n'), [])
        self.assertEqual(refused_in('async def f():\n    """the always-on machine"""\n'), [])

    def test_a_capital_a_second_line_and_a_longer_sentence_do_not_hide_a_refused_word(self):
        for said in ('The Always-on machine is off', 'config problems: x', 'Config problems: x', 'done\na person: me'):
            self.assertTrue(refused_in('print(%r)\n' % (said,)), said)
        self.assertTrue(refused_in('print("The operator sets it")\n'))
        self.assertEqual(refused_in('print("Released by a person: 3 more")\n'), [])


if __name__ == '__main__':
    unittest.main()
