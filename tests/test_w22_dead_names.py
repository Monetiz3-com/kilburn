"""A name nobody reads is not kept: a key of the table of card kinds that no code looks up, a function no one calls.
Each case names what was found dead and holds that it stays gone."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401

from sfk import flow, gates, tasks

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'


def code():
    return {p: p.read_text() for p in sorted(SCRIPTS.glob('**/*.py'))}


class NothingIsKeptThatNoOneReads(unittest.TestCase):
    def test_every_key_of_a_card_kind_is_looked_up_somewhere(self):
        texts = '\n'.join(code().values())
        for key in {k for row in flow.KINDS.values() for k in row}:
            with self.subTest(key=key):
                self.assertRegex(texts, r"""\.get\(\s*['"]%s['"]|\[\s*['"]%s['"]\s*\]""" % (key, key))

    def test_the_task_id_pattern_is_only_the_default_one(self):
        self.assertFalse(hasattr(tasks, 'use_id_pattern'))  # the setting covers requirement ids: plan.use_id_pattern

    def test_the_names_that_had_no_reader_are_gone(self):
        self.assertFalse(hasattr(gates, 'prove_profile'))
        texts = '\n'.join(code().values())
        for name in ('LEFT_OUT', 'GIT_LOCATION'):
            with self.subTest(name=name):
                self.assertIsNone(re.search(r'\b%s\b' % name, texts))
        self.assertIsNone(re.search(r'^def units\(', texts, re.M))


if __name__ == '__main__':
    unittest.main()
