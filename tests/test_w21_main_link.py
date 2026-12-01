"""A project whose main already holds a link that leaves the project is not graded change by change in the change's
words: the refusal says it is main's own link and what to do, and `doctor` names it up front."""

import copy
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from repo_helpers import Project, commit_all, git_, manifest


class MainsOwnLink(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.p = Project()
        self.p.main_commit('cfg', manifest('T1', ['src/**'], 'true'))

    def link_on_main(self, target):
        root = self.p.root
        git_(root, 'checkout', '-q', 'main')
        (root / 'docs').mkdir(exist_ok=True)
        os.symlink(target, str(root / 'docs' / 'outside.md'))
        commit_all(root, 'a link on main')
        git_(root, 'push', '-q', 'origin', 'main')

    def test_a_change_is_refused_in_mains_words_and_not_the_changes(self):
        self.link_on_main('/etc/hostname')
        self.p.pr('T1', {'src/feature.txt': 'x'})
        lines, out = self.p.run()
        said = ' '.join(lines + out + [c['body'] for c in self.p.gh.comments(1)])
        self.assertNotIn('merged', said)
        self.assertIn("this project's main holds a link that leaves the project: docs/outside.md", said)
        self.assertIn('replace it with a copy or remove it', said)

    def test_doctor_names_it_before_any_job(self):
        self.link_on_main('/etc/hostname')
        said = []
        setup.check_setup(copy.deepcopy(CFG), said.append, self.p.root)
        self.assertTrue(any(x.startswith('PROBLEM this project') and 'docs/outside.md' in x for x in said), said)

    def test_a_link_inside_the_project_is_not_named(self):
        self.link_on_main('../README.md')
        said = []
        setup.check_setup(copy.deepcopy(CFG), said.append, self.p.root)
        self.assertFalse(any('holds a link' in x for x in said))


if __name__ == '__main__':
    unittest.main()
