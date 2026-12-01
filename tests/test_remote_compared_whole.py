"""Set-up compares the whole of the folder's remote with the repository named: every ref counts for history, the host
is kept, the push address is read too, an address GitHub would not allow is refused, and a login in a refused address
is hidden where it is printed. Through set-up and `init` on scratch repositories."""

import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older, repo
from test_w22_fs_31 import repository, set_up

from helpers import sh
from sfk import common
from sfk.common import FactoryError

AT = chr(64)


def project(commits=5):
    root = repository(Path(tempfile.mkdtemp()))
    for n in range(commits):
        (root / ('f%d' % n)).write_text('x')
        sh('git', '-C', str(root), 'add', '.')
        sh('git', '-C', str(root), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'c%d' % n)
    return root


def settings(root, repo_name='acme/widgets'):
    (root / '.factory').mkdir(exist_ok=True)
    (root / '.factory' / 'config.json').write_text(json.dumps({'repo': repo_name}))


class TheHistoryIsEveryRef(unittest.TestCase):
    def shapes(self):
        full = project()
        orphan = project()
        sh('git', '-C', str(orphan), 'checkout', '-q', '--orphan', 'fresh')
        sh(
            'git',
            '-C',
            str(orphan),
            '-c',
            'user.name=t',
            '-c',
            'user.email=t@t',
            'commit',
            '-qm',
            'one',
            '--allow-empty',
        )
        detached = project()
        first = sh('git', '-C', str(detached), 'rev-list', '--max-parents=0', 'HEAD').strip()
        sh('git', '-C', str(detached), 'checkout', '-q', '--detach', first)
        shallow = Path(tempfile.mkdtemp()) / 'near'
        sh('git', 'clone', '-q', '--depth', '1', 'file://%s' % full, str(shallow))
        return {'orphan branch': orphan, 'detached HEAD': detached, 'shallow clone': shallow}

    def test_a_project_with_history_is_never_read_as_new(self):
        for name, root in self.shapes().items():
            with self.subTest(name):
                self.assertTrue(older.commits(root) > 1)  # `init` would write a starter over it
                self.assertTrue(older.has_history(root))  # the one-key default of practice mode stays away
                with self.assertRaises(FactoryError):
                    repo.init_stop(root, True, lambda *_: None)

    def test_a_shallow_clone_is_said_to_count(self):
        near = self.shapes()['shallow clone']
        self.assertIn('holds only part of its history', older.history_words(near))
        self.assertNotIn('holds only part', older.history_words(project()))

    def test_a_new_project_has_no_history_to_find(self):
        self.assertFalse(older.commits(project(1)) > 1)
        self.assertFalse(older.has_history(project(2)))


class TheWholeAddressIsCompared(unittest.TestCase):
    def folder(self, url, push=None, rewrite=None):
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', url)
        if push:
            sh('git', '-C', str(root), 'remote', 'set-url', '--push', 'origin', push)
        if rewrite:
            sh('git', '-C', str(root), 'config', 'url.%s.pushInsteadOf' % rewrite[1], rewrite[0])
        settings(root)
        return root

    def refused(self, root):
        kind, said = set_up(root)  # through set-up, before any question
        self.assertEqual(kind, 'refused', said)
        self.assertFalse((root / '.factory' / 'local').exists())
        return said

    def test_a_remote_on_another_host_is_refused_with_its_address_and_the_words_of_the_question(self):
        for url in (
            'https://evil.example/acme/widgets',
            'https://github.com.evil.example/acme/widgets',
            'myhost:acme/widgets',
        ):
            with self.subTest(url):
                said = self.refused(self.folder(url))
                self.assertIn('This is not a GitHub address', said)
                self.assertIn('acme/widgets', said)
                self.assertIn(url.split('//')[-1].split(':')[0].split('/')[0], said)

    def test_a_remote_on_github_is_taken_in_every_spelling(self):
        for url in ('https://github.com/acme/widgets', 'git' + AT + 'github.com:acme/widgets.git'):
            with self.subTest(url):
                self.assertEqual(set_up(self.folder(url))[0], 'went on')

    def test_a_push_address_that_goes_elsewhere_is_refused_before_any_question(self):
        said = self.refused(self.folder('https://github.com/acme/widgets', push='https://github.com/other/place'))
        self.assertIn('Pushes from this folder go to https://github.com/other/place', said)
        self.assertIn('acme/widgets', said)

    def test_a_rewrite_rule_that_sends_pushes_elsewhere_is_seen(self):
        said = self.refused(
            self.folder(
                'https://github.com/acme/widgets', rewrite=('https://github.com/acme/', 'https://github.com/other/')
            )
        )
        self.assertIn('Pushes from this folder go to https://github.com/other/widgets', said)

    def test_a_push_address_that_names_the_same_repository_goes_on(self):
        root = self.folder('https://github.com/acme/widgets', push='git' + AT + 'github.com:acme/widgets.git')
        self.assertEqual(set_up(root)[0], 'went on')


class TheOneReaderRefusesOddNames(unittest.TestCase):
    def test_names_github_would_not_allow_cannot_be_read(self):
        for url in (
            'https://github.com/acme/widgets.git.git',
            'https://github.com/acme/..',
            'https://github.com/acme/wid\x00gets',
            'https://github.com/ａｃｍｅ/widgets',
            'https://github.com/./widgets',
        ):
            self.assertIsNone(repo.parse_remote(url), repr(url))

    def test_such_a_remote_stops_set_up_in_words(self):
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/acme/widgets.git.git')
        kind, said = set_up(root)
        self.assertEqual(kind, 'refused')
        self.assertIn('I cannot read this remote', said)


class ALoginInAnAddressIsHiddenWhereItIsPrinted(unittest.TestCase):
    URL = 'https://olive:TOKEN' + AT + 'example.com/acme/widgets.git.git'

    def test_the_refusal_of_an_address_it_cannot_read(self):
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', self.URL)
        said = set_up(root)[1]
        self.assertIn('I cannot read this remote', said)
        for secret in ('olive', 'TOKEN'):
            self.assertNotIn(secret, said)

    def test_the_refusal_of_a_push_address_that_goes_elsewhere(self):
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/acme/widgets')
        sh(
            'git',
            '-C',
            str(root),
            'remote',
            'set-url',
            '--push',
            'origin',
            'https://olive:TOKEN' + AT + 'github.com/o/p',
        )
        settings(root)
        said = set_up(root)[1]
        self.assertIn('Pushes from this folder go to', said)
        for secret in ('olive', 'TOKEN'):
            self.assertNotIn(secret, said)

    def test_the_address_as_it_is_said_to_the_owner_and_in_the_refusal_to_push(self):
        shown = older.shown(self.URL + '?x=1')
        self.assertNotIn('TOKEN', shown)
        root = project(1)
        sh('git', '-C', str(root), 'remote', 'add', 'origin', 'https://olive:TOKEN' + AT + 'example.com/x/y.git')
        recorded = Path(root, common.ORIGIN)
        recorded.parent.mkdir(parents=True, exist_ok=True)
        recorded.write_text('https://olive:OTHER' + AT + 'example.com/o/p.git')
        pushed = common.push_to(root, {'repo': 'x/y', 'local_origin': True}, 'HEAD', 'b')
        self.assertIn('nothing was pushed', pushed.stderr)
        for secret in ('olive', 'TOKEN', 'OTHER'):
            self.assertNotIn(secret, pushed.stderr)


if __name__ == '__main__':
    unittest.main()
