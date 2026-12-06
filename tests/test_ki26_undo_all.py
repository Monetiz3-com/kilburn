"""KI-26: one command undoes what set-up wrote: `factory fresh uninstall --undo all` shows the list, asks one typed
word, removes each item the kit can show it made (each verified as before), and leaves the commands for what lives
on GitHub or beside the project to the owner, printed and never run."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_16 as going
from freshstart import uninstall


class UndoEverythingInOneCommand(unittest.TestCase):
    def setUp(self):
        self.case = going.Going('go_back')
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def removable(self):
        return [i for i in self.case.items() if i.sure and i.path is not None]

    def test_all_shows_the_list_asks_once_and_removes_what_the_kit_can_show_it_made(self):
        before = self.removable()
        self.assertTrue(before)  # set-up wrote files the kit can remove
        code, text, asked = self.case.go_back('all')
        self.assertEqual(code, 0, text)
        self.assertEqual(asked.call_count, 1)  # one typed word for the whole removal
        self.assertEqual(asked.call_args[0][1], 'all')
        self.assertIn('These %d items will be removed' % len(before), text)
        self.assertLess(text.index('These %d items will be removed' % len(before)), text.index('Removing'))
        self.assertEqual(self.removable(), [])  # nothing left that the kit can show it made

    def test_what_is_on_github_is_left_to_the_owner_as_commands_and_is_not_run(self):
        _, text, _ = self.case.go_back('all')
        self.assertIn('Left for you', text)
        self.assertIn('GitHub was not looked at', text)  # asked of nothing here: the commands are the owner's to run

    def test_the_list_alone_changes_nothing_and_a_wrong_word_removes_nothing(self):
        before = self.case.tree()
        self.case.go_back()
        self.assertEqual(self.case.tree(), before)
        with mock.patch('sfk.common.owner_asks', side_effect=uninstall.FactoryError('Nothing was done')):
            from freshstart import command

            with self.assertRaises(uninstall.FactoryError):
                command.going_back('all', self.case.root, self.case.cfg, None)
        self.assertEqual(self.case.tree(), before)

    def test_all_is_the_owners_and_is_refused_inside_an_agents_run(self):
        before = self.case.tree()
        code, _, asked = self.case.go_back('all', agent=True)
        self.assertNotEqual(code, 0)
        self.assertEqual((self.case.tree(), asked.called), (before, False))

    def test_all_without_a_terminal_removes_nothing(self):
        import os
        import subprocess
        import sys
        from pathlib import Path

        before = self.case.tree()
        factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        r = subprocess.run(
            [sys.executable, str(factory), 'fresh', 'uninstall', '--undo', 'all'],
            cwd=str(self.case.root),
            env=dict(os.environ, HOME=str(self.case.home)),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.case.tree(), before)

    def test_a_skill_the_owner_edited_is_not_removed_by_all(self):
        folder = self.case.home / '.claude' / 'skills'
        found = sorted(folder.glob('factory-flow-*/SKILL.md')) or sorted(
            (self.case.root / '.claude' / 'skills').glob('factory-flow-*/SKILL.md')
        )
        self.assertTrue(found)
        mine = found[0]
        mine.write_text(mine.read_text() + '\nmy own line\n')
        self.case.go_back('all')
        self.assertIn('my own line', mine.read_text())  # not exactly what the kit wrote: it stays

    def test_one_removal_that_fails_midway_leaves_the_others_done_and_is_named(self):
        real, calls = uninstall.undo, []

        def flaky(item):
            calls.append(item.slot)
            if len(calls) == 2:
                raise PermissionError('denied')  # the disk refuses one removal
            return real(item)

        with mock.patch.object(uninstall, 'undo', flaky):
            code, text, _ = self.case.go_back('all')
        self.assertEqual(code, 1, text)
        self.assertIn('not removed: ', text)
        self.assertGreater(len(calls), 2)  # the ones after it were still tried
        self.assertLess(len(self.removable()), len(calls))  # and went


if __name__ == '__main__':
    unittest.main()
