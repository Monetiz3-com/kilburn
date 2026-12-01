"""Set-up and install act only on the project's own folder: the owner's home, a parent of repositories, the kit's own
folder, a folder below a repository's top and a folder that is no repository are each refused with their own
sentence, before anything is asked or written."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import firstrun, install, wizard

from helpers import repo_with_origin, sh
from sfk.common import FactoryError


class Asked(Exception):
    pass


def folder():
    return Path(tempfile.mkdtemp())


def repository(path):
    subprocess.run(['git', 'init', '-q', str(path)], check=True)
    return path


def tree(path):
    return sorted(str(p.relative_to(path)) for p in Path(path).rglob('*') if '.git' not in p.parts)


def set_up(root):
    """What set-up does in `root`: ('refused', sentence) or ('went on', 0) once it reaches its first question."""

    def person(prompt='', *_):
        raise Asked(prompt)

    with (
        mock.patch.object(firstrun, 'github_problem', return_value=''),
        mock.patch.object(firstrun, 'behind_main', return_value=''),
    ):
        try:
            wizard.run(root, ask=person, out=lambda *_: None)
        except Asked:
            return 'went on', ''
        except FactoryError as e:
            return 'refused', str(e)
    return 'went on', ''


def installs(root, cfg=None):
    try:
        install.install(root, cfg or {}, 'claude-code', out=lambda *_: None)
    except FactoryError as e:
        return 'refused', str(e)
    return 'went on', ''


class TheWrongFolder(unittest.TestCase):
    def setUp(self):
        self.home = repository(folder())
        patch = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)

    def each(self, root, sentence):
        for name, go in (('set-up', set_up), ('install', installs)):
            with self.subTest(step=name, folder=str(root)):
                before = tree(root)
                kind, said = go(root)
                self.assertEqual(kind, 'refused', said)
                self.assertIn(sentence, said)
                self.assertEqual(tree(root), before)  # nothing written, not even a starter

    def test_the_owners_home_folder(self):
        self.each(self.home, 'your home folder')

    def test_a_parent_that_holds_other_repositories(self):
        parent = folder()
        for n in range(3):
            repository(parent / ('app%d' % n))
        self.each(parent, 'holds other repositories')

    def test_a_parent_whose_repositories_stand_two_levels_down_is_a_parent_and_no_project(self):
        deep = folder()
        (deep / 'g').mkdir()
        repository(deep / 'g' / 'r')
        self.each(deep, 'holds other repositories')
        said = installs(deep)[1]
        self.assertNotIn('git init', said)  # never told to start git above other repositories

    def crowded(self, repo_at, folders=6000):
        top = folder()
        for n in range(folders):
            (top / ('d%05d' % n)).mkdir()
        (top / repo_at).mkdir(parents=True)
        repository(top / repo_at / 'r')
        return top

    def test_a_look_that_reaches_its_bound_is_refused_in_words_and_never_told_to_start_git(self):
        for repo_at in ('a', 'z', 'a/b', 'z/b'):  # the nested repository sorts before and after the crowd
            with self.subTest(repo_at=repo_at):
                top = self.crowded(repo_at)
                self.each(top, 'more than I look through' if repo_at[0] == 'z' else 'holds other repositories')
                self.assertNotIn('git init', set_up(top)[1] + installs(top)[1])
        for said in (set_up(self.crowded('z'))[1], installs(self.crowded('z'))[1]):
            self.assertIn('run set-up inside the project', said)

    def test_files_are_not_counted_and_a_repository_among_thousands_of_them_is_found(self):
        top = folder()
        for n in range(6000):
            (top / ('f%05d.txt' % n)).write_text('x')
        (top / 'a').mkdir()
        repository(top / 'a' / 'r')
        self.each(top, 'holds other repositories')

    def test_the_time_bound_and_a_folder_that_cannot_be_read_are_not_a_no(self):
        from freshstart import reposbelow

        top = self.crowded('z', 3)
        with mock.patch.object(reposbelow.time, 'monotonic', side_effect=[0.0, 1e9, 1e9, 1e9, 1e9]):
            self.assertIsNone(reposbelow.holds(top))
        self.assertIs(reposbelow.holds(folder()), False)  # a finished look that found none is a no
        self.assertIs(reposbelow.holds(self.crowded('z', 3)), True)

    def test_a_repository_inside_a_dependency_folder_does_not_make_a_parent(self):
        files = folder()
        (files / 'app.py').write_text('x = 1\n')
        (files / 'node_modules' / 'pkg').mkdir(parents=True)
        repository(files / 'node_modules' / 'pkg')
        self.each(files, 'existing project')

    def test_a_bare_repository(self):
        bare = folder()
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        self.each(bare, 'bare repository')

    def test_the_kits_own_folder(self):
        kit = repository(folder())
        for rel in ('scripts/factory.py', 'scripts/sfk/common.py'):
            (kit / rel).parent.mkdir(parents=True, exist_ok=True)
            (kit / rel).write_text('x = 1\n')
        self.each(kit, "the kit's own folder")

    def test_a_folder_below_the_top_of_a_repository(self):
        top = repository(folder())
        (top / 'app').mkdir()
        self.each(top / 'app', 'below its top')

    def test_a_folder_with_no_git_is_a_new_project_only_when_it_is_empty(self):
        empty = folder()
        self.each(empty, 'is empty, so it is a new project')
        notes = folder()
        (notes / 'ideas.md').write_text('# ideas\n')
        (notes / 'page.html').write_text('<p>x</p>')
        self.each(notes, 'only notes or pages')
        files = folder()
        (files / 'app.py').write_text('x = 1\n')
        self.each(files, 'existing project')
        said = installs(files)[1]
        self.assertIn('nothing is written until git is started', said)
        self.assertNotIn('new project', said)  # it is not "no history, so new"


class TheProjectsOwnFolder(unittest.TestCase):
    def test_a_project_goes_on_and_a_second_clone_of_it_is_known_by_its_remote(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        self.assertEqual(set_up(root)[0], 'went on')
        second = Path(tempfile.mkdtemp()) / 'again'
        sh('git', 'clone', '-q', str(root), str(second))
        sh('git', '-C', str(second), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        self.assertEqual(set_up(second)[0], 'went on')
        said = []
        with mock.patch.object(firstrun, 'github_problem', return_value=''):
            with self.assertRaises(Asked):
                wizard.run(second, ask=lambda p='', *_: (_ for _ in ()).throw(Asked(p)), out=said.append)
        self.assertIn('a clone of acme/widgets', said[0])  # a second clone is recognised, and said
        self.assertEqual(installs(second, {'repo': 'acme/widgets'})[0], 'went on')

    def test_install_with_settings_naming_another_repository_stops_before_it_writes(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        before = tree(root)
        kind, said = installs(root, {'repo': 'acme/other'})
        self.assertEqual(kind, 'refused')
        self.assertIn('acme/other', said)
        self.assertEqual(tree(root), before)


if __name__ == '__main__':
    unittest.main()
