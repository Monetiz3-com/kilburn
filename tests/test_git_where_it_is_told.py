"""Git works in the folder it is told to work in, never in the one a caller's own git set in the environment (a hook or
a linked worktree does), and a run that writes into the repository it was run from is refused by the fast set."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import fast
from codemap import gitio

from helpers import sh
from sfk import adapters, common

LOCATION = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE')  # where git is told to work: never ours


def made():
    folder = Path(tempfile.mkdtemp())
    sh('git', 'init', '-q', '-b', 'main', str(folder / 'mine'))
    sh('git', 'init', '-q', '-b', 'main', str(folder / 'theirs'))
    return folder


class GitWorksWhereItIsTold(unittest.TestCase):
    def test_a_git_the_product_starts_ignores_the_place_the_environment_names(self):
        folder = made()
        elsewhere = {'GIT_DIR': str(folder / 'theirs' / '.git'), 'GIT_WORK_TREE': str(folder / 'theirs')}
        with mock.patch.dict(os.environ, elsewhere):
            r = common.run(['git', '-C', str(folder / 'mine'), 'rev-parse', '--absolute-git-dir'])
            self.assertEqual(Path(r.stdout.strip()).resolve(), (folder / 'mine' / '.git').resolve())
            got = {}

            def born(cmd, **kw):  # the one place a project command's process is made: what env reaches it
                got.update(kw)
                raise FileNotFoundError(cmd[0])

            with mock.patch.object(adapters, 'CommandPopen', born):
                common.run(['git', 'status'], env={'GIT_COMMON_DIR': 'x', 'GIT_INDEX_FILE': 'y', 'KEEP': '1'})
            self.assertEqual(
                got['env'],
                {
                    'KEEP': '1',
                    'GIT_NO_REPLACE_OBJECTS': '1',
                    'GIT_CONFIG_GLOBAL': common.KIT_GITCONFIG,
                    'GIT_CONFIG_NOSYSTEM': '1',
                    'GIT_TERMINAL_PROMPT': '0',
                },
            )

    def test_the_map_reader_starts_git_without_the_place_either(self):
        for name in LOCATION:
            self.assertNotIn(name, gitio.ENV)

    def test_a_test_process_starts_without_the_place(self):
        out = subprocess.run(
            [
                'python3',
                '-c',
                'import sys; sys.path.insert(0, %r); import _paths, os; print(sorted(k for k in %r if k in os.environ))'
                % (str(Path(__file__).parent), LOCATION),
            ],
            env=dict(os.environ, GIT_DIR='/nowhere', GIT_INDEX_FILE='/nowhere'),
            capture_output=True,
            text=True,
        )
        self.assertEqual(out.stdout.strip(), '[]')


class TheRunMustLeaveTheKitsRepositoryAsItWasFound(unittest.TestCase):
    def test_a_changed_configuration_is_refused_and_says_what_changed(self):
        before = '[core]\n\tbare = false\n\tfilemode = true\n'
        self.assertEqual(fast.config_line(before, before), ('kit repository config: unchanged', False))
        line, refused = fast.config_line(before, before.replace('bare = false', 'bare = true'))
        self.assertTrue(refused)
        self.assertIn('-bare = false', line)
        self.assertIn('+bare = true', line)
        line, refused = fast.config_line(None, before)
        self.assertFalse(refused)
        self.assertIn('not checked', line)

    def test_the_configuration_is_read_from_the_shared_repository_of_a_checkout(self):
        folder = made()
        text = fast.kit_config(folder / 'mine')
        self.assertIn('bare = false', text)
        sh('git', '-C', str(folder / 'mine'), 'config', 'core.bare', 'true')
        self.assertIn('bare = true', fast.kit_config(folder / 'mine'))
        self.assertIsNone(fast.kit_config(Path(tempfile.mkdtemp())))


if __name__ == '__main__':
    unittest.main()
