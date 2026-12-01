"""A second set-up run in a project that already has the kit's files, with a formatter that rewrites them: the
working copy is left as set-up found it, so the owner's `git pull` goes through and set-up never names its own
leftovers as changes of the owner's."""

import json
import subprocess
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_set_ups_endings import ANSWERS, Project

from repo_helpers import commit_all, git_, write
from sfk.common import FactoryError

FORMAT = (
    'import json,sys\nfor p in sys.argv[1:]:\n    d=json.load(open(p))\n'
    "    open(p,'w').write(json.dumps(d,indent=4)+'\\n')\n"
)


def status(root):
    return subprocess.run(
        ['git', 'status', '--porcelain', '-uall'], cwd=str(root), capture_output=True, text=True
    ).stdout


class ASecondRunLeavesTheWorkingCopyAsItFoundIt(Project):
    def test_what_changed_while_set_up_ran_is_said_and_never_touched(self):
        self.project({'mine.txt': 'committed\n', 'notes.txt': 'committed\n'})
        write(self.root, {'mine.txt': 'the owner edited this\n'})  # unsaved, before set-up starts

        def doctor_while_the_owner_works(*a, **k):  # a file edited and a file made while set-up runs
            self.leave()
            return 0

        with mock.patch.object(wizard.setup, 'doctor', doctor_while_the_owner_works):
            code, said = self.set_up(doctor='y')
        self.assertEqual(code, 0, said)
        self.assertEqual(status(self.root), ' M mine.txt\n M notes.txt\n?? stray.txt\n')  # all three survive
        self.assertEqual((self.root / 'notes.txt').read_text(), 'set-up rewrote this\n')
        self.assertEqual((self.root / 'stray.txt').read_text(), 'and made this\n')
        self.assertIn('These changed while set-up ran, and I did not touch them: notes.txt, stray.txt.', said)
        self.assertNotIn('mine.txt.', said.split('did not touch them:')[1])  # what was the owner's before is not news

    def test_a_path_noted_before_something_else_writes_it_goes_back_to_the_text_it_had(self):
        from onboarding.install import Journal

        self.project({'kept.txt': 'committed\n'})
        write(self.root, {'kept.txt': 'the owner changed it, unsaved\n'})
        journal = Journal(self.root)
        for name in ('kept.txt', 'new/made.txt'):
            journal.note(self.root / name)
        write(self.root, {'kept.txt': 'something else wrote this\n', 'new/made.txt': 'and this\n'})
        journal.undo()
        self.assertEqual((self.root / 'kept.txt').read_text(), 'the owner changed it, unsaved\n')  # not git's text
        self.assertFalse((self.root / 'new').exists())  # a file it made, and the folder it made, are gone

    def test_the_command_the_gate_runs_is_the_one_offered_to_stay_green(self):
        self.project({'run-tests.sh': 'echo ok\n'})
        code, said = self.set_up(project='existing', test_cmd='sh run-tests.sh')
        self.assertEqual(code, 0, said)
        pushed = self.builder.pushed[self.builder.created_prs[0]['head']]
        cfg = json.loads(pushed['.factory/config.json'])
        self.assertEqual((cfg['test_cmd'], cfg['project_checks']), ('sh run-tests.sh', ['sh run-tests.sh']))

    def test_a_test_tool_the_files_do_not_show_is_asked_for_and_the_answer_is_kept(self):
        self.project({'run-tests.sh': 'echo ok\n', 'main.rb': 'puts 1\n'})
        code, said = self.set_up(project='existing', test_cmd='sh run-tests.sh', gate_profile='python-pytest')
        self.assertEqual(code, 0, said)
        pushed = self.builder.pushed[self.builder.created_prs[0]['head']]
        self.assertEqual(json.loads(pushed['.factory/config.json'])['gate_profile'], 'python-pytest')
        self.assertNotIn('runs as a Python unittest project', said)

    def test_a_name_that_is_no_test_tool_is_refused_in_words(self):
        self.project({'run-tests.sh': 'echo ok\n', 'main.rb': 'puts 1\n'})
        with self.assertRaises(FactoryError) as why:
            self.set_up(project='existing', test_cmd='sh run-tests.sh', gate_profile='rspec')
        self.assertIn('answer one of: ', str(why.exception))

    def test_the_first_three_lines_of_doctor_are_the_summary_and_the_count_is_true(self):
        import re

        from test_set_ups_endings import cli

        self.project({'package.json': '{"scripts":{"test":"jest"}}\n', 'a.js': 'x\n'})
        with mock.patch.object(wizard, 'signed_in_login', return_value='olive'):
            wizard.run(
                self.root,
                ask=input,
                out=lambda x: None,
                answers=dict(ANSWERS, project='existing', test_cmd='npm test', doctor='n'),
                env={},
                prove=lambda *a: [],
                gh=(self.runner, self.builder),
            )
        got = cli(self.root, 'doctor').stdout.splitlines()
        self.assertTrue(got[0].startswith('Doctor found '), got[:3])
        self.assertTrue(got[2].startswith('A line that begins with PROBLEM'), got[:3])
        said = re.search(r'found (\d+) problem', got[0])
        self.assertTrue(said, got[0])
        self.assertEqual(int(said.group(1)), sum(x.startswith('PROBLEM') for x in got[3:]))
        self.assertTrue(got[1].startswith('Deal with them in the order'), got[:3])

    def test_a_file_an_earlier_run_left_that_holds_what_the_kit_wrote_is_not_called_the_owners(self):
        from freshstart import madeby

        self.project({'notes.txt': 'committed\n'})
        write(self.root, {'notes.txt': 'the kit wrote this\n'})  # left in the working copy before this run starts
        madeby.note_files(self.root, [(self.root / 'notes.txt', 'the kit wrote this\n')])
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        self.assertEqual(status(self.root), '', "the earlier run's leftover went back to what git holds")
        self.assertNotIn('hold changes of yours', said)

    def leave(self):
        write(self.root, {'notes.txt': 'set-up rewrote this\n', 'stray.txt': 'and made this\n'})

    def bring_and_pull(self):
        branch = self.builder.created_prs[0]['head']
        merger = self.tmp / 'github-side'
        git_(self.tmp, 'clone', '-q', git_(self.root, 'remote', 'get-url', 'origin'), str(merger))
        for name, text in self.builder.pushed[branch].items():
            write(merger, {name: text})
        commit_all(merger, 'merge the settings pull request')
        git_(merger, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'pull', '--ff-only', '-q', 'origin', 'main')


if __name__ == '__main__':
    unittest.main()
