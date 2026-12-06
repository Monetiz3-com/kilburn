"""Set-up's reading of the owner's answers: a yes that takes itself back is no yes, the answers file is deleted when
set-up ends, and the answers file may not leave out the kind of project. Through `yes`, the real command and
`wizard.run` on the answers route."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from chatstart import answers
from onboarding import wizard
from test_chat_words_in_setup import FILE, Setup

from sfk.common import FactoryError

KEY = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # a token's shape, written in pieces


class TheYesIsPlain(unittest.TestCase):
    def test_a_yes_that_takes_itself_back_or_leaves_it_open_is_asked_again(self):
        for said in (
            'yes, please don’t write it',
            "yes, please don't write it",
            'yes stop',
            'yes wait',
            'yes later',
            'yes hold on',
            'yes unless it costs money',
            'yes cancel',
            'yes nevermind',
            'yes do not write it',
            'yes I think that is fine and right',  # more than three words after the yes
        ):
            self.assertIsNone(answers.yes(said), said)
            self.assertIsNotNone(answers.check(said), said)

    def test_a_plain_yes_and_a_plain_no_still_are(self):
        for said in ('yes', 'Yes, please', 'ok', 'sure thing', 'y'):
            self.assertTrue(answers.yes(said), said)
        for said in ('no', 'nope', 'no thanks'):
            self.assertFalse(answers.yes(said), said)


class TheAnswersFileIsDeleted(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(__import__('shutil').rmtree, str(self.tmp), True)
        self.dir = self.tmp / 'kilburn-answers'
        self.dir.mkdir()

    def test_a_file_in_the_places_set_up_names_is_deleted_and_said(self):
        file = self.dir / 'p.json'
        file.write_text('{}')
        self.assertEqual(answers.finish(file, False), 'The answers file was deleted.')
        self.assertFalse(file.exists())
        file.write_text('{}')
        self.assertIn('revoke that secret', answers.finish(file, True))
        self.assertFalse(file.exists())

    def test_a_file_elsewhere_and_a_link_are_left_and_the_owner_is_told(self):
        (self.tmp / 'elsewhere').mkdir()
        other = self.tmp / 'elsewhere' / 'p.json'
        other.write_text('{}')
        real = self.dir / 'real.json'
        real.write_text('{}')
        link = self.tmp / 'link.json'
        link.symlink_to(real)
        with mock.patch.object(tempfile, 'gettempdir', lambda: str(self.tmp / 'nowhere')):  # neither file is in it
            said = answers.finish(other, False)
            linked = answers.finish(link, False)
        self.assertIn('was left where it is', said)
        self.assertIn('delete it yourself', said)
        self.assertTrue(other.exists())
        self.assertIn('was left where it is', linked)
        self.assertTrue(real.exists() and link.is_symlink())  # nothing was followed

    def run_command(self, given):
        file = self.dir / 'p.json'
        file.write_text(json.dumps(given))
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['FACTORY_ROOT'] = str(self.tmp)
        r = subprocess.run(
            [sys.executable, str(test_wizard.FACTORY), 'setup', '--answers', str(file)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        return file, r.stdout + r.stderr

    def test_the_real_command_keeps_the_file_when_it_refused_before_writing(self):
        file, out = self.run_command({'repo': 'not a repository name'})  # refused before it wrote anything
        self.assertTrue(file.exists(), out)
        self.assertIn('The answers file was kept', out)
        self.assertNotIn('The answers file was deleted.', out)

    def test_a_refused_file_that_holds_a_secret_is_deleted_at_once_and_the_secret_is_said(self):
        file, out = self.run_command({'repo': 'not a repository name', 'test_cmd': 'TOKEN=%s npm test' % KEY})
        self.assertFalse(file.exists(), out)
        self.assertIn('revoke that secret', out)


def typed(prompt=''):
    """The owner at a terminal: practice, and no to writing; Enter for anything else."""
    return (
        'practice'
        if 'practice or real' in prompt
        else 'n'
        if 'Write it' in prompt
        else 'no'
        if 'When a change' in prompt
        else ''
    )


class TheKindOfProjectIsNeverChosenSilently(Setup):
    def test_an_answers_file_without_project_stops_and_names_the_key(self):
        with self.assertRaises(FactoryError) as caught:
            wizard.run(self.root, ask=typed, out=self.lines.append, answers=dict(FILE), env={}, file=True)
        self.assertIn('"project"', str(caught.exception))
        self.assertIn('nothing was written', str(caught.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_keys_the_file_left_out_are_said_in_the_summary(self):
        wizard.run(
            self.root, ask=typed, out=self.lines.append, answers=dict(FILE, project='existing'), env={}, file=True
        )
        self.assertIn('The answers file did not give', self.said())
        self.assertIn('so the kit used its own answer for each', self.said())


class TheTemplateSaysWhatTheKitDecides(unittest.TestCase):
    def test_the_template_lists_them_and_holds_the_project_key(self):
        said = '\n'.join(answers.template_lines(Path(tempfile.mkdtemp())))
        self.assertIn('The kit decides these from the project', said)
        self.assertIn('"project"', said)


if __name__ == '__main__':
    unittest.main()
