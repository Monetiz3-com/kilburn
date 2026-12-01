"""The kit asks the chat which tool it is and records the answer as stated; the sentence of who writes and who judges
is true for the tool that drives (one family on both sides says so and never claims neither judges its own work); each
tool gets its own steps; the first screen says the chat is not guarded. Through the real command and the pages."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import family

from helpers import precheck_online

ROOT = Path(__file__).resolve().parent.parent
FALSE = 'neither judges its own work'


def precheck(*args):
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run(
            precheck_online(*args),
            env=dict(os.environ, HOME=t),
            cwd=t,
            capture_output=True,
            text=True,
            check=False,
        )
    return r.returncode, r.stdout + r.stderr


class Stated(unittest.TestCase):
    def test_the_answer_is_recorded_as_stated_never_measured(self):
        a = {}
        self.assertEqual(family.record(a, 'I am Codex'), 'codex')
        self.assertEqual(a, {'chat_family': 'codex', 'chat_family_by': 'stated'})

    def test_an_answer_naming_neither_or_both_records_nothing(self):
        for word in ('', 'a chat', 'Claude Code and Codex'):
            a = {}
            self.assertIsNone(family.record(a, word))
            self.assertEqual(a, {})

    def test_the_command_prints_the_stated_tool_and_its_own_steps(self):
        _, claude = precheck('--tool', 'claude')
        _, codex = precheck('--tool', 'codex')
        self.assertIn('chat: Claude Code (stated by the chat, not measured)', claude)
        self.assertIn('so the new skills load', claude)
        self.assertNotIn('sandbox', claude)
        self.assertIn('chat: Codex (stated by the chat, not measured)', codex)
        self.assertIn('sandbox', codex)
        self.assertIn('not yet shown on a real run', codex)
        self.assertIn('never choose "always allow" for `gh`, `git push` or the kit\'s own command', codex)
        self.assertNotIn('so the new skills load', codex)

    def test_every_answer_says_the_chat_is_not_guarded(self):
        for args in (['--tool', 'codex'], ['--tool', 'claude'], []):
            self.assertIn('not guarded and its words are not an approval', precheck(*args)[1])

    def test_no_tool_asks_the_chat_to_say_which(self):
        self.assertIn('Say which tool you are', precheck()[1])

    def test_a_word_that_is_neither_tool_is_refused(self):
        code, out = precheck('--tool', 'gpt')
        self.assertEqual(code, 1)
        self.assertIn('claude or codex', out)


class Words(unittest.TestCase):
    def test_two_families_say_each_writes_and_the_other_judges(self):
        s = family.sentence('codex', 'claude', 'codex')
        self.assertIn('This chat is Codex (stated by the chat, not measured).', s)
        self.assertIn('Claude Code will write and build and Codex will review, so neither judges its own work.', s)
        self.assertIn('run by Claude Code', s)

    def test_one_family_on_both_sides_says_so_and_never_the_false_sentence(self):
        for fam, name in (('claude', 'Claude Code'), ('codex', 'Codex')):
            s = family.sentence(fam, fam, fam)
            self.assertIn('Both sides here are one family (%s)' % name, s)
            self.assertIn('it judges its own work', s)
            self.assertNotIn(FALSE, s)
            self.assertIn('one family does both', s)

    def test_a_chat_that_has_not_stated_its_tool_is_said_to_have_not(self):
        s = family.sentence(None, 'claude', 'codex')
        self.assertIn('has not been stated', s)
        self.assertIn('no other family to go to', s)


class Pages(unittest.TestCase):
    def read(self, name):
        return (ROOT / name).read_text()

    def test_the_first_screen_says_the_chat_is_not_guarded(self):
        said = 'this chat is not guarded and its words are not an approval'
        self.assertIn(said, self.read('skills/flow/setup.md'))
        self.assertIn(said, ' '.join(self.read('INSTALL-FOR-CHATS.md').split()))

    def test_the_pages_hold_the_family_rules(self):
        self.assertIn('factory precheck --tool', self.read('skills/flow/setup.md'))
        self.assertIn("the check is the other family's", self.read('skills/flow/plan-check.md'))
        self.assertIn('the same family judges its own work', ' '.join(self.read('INSTALL-FOR-CHATS.md').split()))


if __name__ == '__main__':
    unittest.main()
