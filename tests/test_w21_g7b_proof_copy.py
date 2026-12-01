"""G-7b: the copy a gate is proved in is a git repository like the project, so a suite that needs git passes the proof
of a healthy project, and what set-up shows the owner of a truly failing proof is not withheld on the owner's own
screen (a secret still is), while anything posted still goes through the withholding."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_gate_proof import PY_PROJECT, write

from fake import CFG
from sfk import gates, leaks

PATH = '/' + 'Users' + '/alice/shop/app.py'  # a person's own path and host, written in pieces: no file holds one
HOST = 'alice' + '.local'
TESTS = 'python3 -m unittest discover -s tests'
NEEDS_GIT = 'git rev-parse HEAD > /dev/null && git describe --tags > /dev/null && ' + TESTS


def sh(root, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_COMMITTER_NAME='t')
    env.update(GIT_AUTHOR_EMAIL='t@users.noreply.github.com', GIT_COMMITTER_EMAIL='t@users.noreply.github.com')
    return subprocess.run(['git', '-C', str(root)] + list(args), check=True, capture_output=True, text=True, env=env)


class TheCopyIsARepository(unittest.TestCase):
    def project(self, test_cmd, committed=True, tag=True):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(d), True))
        write(d, PY_PROJECT)
        if committed:
            sh(d, 'init', '-q', '-b', 'main')
            sh(d, 'add', '-A')
            sh(d, 'commit', '-q', '-m', 'first')
            if tag:
                sh(d, 'tag', 'v1.2.0')
        return d, dict(CFG, test_cmd=test_cmd, test_timeout_minutes=2)

    def test_a_suite_that_reads_the_head_and_a_tag_passes_the_proof_of_a_healthy_project(self):
        d, cfg = self.project(NEEDS_GIT)
        self.assertEqual(gates.prove_gate(d, cfg), [])

    def test_a_project_that_is_not_a_repository_yet_is_proved_with_one_commit_of_its_files(self):
        d, cfg = self.project('git rev-parse HEAD > /dev/null && ' + TESTS, committed=False)
        self.assertEqual(gates.prove_gate(d, cfg), [])

    def test_the_copy_is_the_projects_files_as_they_are_with_the_projects_own_history_and_the_project_is_untouched(
        self,
    ):
        d, cfg = self.project(NEEDS_GIT)
        (d / 'notes.txt').write_text('not committed\n')

        def state():
            return sh(d, 'status', '--porcelain').stdout, sh(d, 'show-ref').stdout, sh(d, 'worktree', 'list').stdout

        before = state()
        seen = d.parent / ('seen-%s' % d.name)
        self.addCleanup(lambda: seen.unlink() if seen.exists() else None)
        cmd = '%s && git status --porcelain > %s && git describe --tags >> %s' % (TESTS, seen, seen)
        self.assertEqual(gates.prove_gate(d, dict(cfg, test_cmd=cmd)), [])
        said = seen.read_text()
        self.assertIn('?? notes.txt', said)  # as in the project: there and not committed
        self.assertIn('v1.2.0', said)  # a build that reads its version from a tag finds it
        self.assertEqual(state(), before)  # the proof changed nothing in the project's own repository

    def test_without_the_repository_the_same_suite_fails_only_in_the_copy(self):
        d, cfg = self.project(NEEDS_GIT)
        original = gates._repository
        gates._repository = lambda root, dest: None
        self.addCleanup(lambda: setattr(gates, '_repository', original))
        self.assertIn('fail on your project as it is', gates.prove_gate(d, cfg)[0])


class WhatTheOwnerSees(unittest.TestCase):
    SECRET = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'

    def failing(self, line):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(d), True))
        write(d, PY_PROJECT)
        return gates.prove_gate(d, dict(CFG, test_cmd="echo '%s'; exit 1" % line, test_timeout_minutes=2))[0]

    def test_a_path_and_a_name_in_the_failure_are_shown_on_the_owners_own_screen(self):
        shown = self.failing('FAIL: %s line 4: AssertionError for %s' % (PATH, HOST))
        self.assertIn(PATH, shown)
        self.assertIn(HOST, shown)
        self.assertNotIn('withheld', shown)

    def test_a_secret_in_the_failure_is_still_withheld_there(self):
        shown = self.failing('token %s rejected' % self.SECRET)
        self.assertNotIn(self.SECRET, shown)
        self.assertIn(leaks.SECRET_WITHHELD, shown)

    def test_what_is_posted_goes_through_the_withholding_all_the_same(self):
        shown = self.failing('FAIL: %s line 4' % PATH)
        self.assertEqual(leaks.safe(shown, 400), '(withheld: names or paths)')  # the pack-change comment's own line
        self.assertNotIn(PATH, leaks.withhold(shown))  # and every body the GitHub client sends


if __name__ == '__main__':
    unittest.main()
