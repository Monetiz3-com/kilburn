"""The words of a folder with no settings and of the hidden-checks folder, character for character as they were before
they moved beside the commands that print them: the three ways a folder can lack its settings, and the three states of
the hidden checks folder. Through a real repository with a real origin."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from commandline import refusals
from onboarding import hiddenwords

from helpers import repo_with_origin

HEAD = 'There are no settings in this folder yet. Nothing can be checked or started until they are here. '
MERGE = 'Merge the settings pull request that set-up opened, pull main, then try again'


def git(root, *args):
    subprocess.run(['git', '-C', str(root)] + list(args), check=True, capture_output=True)


class NoSettings(unittest.TestCase):
    def said(self, root):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            return refusals.no_settings()

    def test_an_origin_with_no_settings_pull_request_says_no_set_up_has_finished(self):
        _, root = repo_with_origin()
        self.assertEqual(
            self.said(root),
            HEAD + 'No set-up has finished here (a refused or look-only one keeps nothing but a log of what GitHub '
            'answered): run set-up.',
        )

    def test_an_origin_with_the_set_up_branch_says_to_merge_its_pull_request(self):
        _, root = repo_with_origin()
        git(root, 'push', '-q', 'origin', 'HEAD:refs/heads/factory/setup-1')
        self.assertEqual(self.said(root), HEAD + MERGE + '.')

    def test_an_origin_that_cannot_be_asked_says_what_to_do_either_way(self):
        _, root = repo_with_origin()
        git(root, 'remote', 'remove', 'origin')
        self.assertEqual(
            self.said(root),
            HEAD
            + 'If set-up has not finished (a refused or look-only one keeps nothing), run set-up with gh signed in; '
            'if its settings pull request is open, merge it and pull main, then try again.',
        )


class HiddenFolder(unittest.TestCase):
    def test_no_folder_named_says_nothing(self):
        self.assertIsNone(hiddenwords.folder_report({}))

    def test_a_folder_that_is_not_there_says_where_it_belongs_and_how_to_make_it(self):
        self.assertEqual(
            hiddenwords.folder_report({'hidden_checks_dir': '/nope/hidden'}),
            (
                False,
                'the hidden checks folder /nope/hidden is not on this computer: it belongs on the checks machine, '
                'where it must exist, or every grade of a change that adds or fixes behaviour is "not run" (its '
                'set-up makes it, empty; `factory hidden init` makes it by hand and `factory hidden sync` fills it)',
            ),
        )

    def test_a_folder_that_is_there_says_how_many_checks_it_holds(self):
        d = tempfile.mkdtemp()
        (Path(d) / 'T1').mkdir()
        (Path(d) / 'T1' / 'a.sh').write_text('x')
        self.assertEqual(
            hiddenwords.folder_report({'hidden_checks_dir': d}),
            (True, 'hidden checks: %s is here and holds 1 check(s)' % d),
        )


if __name__ == '__main__':
    unittest.main()
