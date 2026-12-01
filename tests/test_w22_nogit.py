"""With git not found on the computer, `fresh` and set-up both stop at the start with the one sentence of the check
of the computer, and nothing is asked or written (the entries an owner types, run with git taken off the path)."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck

from helpers import repo_with_origin

FACTORY = str(Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py')


class GitMissing(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.empty = tempfile.mkdtemp()  # a path with no program in it: no git

    def typed(self, *args):
        env = {'PATH': self.empty, 'FACTORY_ROOT': str(self.root), 'HOME': self.empty}
        r = subprocess.run([sys.executable, '-B', FACTORY, *args], env=env, input='', capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_fresh_stops_with_the_sentence_before_it_looks(self):
        for args in (('fresh', '--look'), ('fresh', '--yes')):
            code, said = self.typed(*args)
            self.assertNotEqual(code, 0, args)
            self.assertIn(precheck.SAY['git missing'], said, args)
            self.assertIn('Nothing was asked or written', said, args)
            self.assertNotIn('What I found', said, args)

    def test_set_up_stops_with_the_sentence_before_any_question(self):
        code, said = self.typed('setup')
        self.assertNotEqual(code, 0)
        self.assertIn(precheck.SAY['git missing'], said)
        self.assertNotIn('is not a git repository', said)  # not the wrong cause, "no history"
        self.assertFalse((Path(self.root) / '.factory').exists())

    def test_with_git_on_the_path_the_stop_is_not_said(self):
        env = dict(os.environ, FACTORY_ROOT=str(self.root))
        r = subprocess.run(
            [sys.executable, '-B', FACTORY, 'fresh', '--look'], env=env, input='', capture_output=True, text=True
        )
        self.assertNotIn(precheck.SAY['git missing'], r.stdout + r.stderr)


class GitThatDoesNotWork(unittest.TestCase):
    """A git that is found and then does not run, or ends with an error, is not a git with no history."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def typed(self, code, *args):
        bin_dir = Path(tempfile.mkdtemp())
        (bin_dir / 'git').write_text('#!/bin/sh\nexit %d\n' % code)
        (bin_dir / 'git').chmod(0o755)
        env = {'PATH': str(bin_dir), 'FACTORY_ROOT': str(self.root), 'HOME': str(bin_dir)}
        r = subprocess.run([sys.executable, '-B', FACTORY, *args], env=env, input='', capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_a_git_that_cannot_run_or_fails_stops_fresh_and_set_up_with_its_own_sentence(self):
        for code in (126, 1):
            for args in (('fresh', '--look'), ('fresh', '--yes'), ('setup',)):
                status, said = self.typed(code, *args)
                self.assertNotEqual(status, 0, (code, args))
                self.assertIn('git does not work on this computer', said, (code, args))
                self.assertIn('ended with code %d' % code, said, (code, args))
                self.assertIn('Nothing was asked or written', said, (code, args))
                self.assertNotIn('What I found', said, (code, args))  # no look, no "folder is empty"
                self.assertNotIn('is not a git repository', said, (code, args))


if __name__ == '__main__':
    unittest.main()
