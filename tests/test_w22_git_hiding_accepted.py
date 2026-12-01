"""The kit's own check of a repository's git configuration accepts what hiding old instruction files writes (the
shared setting that lets a work tree have its own file, and in that file the sparse checkout settings of hiding) and
nothing else: any other change in the same places stays refused and named."""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import hiding
from test_w21_git import repo

from repo_helpers import git_
from sfk import common


class TheHidingIsAcceptedAndOnlyThat(unittest.TestCase):
    def setUp(self):
        self.root = repo()
        self.work = Path(tempfile.mkdtemp()) / 'w'

    def hide(self):
        hiding.add(self.root, self.work, 'HEAD', ['a.txt'], common.git)

    def test_a_work_tree_made_with_old_files_hidden_is_not_a_change(self):
        with common.git_watch(self.root):
            self.hide()
            self.assertEqual(common.git_altered(self.root), '')

    def test_the_same_changes_made_by_a_command_in_the_tree_are_accepted_only_as_hiding_writes_them(self):
        self.hide()
        with common.git_watch(self.root):
            git_(self.work, 'config', '--worktree', 'core.sparseCheckout', 'true')  # as it is: no change
            self.assertEqual(common.git_altered(self.root), '')

    def test_anything_else_in_the_work_trees_own_file_is_refused_and_named(self):
        for key, value in (
            ('core.sparseCheckoutCone', 'true'),  # the cone setting: not the non-cone one
            ('core.fsmonitor', '!steal'),
            ('core.hooksPath', '/tmp/x'),
        ):
            with self.subTest(key=key):
                self.root = repo()
                self.work = Path(tempfile.mkdtemp()) / 'w'
                with common.git_watch(self.root):
                    self.hide()
                    git_(self.work, 'config', '--worktree', key, value)
                    self.assertIn('config.worktree', common.git_altered(self.root))  # the file is named

    def test_the_shared_setting_is_accepted_only_as_true_and_sparse_checkout_is_not_accepted_in_the_shared_file(self):
        for args in (('extensions.worktreeConfig', 'false'), ('core.sparseCheckout', 'true')):
            with self.subTest(args=args):
                self.root = repo()
                with common.git_watch(self.root):
                    git_(self.root, 'config', *args)
                    self.assertIn(args[0].lower(), common.git_altered(self.root))


class AKeyWithNoValue(unittest.TestCase):
    def test_a_key_with_no_value_in_a_work_trees_own_file_is_refused_not_a_crash(self):
        root, work = repo(), Path(tempfile.mkdtemp()) / 'w'
        with common.git_watch(root):
            hiding.add(root, work, 'HEAD', ['a.txt'], common.git)
            own = next(Path(common.shared_git_folder(root)).glob('worktrees/*/config.worktree'))
            own.write_text(own.read_text() + '[core]\n\tfsmonitor\n')  # `fsmonitor` with no value
            self.assertIn('config.worktree', common.git_altered(root))
