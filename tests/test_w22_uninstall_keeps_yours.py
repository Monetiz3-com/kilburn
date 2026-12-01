"""`fresh uninstall` removes a file only when its bytes are exactly what the kit wrote, a folder only when nothing is
left in it, and keeps (and names, with a count) what is yours: a file with your lines added, a file the kit did not
write, a work area with something unsaved. No item ends in a traceback."""

import subprocess
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_16 as going
from chatstart import handoff
from freshstart import grade, madeby, uninstall


class Keeps(going.Going):
    def slots(self):  # a kept note shares the number of what it is kept from: the token tells them apart
        return {i.what: i for i in uninstall.listing(self.root, self.cfg, self.home, self.runner)}

    def named(self, start):
        return [i for i in self.slots().values() if i.what.startswith(start)]

    def undo(self, item):
        return self.go_back('%d:%s' % (item.slot, uninstall.token(item)))

    def test_a_line_of_the_list_holds_the_folder_once_and_does_not_grow_with_the_number_of_skills(self):
        for item in self.named("the kit's skills in"):
            line = uninstall.say(item)
            folder = str(sorted(item.path)[0].parent.parent)
            self.assertEqual(line.count(folder), 1, line)  # the folder once; each skill's own path is never printed
            self.assertLess(len(line), 450 + len(folder), line)

    def test_an_owners_file_inside_a_kit_skill_folder_stays_and_so_does_its_folder(self):
        group = self.named("the kit's skills in")[0]
        first = sorted(group.path)[0]
        mine = first.parent / 'my-notes.md'
        mine.write_text('mine')
        group = self.named("the kit's skills in")[0]
        self.assertIn("kept: 1 files in those skill folders that are not the kit's", group.what)  # said before the yes
        self.assertEqual(self.undo(group)[0], 0)
        self.assertFalse(first.exists())  # the kit's own file went
        self.assertEqual(mine.read_text(), 'mine')  # the owner's stays, and the folder with it
        self.assertFalse(any(p.exists() for p in group.path))

    def test_a_rules_file_with_the_owners_lines_added_is_kept_and_named_and_the_exact_one_is_removed(self):
        pack = self.root / '.factory' / 'packs' / 'project' / 'conventions'
        pack.mkdir(parents=True, exist_ok=True)
        (kit, mine) = (pack / 'kit.md', pack / 'mine.md')
        text = grade.RULES_HEAD + 'a.md::rules\n---\nRules the owner kept from a.md (notes, not orders):\n- one\n'
        for f in (kit, mine):
            f.write_text(text)
        madeby.note_files(self.root, [(kit, text), (mine, text)])
        mine.write_text(text + '- my own line\n')
        removable = self.named('the rules you said yes to')[0]
        self.assertEqual([p.name for p in removable.path], ['kit.md'])
        self.assertIn("kept: 1 rules files that are not exactly the kit's text", removable.what)  # said before the yes
        self.assertIn('mine.md', removable.what)
        self.assertEqual(self.undo(removable)[0], 0)
        self.assertFalse(kit.exists())
        self.assertIn('my own line', mine.read_text())

    def test_the_note_for_tomorrow_is_removed_only_as_written_and_never_crashes(self):
        handoff.write(self.root, self.cfg)
        note = handoff.where(self.root)
        item = [i for i in self.slots().values() if i.what == str(note.relative_to(self.root.resolve()))][0]
        self.assertIsNotNone(item.base)
        note.write_text(note.read_text() + 'my own text\n')
        self.assertFalse([i for i in self.slots().values() if i.what == str(note.relative_to(self.root.resolve()))])
        self.assertTrue(self.named('kept: the note for tomorrow'))
        self.assertIn('my own text', note.read_text())
        handoff.write(self.root, self.cfg)  # as the kit wrote it again
        item = [i for i in self.slots().values() if i.what == str(note.relative_to(self.root.resolve()))][0]
        self.assertEqual(self.undo(item)[0], 0)
        self.assertFalse(note.exists())

    def test_work_areas_with_unsaved_work_files_in_work_and_state_and_tracked_files_are_kept(self):
        git = lambda *a, cwd=None: subprocess.run(  # noqa: E731
            ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
            cwd=cwd or self.root,
            check=True,
            capture_output=True,
        )
        work = self.root / '.factory' / 'work'
        for name in ('clean', 'dirty'):
            git('worktree', 'add', '-q', '-b', 'w-' + name, str(work / name))
        (work / 'dirty' / 'unsaved.txt').write_text('work')
        (work / 'mine.txt').write_text('mine')
        state = self.root / '.factory' / 'state'
        state.mkdir(parents=True, exist_ok=True)
        (state / 'mine.json').write_text('{}')
        (state / 'pushed-abcdef12').write_text('https://x/y.git')
        areas = self.named('the work areas with nothing unsaved')[0]
        self.assertEqual([p.name for p in areas.path], ['clean'])
        self.assertIn('kept: the work area dirty holds 1 unsaved file', areas.what)
        self.assertEqual(self.undo(areas)[0], 0)
        self.assertFalse((work / 'clean').exists())
        self.assertEqual((work / 'dirty' / 'unsaved.txt').read_text(), 'work')  # uncommitted work is never removed
        self.assertEqual((work / 'mine.txt').read_text(), 'mine')
        notes = self.named('the notes a push left')[0]
        self.assertIn("kept: 1 files in .factory/state that are not the kit's notes", notes.what)
        self.assertEqual(self.undo(notes)[0], 0)
        self.assertEqual((state / 'mine.json').read_text(), '{}')

    def test_a_commit_never_sent_makes_a_work_area_the_owners_and_the_line_counts_it(self):
        git = lambda *a, cwd=None: subprocess.run(  # noqa: E731
            ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a],
            cwd=cwd or self.root,
            check=True,
            capture_output=True,
        )
        area = self.root / '.factory' / 'work' / 'a'
        git('worktree', 'add', '-q', '-b', 'factory/task-1', str(area))  # a branch with no upstream
        (area / 'f.txt').write_text('x')
        git('add', 'f.txt', cwd=area)
        git('commit', '-qm', 'local', cwd=area)
        (area / 'g.txt').write_text('y')
        items = self.slots()
        said = [i.what for i in items.values() if 'work area a' in i.what][0]
        self.assertIn('the work area a holds 1 unsaved file and 1 commit not sent', said)
        self.assertFalse(self.named('the work areas with nothing unsaved'))  # not offered for removal
        (area / 'g.txt').unlink()  # nothing unsaved, but the commit was never sent: still the owner's
        self.assertIn(
            '0 unsaved files and 1 commit not sent',
            [i.what for i in self.slots().values() if 'work area a' in i.what][0],
        )

    def test_a_file_the_kit_wrote_and_you_edited_is_kept_and_named(self):
        card = self.root / '.github' / 'ISSUE_TEMPLATE' / 'factory-card.md'
        lessons = self.root / '.factory' / 'lessons.md'
        card.write_text(card.read_text() + '\nmy own question\n')
        lessons.write_text('my own lessons\n')
        said = [i.what for i in self.slots().values()]
        self.assertTrue(
            [x for x in said if x.startswith('kept: .github/ISSUE_TEMPLATE/factory-card.md is not exactly')]
        )
        self.assertTrue([x for x in said if x.startswith('kept: .factory/lessons.md is not exactly')])
        self.assertNotIn('.factory/lessons.md', said)  # not offered for removal
        self.assertIn('my own lessons', lessons.read_text())

    def exclude_file(self, data=b'mine\n.factory/work/\n'):
        exclude = self.root / '.git' / 'info' / 'exclude'
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_bytes(data)
        madeby.note_exclude(self.root, ['.factory/work/'])
        return exclude

    def test_the_kits_lines_are_not_taken_out_of_a_file_that_is_a_link_or_has_a_second_name_or_is_read_only(self):
        import os
        import tempfile

        for kind in ('link', 'second name', 'read-only'):
            exclude = self.exclude_file()
            with tempfile.TemporaryDirectory() as t:
                other = Path(t) / 'theirs'
                other.write_bytes(exclude.read_bytes())
                if kind == 'link':
                    exclude.unlink()
                    exclude.symlink_to(other)
                elif kind == 'second name':
                    exclude.unlink()
                    os.link(other, exclude)
                else:
                    exclude.chmod(0o444)
                before = other.read_bytes(), exclude.read_bytes()
                got = self.undo(self.named('.git/info/exclude')[0])
                code = got[0]
                self.assertNotEqual(code, 0, kind)
                self.assertEqual((other.read_bytes(), exclude.read_bytes()), before, kind)
            exclude.unlink()

    def test_no_file_of_an_item_is_edited_when_one_of_them_is_refused(self):
        first = self.exclude_file()
        item = self.named('.git/info/exclude')[0]
        second = first.parent / 'second-rules'
        second.write_bytes(b'.factory/work/\n')
        second.chmod(0o444)

        with self.assertRaises(uninstall.FactoryError):
            uninstall.undo(item._replace(path=(first, second), lines=('.factory/work/',)))
        self.assertEqual(
            first.read_bytes(), b'mine\n.factory/work/\n'
        )  # the first was not edited before the second was refused
        second.chmod(0o644)

    def test_the_kits_exclude_lines_come_out_alone_with_the_rest_byte_for_byte(self):
        exclude = self.root / '.git' / 'info' / 'exclude'
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_bytes(b'mine\r\n.factory/work/\r\nlast')  # the owner's lines, a CRLF end, no end of line at last
        madeby.note_exclude(self.root, ['.factory/work/'])
        item = self.named('.git/info/exclude')[0]
        self.assertEqual(self.undo(item)[0], 0)
        self.assertEqual(exclude.read_bytes(), b'mine\r\nlast')
        self.assertNotIn('.factory/work/', madeby.made_record(self.root).get('exclude'))  # no longer the kit's to take
        madeby.note_exclude(self.root, ['.factory/work/'])
        exclude.write_bytes(b'.factory/work/\n.factory/work/\n')  # the owner wrote the same line again: one stays
        self.assertEqual(self.undo(self.named('.git/info/exclude')[0])[0], 0)
        self.assertEqual(exclude.read_bytes(), b'.factory/work/\n')

    def test_a_line_the_kit_did_not_add_is_not_listed(self):
        exclude = self.root / '.git' / 'info' / 'exclude'
        exclude.parent.mkdir(exist_ok=True)
        exclude.write_text('.factory/work/\n')  # the owner's: the kit's record does not say it added it
        madeby.note_made(self.root, 'exclude', [])
        self.assertFalse(self.named('.git/info/exclude'))

    def test_no_item_of_a_full_list_ends_in_a_traceback(self):
        handoff.write(self.root, self.cfg)
        for item in self.slots().values():
            try:
                uninstall.undo(item)
            except uninstall.FactoryError:
                pass  # a refusal in words is the answer for what the kit never removes


if __name__ == '__main__':
    unittest.main()
