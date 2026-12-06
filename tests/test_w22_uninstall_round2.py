"""`factory fresh uninstall` lists only what is there and what the kit's own record says it made, keeps each kind's
number when another goes, undoes the skills as one group, and prints (never runs) the commands for what lives on GitHub
or beside the project."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_16 as going
import test_w22_fs_21 as base
from freshstart import madeby, uninstall

from sfk import plan


class Listing(going.Going):
    def named(self, start):
        return [i for i in self.slots().values() if i.what.startswith(start)]

    def slots(self, gh=None):
        return {i.slot: i for i in uninstall.listing(self.root, self.cfg, self.home, gh or self.runner)}

    def test_a_number_does_not_move_when_another_item_is_undone(self):
        before = self.slots()
        card = [s for s, i in before.items() if i.what == '.github/ISSUE_TEMPLATE/factory-card.md'][0]
        self.assertEqual(self.go_back('%d:%s' % (card, uninstall.token(before[card])))[0], 0)
        after = self.slots()
        self.assertNotIn(card, after)
        self.assertEqual({s: i.what for s, i in before.items() if s != card}, {s: i.what for s, i in after.items()})

    def test_the_working_folders_go_with_what_is_in_them_and_the_empty_folder_and_exclude_lines_are_listed(self):
        runs = self.root / '.factory' / 'runs'
        turn = runs / '7' / 'turn-1'
        turn.mkdir(parents=True)
        for name in ('meta.json', 'agent.log'):
            (turn / name).write_text('x')
        (runs / '7' / 'builder.log').write_text('x')  # a role's log
        (runs / 'github-errors.log').write_text('x')
        (turn / 'notes.log').write_text('mine')  # a file named like a log, in a run's folder: not the runner's
        (runs / '7' / 'notes.log').write_text('mine')
        (runs / 'mine.json').write_text('{}')
        exclude = self.root / '.git' / 'info' / 'exclude'
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text('my-own-line\n.factory/work/\n')
        items = self.slots()
        work = [i for i in items.values() if i.what.startswith("the kit's own working files")][0]
        self.assertIn('runs', work.what)
        self.assertEqual(self.go_back('%d:%s' % (work.slot, uninstall.token(work)))[0], 0)  # no "not empty"
        for gone in (turn / 'meta.json', turn / 'agent.log', runs / '7' / 'builder.log', runs / 'github-errors.log'):
            self.assertFalse(gone.exists(), gone)  # the runner's own files went
        for yours in (turn / 'notes.log', runs / '7' / 'notes.log', runs / 'mine.json'):
            self.assertEqual(yours.read_text()[:1] in 'm{', True, yours)  # yours stayed, and their folders with them
        self.assertIn("3 files in the runner's folders that are not its logs", work.what)
        lines = [i for i in self.slots().values() if i.what.startswith('.git/info/exclude')][0]
        self.assertEqual(self.go_back('%d:%s' % (lines.slot, uninstall.token(lines)))[0], 0)
        self.assertEqual(exclude.read_text(), 'my-own-line\n')  # the kit's line goes, yours stays
        listed = {i.what for i in self.slots().values()}
        self.assertNotIn('.factory/', listed)  # yours is in it: no undo that ends in "Directory not empty"
        self.assertTrue([w for w in listed if w.startswith('kept: .factory/ holds') and 'notes.log' in w], listed)

    def test_the_skills_are_one_item_with_one_undo_and_another_projects_stay(self):
        group = [i for i in self.slots().values() if i.what.startswith("the kit's skills in")]
        self.assertEqual(len(group), 1)
        (a, b) = sorted(group[0].path)[:2]
        self.assertEqual(self.go_back('%d:%s' % (group[0].slot, uninstall.token(group[0])))[0], 0)
        self.assertFalse(a.exists() or b.exists())
        self.assertFalse([i for i in self.slots().values() if i.what.startswith("the kit's skills in")])

    def test_the_records_folder_is_one_item_with_count_and_size_and_is_never_removed_by_the_kit(self):
        store = self.root / self.cfg['approval_store']  # beside the project
        store.mkdir(parents=True, exist_ok=True)
        (store / 'a').write_text('x' * 2000)
        (store / 'b').write_text('y')
        item = [i for i in self.slots().values() if i.what.startswith('your records of what you approved')][0]
        self.assertIn('(2 files, 2 KB)', item.what)
        self.assertIn('rm -r', item.undo)
        with self.assertRaises(uninstall.FactoryError):
            uninstall.undo(item)
        self.assertTrue((store / 'a').exists())

    def test_open_cards_and_task_branches_are_counted_with_a_printed_command_and_never_removed(self):
        self.runner.add_issue(20, 'a card')
        self.runner.add_issue(21, 'a card')
        self.runner.open_pr(1, author=self.cfg['accounts']['builder'])  # the kit's builder opened task/1
        self.runner.pushed['task/1'] = {}
        items = {i.what.split(' (')[0]: i for i in self.slots().values()}
        cards, branches = items['the open cards'], items['the task branches']
        self.assertIn('(2)', cards.what)
        self.assertIn('gh issue close 20', cards.undo)
        self.assertIn('git push origin --delete task/1', branches.undo)
        for item in (cards, branches):
            with self.assertRaises(uninstall.FactoryError):
                uninstall.undo(item)
        before = self.runner.issues_.copy()
        [uninstall.say(i) for i in items.values()]
        self.assertEqual(before, self.runner.issues_)

    def test_the_protection_says_set_by_the_kit_only_when_the_kits_record_says_so(self):
        self.runner.prot = {'required_status_checks': {'contexts': ['mine']}}
        none = [i for i in self.slots().values() if i.what.startswith('the protection')][0]
        self.assertEqual((none.what, none.undo), ('the protection of main', ''))  # no record: may be yours
        uninstall.note_made(self.root, 'protection', {'branch': 'main', 'date': '2026-11-29'})
        said = [i for i in self.slots().values() if i.what.startswith('the protection')][0]
        self.assertEqual(said.what, 'the protection of main: set by the kit on 2026-11-29')
        self.assertIn('gh api -X DELETE', said.undo)

    def test_what_is_not_on_github_is_not_listed_and_with_no_token_it_is_said_once(self):
        listed = [i for i in uninstall.listing(self.root, self.cfg, self.home, None) if i.where == 'github']
        self.assertEqual([uninstall.say(i) for i in listed][0][:30], 'github: GitHub was not looked ')
        self.assertEqual(
            len([i for i in listed if not i.look.startswith('unread') and i.what != 'the page issue #7']), 0
        )
        self.runner.pushed.pop('factory/setup', None)
        names = {i.what for i in self.slots().values()}
        self.assertNotIn('the ref factory/setup', names)  # gone from GitHub: not listed

    def test_the_runner_id_is_one_of_the_kits_ignored_files(self):
        self.assertIn('.factory/runner-id', plan.IGNORE)

    def test_each_item_is_one_line_with_its_own_token_and_its_own_number_and_no_path_is_cut(self):
        items = uninstall.listing(self.root, self.cfg, self.home, self.runner)
        self.assertEqual(len({uninstall.token(i) for i in items}), len(items))  # a token each, even the two skill sets
        removable = [i.slot for i in items if i.look != 'kept' and not i.look.startswith('unread')]
        self.assertEqual(len(removable), len(set(removable)))  # one number each: what is kept is said in its line
        for i in items:
            line = uninstall.say(i)
            self.assertNotIn('\n', line)
            self.assertLess(len(line), 1200, line[:200])
        home_skills = [i for i in items if i.what.startswith("the kit's skills in")]
        self.assertTrue(all(str(self.home) in i.what or str(self.root) in i.what for i in home_skills))  # whole paths

    def test_the_kits_ignore_line_is_listed_only_when_the_kit_wrote_the_file(self):
        self.assertTrue(self.named('.gitignore'))
        files = dict(madeby.made_record(self.root)['files'])
        files.pop('.gitignore')
        madeby.note_made(self.root, 'files', files)  # the project had those lines: the kit wrote nothing there
        self.assertFalse(self.named('.gitignore'))

    def test_local_task_branches_are_named_with_a_printed_command_and_never_removed(self):
        subprocess.run(['git', '-C', str(self.root), 'branch', 'task/1'], check=True, capture_output=True)
        self.runner.open_pr(1, author=self.cfg['accounts']['builder'])  # a pull request of the kit's came from it
        item = self.named('the local task branches')[0]
        self.assertIn('(1)', item.what)
        self.assertEqual(item.undo, 'git branch -d task/1')
        with self.assertRaises(uninstall.FactoryError):
            uninstall.undo(item)

    def test_with_nothing_to_remove_the_closing_line_does_not_name_a_token_and_with_no_login_it_says_how_to_look(self):
        from contextlib import redirect_stdout
        from io import StringIO

        from freshstart import command

        bare = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, bare, ignore_errors=True)
        base.sh('git', 'init', '-q', str(bare))
        said = StringIO()
        with redirect_stdout(said), mock.patch('sfk.common.run', return_value=mock.Mock(returncode=1)):
            command.going_back(None, bare, {}, lambda cfg: self.runner)  # a way to ask, and no login to ask with
        self.assertIn('There is nothing here for the kit to remove.', said.getvalue())
        self.assertNotIn('its token is shown', said.getvalue())
        self.assertIn('run `gh auth login` to let it look', said.getvalue())
        said = StringIO()
        with redirect_stdout(said), mock.patch('sfk.common.run', return_value=mock.Mock(returncode=0)):
            command.going_back(None, self.root, self.cfg, lambda cfg: self.runner)  # logged in: it looks
        self.assertIn('the page issue #', said.getvalue())
        self.assertIn('its token is shown in brackets', said.getvalue())

    def test_two_items_with_the_same_words_and_two_numbers_have_two_tokens(self):
        one = uninstall.Item('home', 'the same words', '', False, slot=3)
        self.assertNotEqual(uninstall.token(one), uninstall.token(one._replace(slot=4)))


if __name__ == '__main__':
    unittest.main()
