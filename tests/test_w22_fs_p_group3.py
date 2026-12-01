"""The tool the chat says it is is asked and kept as chat_family, doctor says when the settings lack it and what a chat
reported the owner agreed to, and the owner's "no" to reaching a cloud is typed and recorded only after the yes."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import family, precheck
from freshstart import chatside
from onboarding import setup
from test_chat_words_in_setup import FILE, Setup

from fake import CFG
from sfk import answers as typed
from sfk import setupstops
from sfk.common import FactoryError


class TheChatsTool(Setup):
    def test_the_tool_is_asked_and_the_settings_hold_it_as_chat_family(self):
        self.by_hand([('Which tool is this chat', 'Codex'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['chat_family'], 'codex')
        self.assertTrue([q for q in self.asked if q.startswith('Which tool is this chat')])
        self.assertIn('every plan check is then refused until you answer', chatside.TOOL)

    def test_a_tool_the_answers_file_carries_is_kept_and_a_blank_writes_nothing(self):
        from onboarding import wizard

        two = dict(
            builder_model='gpt', reviewer_model='claude'
        )  # a chat that is Claude Code has Codex build, so its plan is checked
        wizard.run(self.root, out=self.lines.append, answers=dict(FILE, tool='Claude Code', write='y', **two), env={})
        self.assertEqual(self.written()['chat_family'], 'claude')
        self.setUp()
        self.by_hand([('Write it', 'y'), ('Send the', 'n')])
        self.assertNotIn('chat_family', self.written())  # nothing was said: nothing is made up, not even an empty word

    def test_something_that_is_neither_is_asked_again(self):
        with self.assertRaises(FactoryError):
            self.by_hand([('Which tool is this chat', 'a robot'), ('Write it', 'y')])
        self.assertIn('say claude or codex, or Enter', self.said())


class DoctorSaysWhatIsMissingAndWhatTheChatReported(unittest.TestCase):
    def doctor(self, cfg, root):
        lines = []
        with mock.patch.dict(os.environ, {'HOME': tempfile.mkdtemp()}):
            setup.doctor(cfg, out=lines.append, root=root)
        return lines

    def test_a_settings_file_without_the_tool_is_a_problem_with_the_remedy_that_is_true(self):
        lines = self.doctor(copy.deepcopy(CFG), Path(tempfile.mkdtemp()))
        said = [x for x in lines if 'do not say which tool this chat is' in x]
        self.assertEqual(len(said), 1, lines)
        self.assertIn('answer the question about the tool', said[0])
        remedy = family.missing(
            {}
        )  # what the kit's own sentence tells an owner to do is true: precheck records nothing
        self.assertIn('answer the set-up question', remedy)
        self.assertIn('records nothing', remedy)
        ok = self.doctor(dict(CFG, chat_family='claude'), Path(tempfile.mkdtemp()))
        self.assertEqual([x for x in ok if 'which tool this chat is' in x], [])

    def test_what_a_chat_reported_is_shown_under_its_own_words(self):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        self.assertEqual(
            precheck.record_reported(root, ['.claude/settings.json in your home folder']), 'kept'
        )  # a name the kit lists
        lines = self.doctor(dict(CFG, chat_family='claude'), root)
        self.assertTrue(
            [x for x in lines if 'reported by the chat, not checked by the kit: reported by the chat on' in x], lines
        )
        self.assertEqual(family.missing(dict(CFG, chat_family='claude')), '')


class TheCloudQuestion(Setup):
    def records(self):
        return self.root.parent / '.factory-records' / 'widgets' / 'approvals'

    def test_a_typed_no_is_recorded_only_after_the_yes_and_a_no_to_writing_records_nothing(self):
        with mock.patch('sfk.common.owner_asks'):
            self.by_hand([('reach a cloud', 'no'), ('Write it', 'n')])
            self.assertFalse(self.records().exists() and list(self.records().iterdir()))
            self.setUp()
            self.by_hand([('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        cfg = self.written()
        self.assertEqual(cfg['destructive_reach'], 'no')
        self.assertTrue(
            setupstops.recorded(
                cfg, self.root, typed.REACH_ITEM, __import__('freshstart').deploysigns.digest(self.root, cfg)
            )
        )

    def test_a_no_without_the_typed_words_is_kept_as_not_sure_and_said(self):
        with mock.patch('sfk.common.owner_asks', side_effect=FactoryError('type it yourself')):
            with self.assertRaises(FactoryError) as stop:  # kept as not sure: the second tool is not guarded, so a stop
                self.by_hand([('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('No tool may run these jobs', str(stop.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertIn('I keep your answer as "not sure"', self.said())

    def test_a_no_that_came_from_a_file_is_kept_as_not_sure_and_said(self):
        from onboarding import wizard

        with self.assertRaises(FactoryError) as stop:  # a file's no is not sure: the second tool is not guarded
            wizard.run(self.root, out=self.lines.append, answers=dict(FILE, destructive_reach='no', write='y'), env={})
        self.assertIn('No tool may run these jobs', str(stop.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertIn(chatside.FROM_FILE, self.said())

    def test_a_blank_or_a_yes_is_kept_as_it_is(self):
        with self.assertRaises(FactoryError) as stop:  # a yes keeps the unguarded second tool from running: a stop
            self.by_hand([('reach a cloud', 'yes'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('No tool may run these jobs', str(stop.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())


if __name__ == '__main__':
    unittest.main()
