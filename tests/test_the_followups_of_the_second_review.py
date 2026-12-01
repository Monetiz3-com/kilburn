"""Points the second review made of set-up, each through the real entry: a second push address, the owner's own git
sending pushes elsewhere, an answers file that is not valid JSON, a private name that folds to nothing, the words of
the questions, and the rights of the names file."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from chatstart import answers, names
from freshstart import repo
from test_remote_compared_whole import project, settings
from test_w22_fs_31 import set_up

from helpers import sh
from sfk import leaks

AT = chr(64)
KEY = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'


class TheSecondPushAddress(unittest.TestCase):
    def folder(self):
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/acme/widgets')
        settings(root)
        return root

    def test_a_second_push_address_that_goes_elsewhere_is_refused_before_any_question(self):
        root = self.folder()
        sh('git', '-C', str(root), 'config', '--add', 'remote.origin.pushurl', 'https://github.com/acme/widgets')
        sh(
            'git',
            '-C',
            str(root),
            'config',
            '--add',
            'remote.origin.pushurl',
            'https://olive:TOKEN' + AT + 'github.com/o/p',
        )
        kind, said = set_up(root)
        self.assertEqual(kind, 'refused', said)
        self.assertIn('Pushes from this folder go to https://github.com/o/p', said)
        self.assertNotIn('TOKEN', said)

    def test_two_push_addresses_of_the_one_repository_go_on(self):
        root = self.folder()
        sh('git', '-C', str(root), 'config', '--add', 'remote.origin.pushurl', 'https://github.com/acme/widgets')
        sh(
            'git',
            '-C',
            str(root),
            'config',
            '--add',
            'remote.origin.pushurl',
            'git' + AT + 'github.com:acme/widgets.git',
        )
        self.assertEqual(set_up(root)[0], 'went on')


class TheOwnersOwnGit(unittest.TestCase):
    def test_a_rewrite_rule_in_the_owners_own_settings_is_said_once_and_refuses_nothing(self):
        home = Path(tempfile.mkdtemp())
        (home / '.gitconfig').write_text(
            '[url "https://olive:TOKEN%sgithub.com/other/"]\n\tpushInsteadOf = https://github.com/acme/\n' % AT
        )
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/acme/widgets')
        settings(root)
        said = []
        with mock.patch.dict(os.environ, {'HOME': str(home), 'XDG_CONFIG_HOME': str(home / 'x')}):
            repo.stop(root, None, '', said.append)
        text = '\n'.join(said)
        self.assertIn('Your own git sends pushes from this folder to https://github.com/other/widgets', text)
        self.assertNotIn('TOKEN', text)
        with mock.patch.dict(os.environ, {'HOME': str(Path(tempfile.mkdtemp()))}):
            said.clear()
            repo.stop(root, None, '', said.append)
        self.assertNotIn('Your own git sends', '\n'.join(said))

    def test_the_longest_prefix_wins_and_the_second_place_is_said_not_to_be_read(self):
        home = Path(tempfile.mkdtemp())
        (home / '.gitconfig').write_text(
            '[url "https://github.com/short/"]\n\tpushInsteadOf = https://github.com/\n'
            '[url "https://github.com/long/"]\n\tpushInsteadOf = https://github.com/acme/\n'
        )
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/acme/widgets')
        settings(root)
        said = []
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            repo.stop(root, None, '', said.append)
        text = '\n'.join(said)
        self.assertIn('sends pushes from this folder to https://github.com/long/widgets', text)
        self.assertNotIn('short/', text)
        self.assertIn('an included file or in the second place git looks is not read', text)


class TheAnswersFileThatIsNotJson(unittest.TestCase):
    def test_a_file_that_is_not_text_is_deleted_and_a_secret_shape_in_it_is_said(self):
        folder = Path(tempfile.mkdtemp()) / 'kilburn-answers'
        folder.mkdir()
        for body, secret in ((b'\xff\xfe' + KEY.encode(), True), (b'\xff\xfe\x00\x80', False)):
            file = folder / 'p.json'
            file.write_bytes(body)
            env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
            env['FACTORY_ROOT'] = str(folder.parent)
            r = subprocess.run(
                [sys.executable, str(test_wizard.FACTORY), 'setup', '--answers', str(file)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            out = r.stdout + r.stderr
            self.assertNotIn('Traceback', out)
            self.assertEqual(file.exists(), not secret, out)  # no secret in it and nothing written: the file is kept
            self.assertEqual('The answers file was deleted.' in out, secret, out)
            self.assertEqual('The answers file was kept' in out, not secret, out)
            self.assertEqual('revoke that secret' in out, secret, out)
            self.assertNotIn(KEY, out)

    def test_it_is_deleted_and_a_secret_in_it_is_said_whether_or_not_it_reads(self):
        top = Path(tempfile.mkdtemp()).resolve()
        folder = top / 'kilburn-answers'
        folder.mkdir()
        for body in ('{"test_cmd": "TOKEN=%s npm test"' % KEY, json.dumps(['not', 'an', 'object', KEY])):
            file = folder / 'p.json'
            file.write_text(body)
            env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
            env['FACTORY_ROOT'] = str(top)
            r = subprocess.run(
                [sys.executable, str(test_wizard.FACTORY), 'setup', '--answers', str(file)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            out = r.stdout + r.stderr
            self.assertFalse(file.exists(), out)
            self.assertIn('The answers file was deleted.', out)
            self.assertIn('revoke that secret', out)
            self.assertNotIn(KEY, out)


class TheAnswersFileLinks(unittest.TestCase):
    def test_another_name_of_the_same_file_is_said_and_left(self):
        folder = Path(tempfile.mkdtemp()) / 'kilburn-answers'
        folder.mkdir()
        (folder / 'a.json').write_text('{}')
        os.link(folder / 'a.json', folder / 'b.json')
        said = answers.finish(folder / 'a.json', False)
        self.assertIn('another name of this file, if you made one, is not touched', said)
        self.assertTrue((folder / 'b.json').exists())
        self.assertNotIn('another name', answers.finish(folder / 'b.json', False))

    def test_a_link_is_never_followed_even_where_the_folder_and_the_temp_folder_would_allow_it(self):
        base = Path(tempfile.mkdtemp())  # in the temp folder
        real = base / 'real.json'
        real.write_text('{}')
        (base / 'kilburn-answers').mkdir()
        link = base / 'kilburn-answers' / 'link.json'
        link.symlink_to(real)
        self.assertIn('was left where it is', answers.finish(link, False))
        self.assertTrue(real.exists() and link.is_symlink())
        folder_link = base / 'linked'
        folder_link.symlink_to(base / 'kilburn-answers')
        (base / 'kilburn-answers' / 'own.json').write_text('{}')
        self.assertIn('was left where it is', answers.finish(folder_link / 'own.json', False))
        self.assertTrue((base / 'kilburn-answers' / 'own.json').exists())

    def test_the_template_says_a_file_kept_there_on_purpose_is_deleted_too(self):
        said = '\n'.join(answers.template_lines(Path(tempfile.mkdtemp())))
        self.assertIn('a file you keep in either on purpose is deleted too', said)


class ThePrivateNames(unittest.TestCase):
    def test_a_name_that_folds_to_nothing_is_refused_like_a_name_too_short(self):
        keep, said = names.prepare(['​​​', 'Acme Corp'])
        self.assertEqual(keep, ['Acme Corp'])
        self.assertIn('is too short to keep', said[0])

    def test_the_question_says_a_name_of_three_characters_is_found_only_as_a_whole_word(self):
        self.assertIn('a name of three characters is found only as a whole word', names.ASK)


class TheRightsOfTheNamesFile(unittest.TestCase):
    def mode(self, root):
        return stat.S_IMODE((Path(root) / leaks.TERMS_FILE).stat().st_mode)

    def test_an_older_wider_file_is_narrowed_by_the_next_write_and_by_nothing_else(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            path = Path(t) / leaks.TERMS_FILE
            path.parent.mkdir(parents=True)
            path.write_text('# older\nOld Name\n')
            os.chmod(path, 0o644)
            real = os.open
            with mock.patch.object(names.os, 'open', lambda p, fl, mode=0o777: real(p, fl, 0o644)):  # created wide
                names.store(t, ['New Name'])
            self.assertEqual(self.mode(t), 0o600)  # only the narrowing can have done it

    def test_a_new_file_is_created_with_the_owners_rights_alone(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            old = os.umask(0)
            try:
                with mock.patch.object(names.os, 'chmod', lambda *a: None):  # nothing narrows it afterwards
                    names.store(t, ['Acme Corp'])
            finally:
                os.umask(old)
            self.assertEqual(self.mode(t), 0o600)  # only the mode it was created with can have done it


if __name__ == '__main__':
    unittest.main()
