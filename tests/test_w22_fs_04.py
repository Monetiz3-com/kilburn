"""The project's own git hooks are listed in plain words and offered as checks: a hook that is not a sample is
listed, accepting it puts it among the project's checks, and a project with none is told nothing."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import githooks
from test_chat_words_in_setup import Setup

from helpers import sh


class TheProjectsOwnGitHooks(Setup):
    def hooks(self):
        folder = self.root / '.git' / 'hooks'
        folder.mkdir(exist_ok=True)
        for name, body, mode in (
            ('pre-commit', 'exit 0\n', 0o755),
            ('pre-push.sample', 'exit 0\n', 0o755),  # a sample is not a hook
            ('commit-msg', 'exit 0\n', 0o644),  # not runnable: not a hook that runs
        ):
            (folder / name).write_text(body)
            (folder / name).chmod(mode)

    def test_a_hook_is_listed_and_a_sample_and_a_file_that_cannot_run_are_not(self):
        self.hooks()
        self.assertEqual(githooks.find(self.root), ['.git/hooks/pre-commit'])
        self.by_hand([('Keep these among', 'n'), ('Write it', 'y'), ('Send the', 'n')])
        said = self.said()
        self.assertIn(githooks.SAYS, said)
        self.assertIn('  .git/hooks/pre-commit', said)
        self.assertNotIn('pre-push.sample', said)
        self.assertNotIn(
            'sh .git/hooks/pre-commit', self.written().get('project_checks', [])
        )  # not kept: the owner said no

    def test_accepting_it_puts_it_among_the_checks_through_the_answer_that_exists(self):
        self.hooks()
        self.by_hand([('Keep these among', 'y'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['project_checks'][0], 'sh .git/hooks/pre-commit')  # then the gate's own command

    def test_a_folder_the_project_names_for_its_hooks_is_listed_beside_the_git_folders_own(self):
        self.hooks()  # a real hook in the git folder
        (self.root / 'tools' / 'hooks').mkdir(parents=True)
        (self.root / 'tools' / 'hooks' / 'pre-push').write_text('exit 0\n')
        (self.root / 'tools' / 'hooks' / 'pre-push').chmod(0o755)
        sh('git', 'config', 'core.hooksPath', 'tools/hooks', cwd=self.root)  # a hooks path under a configured name
        self.assertEqual(sorted(githooks.find(self.root)), ['.git/hooks/pre-commit', 'tools/hooks/pre-push'])

    def test_a_project_with_no_hook_is_told_nothing(self):
        self.by_hand([('Write it', 'n')])
        self.assertNotIn(githooks.SAYS, self.said())
        self.assertFalse([q for q in self.asked if q.startswith('Keep these among')])


if __name__ == '__main__':
    unittest.main()
