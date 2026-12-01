"""A comparison of the ceilings with main that fails says which main it was made with: the commit and its date, and that
a main which has moved since is fetched with `git fetch origin main` (the test never reaches the network itself), so a
checkout whose copy of main is old is not mistaken for a head that is red. Nothing here runs in a real account."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_ceilings as ceilings_test

MAIL = 'tester' + '@' + 'tests.invalid'  # built in two parts: no address is written in a tracked file
ENV = dict(os.environ, GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL=MAIL, GIT_COMMITTER_NAME='a', GIT_COMMITTER_EMAIL=MAIL)


def repo(day):
    """A throwaway repository with one commit made on `day` and that commit as origin/main."""
    root = Path(tempfile.mkdtemp())
    when = dict(ENV, GIT_AUTHOR_DATE=day + 'T12:00:00Z', GIT_COMMITTER_DATE=day + 'T12:00:00Z')

    def git(*a):
        return subprocess.run(['git', '-C', str(root)] + list(a), check=True, capture_output=True, env=when, text=True)

    git('init', '-q')
    (root / 'f').write_text('x\n')
    git('add', '.')
    git('commit', '-qm', 'c')
    sha = git('rev-parse', '--short', 'HEAD').stdout.strip()
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    return root, sha


class TheWordsSayWhichMain(unittest.TestCase):
    def tmp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        return Path(folder)

    def test_the_commit_and_its_date_are_named_and_the_words_end_with_the_fetch(self):
        root, sha = repo('2026-11-26')
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        said = ceilings_test.compared_with(root)
        self.assertIn('commit %s of 2026-11-26' % sha, said)
        self.assertTrue(said.endswith('if main has moved since, run: git fetch origin main'), said)

    def test_a_failure_carries_the_problems_first_and_those_words_after_and_a_pass_says_nothing(self):
        root, sha = repo('2026-11-25')
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        said = ceilings_test.said_with_main(
            ['the core ceiling here (22500) is higher than the one on main (21900)'], root
        )
        self.assertTrue(said.startswith('the core ceiling here (22500)'), said)
        self.assertTrue(
            re.search(r'commit %s of 2026-11-25; if main has moved since, run: git fetch origin main$' % sha, said)
        )
        self.assertEqual(ceilings_test.said_with_main([], root), '')

    def test_a_checkout_with_no_main_says_so_and_still_names_the_fetch(self):
        empty = self.tmp()
        subprocess.run(['git', '-C', str(empty), 'init', '-q'], check=True)
        said = ceilings_test.compared_with(empty)
        self.assertIn('no origin/main here', said)
        self.assertTrue(said.endswith('git fetch origin main'), said)

    def test_the_real_comparison_fails_with_the_problem_and_then_the_words_about_main(self):
        """The test that holds the ceilings against main, run as it is against a main whose core ceiling is lower
        than the tree's: what it fails with is the problem, and then which main it was compared with."""
        lower = '5. words\n   - core: Ceiling decided: 100 lines, by us, in a review, because it was.\n6. more\n'
        words = (
            'compared with main at commit abc1234 of 2026-01-01; if main has moved since, run: git fetch origin main'
        )
        real = ceilings_test.Ceilings('test_no_ceiling_is_higher_than_the_one_main_states')
        result = unittest.TestResult()
        with mock.patch.object(ceilings_test, 'main_contributing', lambda: lower):
            with mock.patch.object(ceilings_test, 'compared_with', lambda root=None: words):
                real.run(result)
        self.assertEqual(len(result.failures), 1, (result.failures, result.errors, result.skipped))
        said = result.failures[0][1]
        self.assertIn('the core ceiling here', said)
        self.assertIn(words, said)
        self.assertLess(said.index('the core ceiling here'), said.index(words))


if __name__ == '__main__':
    unittest.main()
