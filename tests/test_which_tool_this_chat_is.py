"""Which tool this chat is, through the real set-up: the words of the question are true whether two families are
required or one is allowed, the answer reaches the written settings, a value the settings do not allow is refused and
nothing is kept, and only the exact words are taken (case folded the same way for the `tool` and `chat_family` keys)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import family
from freshstart import chatside
from onboarding import wizard
from test_chat_words_in_setup import FILE, Setup

from sfk import setupstops
from sfk.common import FactoryError


class TheWordsOfTheQuestion(unittest.TestCase):
    def test_they_say_what_follows_when_two_families_are_required_and_that_nothing_does_when_one_is_allowed(self):
        self.assertIn('every plan check is then refused until you answer', chatside.TOOL)
        self.assertIn('when one family is allowed, nothing is refused for it', chatside.TOOL)

    def test_what_they_say_is_what_the_core_does(self):
        self.assertIn('is not known', setupstops.family_check('', 'claude', allowed=False))  # two required: refused
        self.assertIsNone(setupstops.family_check('', 'claude', allowed=True))  # one allowed: nothing refused


class TheAnswerIsKept(Setup):
    def test_the_answer_typed_at_the_terminal_is_in_the_written_settings(self):
        self.by_hand([('Which tool is this chat', 'Codex'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['chat_family'], 'codex')

    def test_the_tool_key_and_the_chat_family_key_are_folded_the_same_way(self):
        for key in ('tool', 'chat_family'):
            for word, kept in (('CLAUDE', 'claude'), (' Codex ', 'codex')):
                with self.subTest(key=key, word=word):
                    self.setUp()
                    other = (
                        dict(builder_model='gpt', reviewer_model='claude') if kept == 'claude' else {}
                    )  # two families
                    wizard.run(
                        self.root, out=self.lines.append, answers=dict(FILE, write='y', **other, **{key: word}), env={}
                    )
                    self.assertEqual(self.written()['chat_family'], kept)

    def test_a_value_the_settings_do_not_allow_is_refused_and_nothing_is_kept(self):
        wizard.run(self.root, out=self.lines.append, answers=dict(FILE, write='y', chat_family='gemini'), env={})
        self.assertIn("chat_family must be empty or 'claude' or 'codex', not 'gemini'", self.said())
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_words_that_are_not_exactly_a_tool_are_refused_with_the_one_sentence(self):
        for word in ('claudex', 'gptx', 'I am not claude', 'claude or codex', 'codexx'):
            with self.subTest(word):
                self.setUp()
                with self.assertRaises(FactoryError):
                    self.by_hand([('Which tool is this chat', word), ('Write it', 'y')])
                self.assertIn('say claude or codex, or Enter', self.said())
                self.assertFalse((self.root / '.factory' / 'config.json').exists())
        for word in ('Claude Code', 'I am Codex.', 'CLAUDE'):
            self.assertTrue(family.parse(word), word)


class TheNamesOfModels(unittest.TestCase):
    def test_a_model_name_is_a_tool_by_its_whole_first_word_only(self):
        for name, tool in (('claude-3', 'claude'), ('GPT-5', 'codex'), ('openai', 'codex'), ('claude', 'claude')):
            self.assertEqual(setupstops.tool_of(name), tool, name)
        for name in ('claudex', 'gptx', 'codexx', 'openaix'):
            self.assertEqual(setupstops.tool_of(name), '', name)


if __name__ == '__main__':
    unittest.main()
