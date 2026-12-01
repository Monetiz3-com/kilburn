"""What set-up and the chat do with a secret an owner gives: set-up refuses a key typed into a command without echoing
it, says where the answers file is left and whether it holds a secret; and the skills that talk to the owner hold the
one rule for a token or password the owner offers."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from onboarding import wizard

from helpers import repo_with_origin, sh

KEY = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
SKILLS = Path(__file__).resolve().parent.parent / 'skills' / 'flow'


class SetUp(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def test_a_key_typed_into_the_test_command_is_refused_and_never_echoed(self):
        lines = []
        rc = wizard.run(
            self.root,
            out=lines.append,
            answers=dict(test_wizard.ANSWERS, test_cmd='TOKEN=%s npm test' % KEY),
            env={},
        )
        self.assertEqual(rc, 1)
        text = '\n'.join(lines)
        self.assertIn('looks like a secret', text)
        self.assertNotIn(KEY, text)
        self.assertNotIn(KEY[:12], text)

    def cli(self, answers):
        file = self.root / 'answers.json'
        file.write_text(json.dumps(answers))
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['FACTORY_ROOT'] = str(self.root)
        r = subprocess.run(
            [sys.executable, str(test_wizard.FACTORY), 'setup', '--answers', str(file)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return r.stdout + r.stderr, str(file)

    def test_the_answers_file_is_deleted_and_said_and_a_secret_in_it_is_said_to_be_revoked(self):
        out, file = self.cli(dict(test_wizard.ANSWERS, test_cmd='TOKEN=%s npm test' % KEY, publish='n'))
        self.assertIn('The answers file was deleted.', out)
        self.assertIn('held what looks like a secret: revoke that secret', out)
        self.assertFalse(os.path.exists(file))
        self.assertNotIn(KEY, out)
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'empty', cwd=self.root)
        out, file = self.cli(dict(test_wizard.ANSWERS, test_cmd='-', publish='n'))
        self.assertIn('The answers file was kept', out)  # refused before anything was written, with no secret in it
        self.assertNotIn('revoke that secret', out)
        self.assertTrue(os.path.exists(file))


class Skills(unittest.TestCase):
    """The skills that tell the chat how to behave with the owner each hold the rule; the set-up skill also deletes the
    answers file."""

    def test_each_skill_that_talks_to_the_owner_says_what_to_do_with_a_token_the_owner_offers(self):
        for stem in ('setup', 'owner', 'plan-intake'):
            with self.subTest(stem):
                text = (SKILLS / (stem + '.md')).read_text()
                self.assertRegex(text, r'(?i)use or store [^\n]*(pastes or offers|owner offers)')
                self.assertIn('now exposed and must be revoked', text)
                self.assertIn('documented sign-in', text)

    def test_the_set_up_skill_deletes_the_answers_file_when_set_up_ends(self):
        self.assertIn(
            'Delete the answers file when `factory setup` ends, finished or refused.', (SKILLS / 'setup.md').read_text()
        )


if __name__ == '__main__':
    unittest.main()
