"""Small behaviours of set-up held through its real entry: the question when the folder has no remote has no answer of
its own, and a dash clears what the settings already hold."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_setup_finish import CLOUD, run
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from fake import FakeGitHub
from helpers import repo_with_origin, sh, trusted
from sfk.common import FactoryError


class WhenTheFolderHasNoRemote(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        sh('git', '-C', str(self.root), 'remote', 'remove', 'origin')
        self.asked = []

    def run_(self, reply):
        def ask(prompt):
            self.asked.append(prompt)
            return reply if prompt.startswith('GitHub repository') else ''

        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        return wizard.run(self.root, ask=ask, out=lambda *_: None, env={}, prove=lambda *a: [], gh=(runner, builder))

    def test_the_repository_question_proposes_nothing_and_a_blank_reply_is_refused(self):
        with self.assertRaisesRegex(FactoryError, 'no usable answer to "GitHub repository'):
            self.run_('')
        first = [q for q in self.asked if q.startswith('GitHub repository')]
        self.assertEqual(len(first), 3, self.asked)  # asked again, never filled in
        for q in first:
            self.assertIn('no GitHub address of its own', q)
            self.assertNotIn('[', q)  # no proposed answer is shown, so Enter has none to take
        self.assertFalse((self.root / '.factory' / 'config.json').exists())


class ADashClearsWhatTheSettingsHold(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.settings = self.root / '.factory' / 'config.json'

    def set_up(self, **answers):
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(self.root, out=lambda *_: None, answers=dict(ANSWERS, project='existing', **answers), env={})
        return json.loads(self.settings.read_text())

    def test_a_dash_empties_a_kept_command_and_a_blank_keeps_it(self):
        trusted(self.root, dict(self.set_up(verify_cmd='./verify'), repo='acme/widgets'))
        self.assertEqual(self.set_up(verify_cmd='./verify')['verify_cmd'], './verify')
        self.assertEqual(self.set_up()['verify_cmd'], './verify')  # no answer: what the settings hold is kept
        self.assertEqual(self.set_up(verify_cmd='-')['verify_cmd'], '')  # a dash clears it


class ARefusalNamesTheQuestionInTheOwnersWords(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def refusal(self, answers):
        with self.assertRaises(FactoryError) as caught:
            run(self.root, answers)
        return str(caught.exception)

    def test_a_missing_answer_is_named_by_its_question_before_the_key_the_file_uses(self):
        said = self.refusal({k: v for k, v in dict(CLOUD, mode='real', understood='yes').items() if k != 'merger'})
        self.assertTrue(said.startswith('setup: The account or app that lands work (answer "merger"): '), said)
        self.assertNotIn('setup: merger:', said)  # the word of the file alone is not the owner's own

    def test_a_refused_owner_name_is_named_by_its_question(self):
        said = self.refusal(dict(CLOUD, owners='acme-builder'))
        self.assertTrue(said.startswith('setup: Which GitHub login will you approve under (answer "owners"): '), said)


if __name__ == '__main__':
    unittest.main()
