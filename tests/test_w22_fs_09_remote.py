"""One reader of a remote's address, for the repository check and for every stop that compares it; a folder that
holds only the kit's own folders is empty; a shallow clone and a bare repository each get their own sentence."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older, repo
from onboarding import setup

from helpers import repo_with_origin, sh
from sfk import setupstops
from sfk.common import FactoryError

AT = chr(64)  # an address with a user in it, built so that no line of this file reads as a mail address


class TheAddress(unittest.TestCase):
    def test_each_spelling_of_one_repository_gives_the_one_name(self):
        for url in (
            'https://github.com/acme/widgets',
            'https://github.com/acme/widgets.git',
            'https://github.com/acme/widgets/',
            'https://github.com/acme/widgets.git/',
            'https://GitHub.com/acme/widgets.git',
            'https://github.com/acme/widgets?tab=readme',
            'https://token' + AT + 'github.com/acme/widgets.git',
            'git' + AT + 'github.com:acme/widgets.git',
            'ssh://git' + AT + 'github.com/acme/widgets.git',
            'ssh://git' + AT + 'github.com:22/acme/widgets',
        ):
            with self.subTest(url=url):
                self.assertEqual(repo.parse_remote(url), 'acme/widgets')

    def test_a_remote_on_another_host_never_reads_as_a_repository_on_github(self):
        for url, host in (
            ('github-work:acme/widgets.git', 'github-work'),  # an ssh host alias
            ('git' + AT + 'git.example.com:acme/widgets.git', 'git.example.com'),
            ('https://evil.example/acme/widgets', 'evil.example'),
            ('https://github.com.evil.example/acme/widgets', 'github.com.evil.example'),
            ('myhost:acme/widgets', 'myhost'),
        ):
            with self.subTest(url=url):
                self.assertEqual(repo.parse_remote(url), '%s/acme/widgets' % host)

    def test_no_address_and_a_folder_name_no_hosted_repository_and_nonsense_cannot_be_read(self):
        for url in ('', '  ', '/srv/git/widgets.git', '../widgets', 'file:///srv/widgets'):
            self.assertEqual(repo.parse_remote(url), '', url)
        for url in ('https://github.com/widgets', 'https://github.com/a/b/c', 'github.com', 'not a url'):
            self.assertIsNone(repo.parse_remote(url), url)

    def test_the_folders_remote_is_read_by_the_check_and_a_remote_that_cannot_be_read_stops_it(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://GitHub.com/ACME/widgets.git/')
        self.assertEqual(repo.detect_repo(root), 'ACME/widgets')
        said = []
        self.assertEqual(setup.repo_address_problems({'repo': 'other/thing'}, root, said.append), ['repo address'])
        self.assertEqual(setup.repo_address_problems({'repo': 'acme/widgets'}, root, said.append), [])
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://github.com/widgets')
        with self.assertRaises(FactoryError) as e:
            repo.stop(root, 'acme/other', '', lambda *_: None)  # the settings name another repository: not passed over
        self.assertIn('I cannot read this remote: https://github.com/widgets', str(e.exception))
        with self.assertRaises(FactoryError):
            setup.repo_address_problems({'repo': 'acme/widgets'}, root, said.append)

    def test_a_settings_file_that_names_another_repository_stops_whatever_the_spelling(self):
        tmp, root = repo_with_origin()
        for url in (
            'git' + AT + 'github.com:acme/widgets.git/',
            'https://github.com/acme/widgets.git/',
            'github-alias:acme/widgets',
        ):
            sh('git', '-C', str(root), 'remote', 'set-url', 'origin', url)
            with self.subTest(url=url), self.assertRaises(FactoryError) as e:
                repo.stop(root, 'acme/other', '', lambda *_: None)
            self.assertIn('acme/widgets', str(e.exception))


class TheFolder(unittest.TestCase):
    def test_a_shallow_clone_is_refused_by_init(self):
        tmp, root = repo_with_origin()
        for n in range(3):
            (root / ('f%d' % n)).write_text('x')
            sh('git', '-C', str(root), 'add', '.')
            sh('git', '-C', str(root), 'commit', '-qm', 'c%d' % n)
        near = Path(tempfile.mkdtemp()) / 'near'
        sh('git', 'clone', '-q', '--depth', '1', 'file://%s' % root, str(near))
        self.assertTrue(setupstops.shallow(near))
        self.assertFalse(setupstops.shallow(root))
        self.assertTrue(older.commits(near) > 1)  # one commit shown, more held back: it counts as history
        with self.assertRaises(FactoryError) as e:
            repo.init_stop(near, True, lambda *_: None)
        self.assertIn('shallow clone', str(e.exception))

    def test_the_kits_own_folders_alone_make_an_empty_folder(self):
        root = Path(tempfile.mkdtemp())
        for d in ('.factory', '.claude', '.codex'):
            (root / d / 'skills').mkdir(parents=True)  # the kit writes its skills in a tool's folder, and nothing else
            (root / d / 'skills' / 'x').write_text('x')
        self.assertEqual(setupstops.folder_stop(root), 'empty')
        (root / 'app.py').write_text('x = 1\n')
        self.assertEqual(setupstops.folder_stop(root), 'files')

    def test_a_bare_repository_has_its_own_sentence(self):
        bare = Path(tempfile.mkdtemp()) / 'x.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        self.assertEqual(setupstops.folder_stop(bare), 'bare')
        self.assertNotIn('git init', repo.FOLDERS['bare'][1])


if __name__ == '__main__':
    unittest.main()
