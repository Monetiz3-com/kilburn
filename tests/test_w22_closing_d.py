"""A chat's set-up (the answers route) stops on a model tool that is installed and signed out, before any question is
asked and with the sentence of the check of the computer."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck
from onboarding import wizard
from test_w22_fs_24 import ONLY, stand_ins
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin
from sfk.common import CHAT_SAYS, FactoryError


class ASignedOutModelTool(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.bin = stand_ins(tempfile.mkdtemp(), claude='echo "not logged in"; exit 1')
        real = precheck.report  # the real check, run on a path that holds stand-in tools only
        patch = mock.patch.object(
            precheck,
            'report',
            lambda root, env, home: real(root, {'PATH': str(self.bin), 'HOME': str(self.bin)}, home),
        )
        patch.start()
        self.addCleanup(patch.stop)
        offline = mock.patch.object(precheck, 'reach', lambda: True)
        offline.start()
        self.addCleanup(offline.stop)
        self.asked = []

    def ask(self, prompt):
        self.asked.append(prompt)
        return ''

    def test_the_chats_route_stops_before_the_first_question_and_writes_nothing(self):
        lines = []
        with self.assertRaises(FactoryError) as stopped:
            wizard.run(self.root, ask=self.ask, out=lines.append, answers=dict(ANSWERS), prove=lambda *a: [])
        self.assertIn('setup: stopped before the questions', str(stopped.exception))
        self.assertIn(ONLY['claude out'], str(stopped.exception))  # the cause, in the check's own sentence
        self.assertTrue(all('type exactly' in q for q in self.asked), self.asked)  # only the owner's own words go on
        self.assertFalse((Path(self.root) / '.factory' / 'config.json').exists())

    def test_a_pipe_is_not_the_owner_so_the_words_to_go_on_are_never_read_from_one(self):
        with mock.patch('sys.stdin', io.StringIO('go on\n')):  # input that is piped in, not typed at a terminal
            with self.assertRaises(FactoryError) as refused:
                wizard.run(self.root, ask=input, out=lambda *_: None, answers=dict(ANSWERS), prove=lambda *a: [])
        self.assertEqual(str(refused.exception), CHAT_SAYS)  # refused in plain words, before anything is read
        self.assertFalse((Path(self.root) / '.factory' / 'config.json').exists())


if __name__ == '__main__':
    unittest.main()
