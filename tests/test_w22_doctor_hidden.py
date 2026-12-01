"""Doctor says in one line that the old instruction files the owner agreed to hide are hidden from agents (a work area
is made as an agent's is and checked), or names those that are in it."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import hiding
from onboarding import setup

from fake import CFG
from helpers import repo_with_origin, sh


class TheLine(unittest.TestCase):
    def setUp(self):
        _, self.root = repo_with_origin()
        (self.root / 'CLAUDE.md').write_text('old rules\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), '-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-qm', 'old')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        self.cfg = dict(CFG, main='main', agent_surfaces=['CLAUDE.md'], surface_choice='hidden')

    def lines(self):
        out = []
        setup.doctor(self.cfg, out.append, self.root)
        return [x for x in out if 'old instruction files' in x or 'CLAUDE.md' in x]

    def test_hidden_files_are_said_verified(self):
        self.assertEqual(self.lines(), ['1 old instruction files hidden from agents: verified'])

    def test_a_file_that_is_in_the_work_area_after_all_is_a_problem_naming_it(self):
        with mock.patch.object(hiding, 'lines', lambda hidden: []):  # the one hidden path taken out of the list
            said = self.lines()
        self.assertEqual(len(said), 1)
        self.assertTrue(said[0].startswith('PROBLEM ') and 'CLAUDE.md' in said[0])

    def test_nothing_hidden_nothing_said(self):
        self.cfg['surface_choice'] = 'visible'
        self.assertEqual(self.lines(), [])

    def test_a_new_home_with_no_release_says_so_and_a_setting_alone_does_not_end_it(self):
        from freshstart import words

        self.cfg['surface_choice'] = 'visible'
        self.cfg['new_home'] = True
        out = []
        setup.doctor(self.cfg, out.append, self.root)
        self.assertIn(words.RELEASE_UNSET, out)
        out.clear()
        setup.doctor(dict(self.cfg, release_none=True), out.append, self.root)
        self.assertIn(words.RELEASE_UNSET, out)  # the owner's record ends it: tests/test_w22_fs_21_flow.py


if __name__ == '__main__':
    unittest.main()


class TheSentenceNamesWhatCameAlong(unittest.TestCase):
    def test_a_new_home_that_kept_a_hosted_workflow_names_it_and_one_that_kept_none_does_not(self):
        from pathlib import Path

        from freshstart import newhome, words

        _, root = repo_with_origin()
        wf = root / '.github' / 'workflows'
        wf.mkdir(parents=True)
        (wf / 'ci.yml').write_text('on: push\njobs: {}\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), '-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-qm', 'ci')
        head = sh('git', '-C', str(root), 'rev-parse', 'HEAD').strip()
        for kept, name in (((), 'plain'), (('.github/workflows/ci.yml',), 'kept')):
            home = Path(root.parent) / name
            newhome.make(str(root), head, str(home), keep_workflows=kept, out=lambda *a: None)
            said = words.release_unset(home)
            self.assertIn('nothing the kit knows of goes live', said)
            self.assertEqual('.github/workflows/ci.yml' in said, bool(kept), name)
            self.assertEqual('came along' in said, bool(kept), name)
