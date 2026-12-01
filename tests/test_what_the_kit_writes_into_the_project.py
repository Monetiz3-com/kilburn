"""Every file the kit writes inside the owner's project goes through `filesafe.write`: no link is followed, no file with
a second name is written, a file that changed while the owner answered is not overwritten, a read-only file is not
replaced, and no failure leaves a temporary file or a raw error behind."""

import os
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from chatstart import filesafe, namegroups
from test_w22_fs_42 import factory, project

from sfk.common import FactoryError


def tree(test):
    t = tempfile.TemporaryDirectory()
    test.addCleanup(t.cleanup)
    return Path(t.name)


class FilesafeWrites(unittest.TestCase):
    def setUp(self):
        self.root = tree(self)
        (self.root / 'docs').mkdir()

    def test_a_file_with_a_second_name_is_not_written(self):
        (self.root / 'docs/a.md').write_text('mine')
        os.link(self.root / 'docs/a.md', self.root / 'docs/b.md')
        with self.assertRaises(FactoryError) as e:
            filesafe.write(self.root, 'docs/a.md', 'new')
        self.assertIn('nothing was written', str(e.exception))
        self.assertEqual((self.root / 'docs/b.md').read_text(), 'mine')

    def test_a_folder_that_is_a_link_out_of_the_project_is_not_written_through(self):
        out = tree(self)
        os.symlink(out, self.root / 'docs/history')
        with self.assertRaises(FactoryError):
            filesafe.write(self.root, 'docs/history/old-plan/x.md', 'new')
        self.assertEqual(list(out.iterdir()), [])

    def test_a_file_that_is_a_link_is_not_overwritten(self):
        out = tree(self)
        (out / 'f').write_text('theirs')
        os.symlink(out / 'f', self.root / 'docs/f')
        with self.assertRaises(FactoryError):
            filesafe.write(self.root, 'docs/f', 'new')
        self.assertEqual((out / 'f').read_text(), 'theirs')

    def test_a_file_that_changed_after_it_was_read_is_not_written(self):
        p = self.root / 'docs/PRD.md'
        p.write_bytes(b'one\n')
        p.write_bytes(b'two\n')  # the owner saved it while the question was open
        with self.assertRaises(FactoryError) as e:
            filesafe.write(self.root, 'docs/PRD.md', b'new', expect=b'one\n')
        self.assertIn('the file changed while you answered: nothing was written; run it again', str(e.exception))
        self.assertEqual(p.read_bytes(), b'two\n')
        self.assertEqual([x.name for x in (self.root / 'docs').iterdir()], ['PRD.md'])  # no temp left

    def test_a_file_that_is_what_was_read_is_written(self):
        p = self.root / 'docs/PRD.md'
        p.write_bytes(b'one\n')
        filesafe.write(self.root, 'docs/PRD.md', b'new', expect=b'one\n')
        self.assertEqual(p.read_bytes(), b'new')

    def test_a_read_only_file_is_not_replaced(self):
        p = self.root / 'docs/f.md'
        p.write_text('mine')
        p.chmod(0o444)
        with self.assertRaises(FactoryError) as e:
            filesafe.write(self.root, 'docs/f.md', 'new')
        self.assertIn('not writable: nothing written', str(e.exception))
        self.assertEqual(p.read_text(), 'mine')

    def test_the_kits_own_read_only_copy_may_be_replaced_when_it_says_so(self):
        p = self.root / 'docs/f.md'
        p.write_text('mine')
        p.chmod(0o444)
        filesafe.write(self.root, 'docs/f.md', 'new', readonly_ok=True)
        self.assertEqual((p.read_text(), p.stat().st_mode & 0o777), ('new', 0o444))

    def test_a_folder_in_the_place_of_the_temporary_name_gets_one_sentence(self):
        (self.root / 'docs/f.md.kit-tmp').mkdir()
        with self.assertRaises(FactoryError) as e:
            filesafe.write(self.root, 'docs/f.md', 'new')
        self.assertIn('is a folder', str(e.exception))
        self.assertNotIn('Errno', str(e.exception))

    def test_a_name_too_long_for_the_suffix_gets_one_sentence(self):
        name = 'x' * 250 + '.md'
        with self.assertRaises(FactoryError) as e:
            filesafe.write(self.root, 'docs/' + name, 'new')
        self.assertIn('too long for the kit to add its temporary suffix', str(e.exception))
        self.assertNotIn('Errno', str(e.exception))

    def test_a_failure_between_the_temporary_file_and_the_rename_leaves_no_temporary_file(self):
        from unittest import mock

        with mock.patch.object(os, 'replace', side_effect=OSError(28, 'No space left on device')):
            with self.assertRaises(FactoryError) as e:
                filesafe.write(self.root, 'docs/f.md', 'new')
        self.assertIn('nothing written', str(e.exception))
        self.assertEqual(list((self.root / 'docs').iterdir()), [])


class TheNoteInTheOldFolder(unittest.TestCase):
    def test_a_note_file_with_a_second_name_is_not_written_even_with_a_yes(self):
        from freshstart import steps

        old, other = tree(self), tree(self)
        (other / 'theirs').write_text('theirs')
        os.link(other / 'theirs', old / steps.NOTE)
        with self.assertRaises(FactoryError):
            steps.note(old, tree(self), lambda *a: 'y', lambda *a: None)
        self.assertEqual((other / 'theirs').read_text(), 'theirs')


class TheOwnRepositoryLink(unittest.TestCase):
    def test_dot_segments_and_an_encoded_slash_do_not_make_another_place_the_own_repository(self):
        for link in (
            'https://github.com/o/widgets/../../other/x',
            'https://github.com/o/widgets%2f..%2f..%2fother/x',
            'https://github.com/o/widgets/%2e%2e/%2e%2e/other',
        ):
            self.assertFalse(namegroups.own_repo(link, 'o/widgets'), link)
        self.assertTrue(namegroups.own_repo('https://github.com/o/widgets/issues/3', 'o/widgets'))
        self.assertTrue(namegroups.own_repo('https://github.com/o/widgets/./issues', 'o/widgets'))


class OldplanTakeWritesOnlyThroughFilesafe(unittest.TestCase):
    def setUp(self):
        self.t = tree(self)
        self.p = project(str(self.t / 'p'))
        (self.p / 'old' / 'plan.md').write_text('# Plan\n\n- Users can pay.\n- Users can search.\n')
        self.out = tree(self)

    def take(self):
        return factory(self.p, 'oldplan', 'take', str(self.p / 'old' / 'plan.md'))

    def test_a_history_folder_that_is_a_link_out_gets_nothing_and_says_so(self):
        (self.p / 'docs/history').symlink_to(self.out)
        code, text = self.take()
        self.assertEqual(code, 1, text)
        self.assertIn('Nothing was stored', text)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_an_old_plan_folder_that_is_a_link_out_gets_nothing(self):
        (self.p / 'docs/history').mkdir()
        (self.p / 'docs/history/old-plan').symlink_to(self.out)
        code, text = self.take()
        self.assertEqual(code, 1, text)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_ids_json_that_is_a_link_is_not_overwritten_and_nothing_else_is_stored(self):
        (self.p / 'docs/history/old-plan').mkdir(parents=True)
        (self.out / 'theirs').write_text('theirs')
        (self.p / 'docs/history/old-plan/ids.json').symlink_to(self.out / 'theirs')
        code, text = self.take()
        self.assertEqual(code, 1, text)
        self.assertEqual((self.out / 'theirs').read_text(), 'theirs')
        self.assertFalse((self.p / 'docs/history/old-plan/plan.md').exists())  # looked at before the first write

    def test_the_stored_copy_with_a_second_name_is_not_written(self):
        (self.p / 'docs/history/old-plan').mkdir(parents=True)
        (self.out / 'plan.md').write_text('theirs')
        os.link(self.out / 'plan.md', self.p / 'docs/history/old-plan/plan.md')
        code, text = self.take()
        self.assertEqual(code, 1, text)
        self.assertEqual((self.out / 'plan.md').read_text(), 'theirs')

    def test_plan_ids_writes_nothing_through_a_link_in_the_functional_folder(self):
        (self.p / 'docs/plan').mkdir(parents=True)
        (self.p / 'docs/plan/functional').symlink_to(self.out)
        code, text = factory(self.p, 'plan', 'ids', str(self.p / 'old' / 'plan.md'))
        self.assertEqual(code, 1, text)
        self.assertEqual(list(self.out.iterdir()), [])

    def make_ids(self):
        from planning import requirement_ids

        src = self.p / 'old' / 'plan.md'
        with self.assertRaises(FactoryError) as e:
            requirement_ids.make_ids(str(self.p), str(src), lambda *a: None)
        return str(e.exception)

    def test_the_master_file_that_is_a_link_is_not_written_by_make_ids(self):
        (self.out / 'theirs').write_bytes((self.p / 'docs/program/PRD.md').read_bytes())  # the kit's own text
        (self.p / 'docs/program/PRD.md').unlink()
        (self.p / 'docs/program/PRD.md').symlink_to(self.out / 'theirs')
        before = (self.out / 'theirs').read_bytes()
        self.assertIn('is a link', self.make_ids())
        self.assertEqual((self.out / 'theirs').read_bytes(), before)

    def test_the_sidecar_that_is_a_link_is_not_written_by_make_ids(self):
        (self.p / 'docs/plan/functional').mkdir(parents=True)
        (self.out / 'theirs').write_text('{"units": []}')
        (self.p / 'docs/plan/functional/plan.ids.json').symlink_to(self.out / 'theirs')
        self.assertIn('is a link', self.make_ids())
        self.assertEqual((self.out / 'theirs').read_text(), '{"units": []}')

    def test_the_old_ids_file_that_is_a_link_is_not_written_by_keep_itself(self):
        from chatstart import planconvert

        (self.p / 'docs/history/old-plan').mkdir(parents=True)
        (self.p / 'docs/history/old-plan/ids.json').symlink_to(self.out / 'theirs')
        src = self.p / 'old' / 'plan.md'
        with self.assertRaises(FactoryError):
            planconvert.keep(str(self.p), src, src.read_text(), src.read_text(), True, lambda *a: None)
        self.assertFalse((self.out / 'theirs').exists())

    def test_a_plain_run_still_stores_the_copy_read_only_and_the_ids(self):
        code, text = self.take()
        self.assertEqual(code, 0, text)
        kept = self.p / 'docs/history/old-plan'
        self.assertEqual((kept / 'plan.md').stat().st_mode & 0o777, 0o444)
        self.assertTrue((kept / 'ids.json').is_file())
        self.assertEqual(code, self.take()[0])  # a second run replaces the read-only copy
        self.assertFalse(list(kept.glob('*.kit-tmp')))


if __name__ == '__main__':
    unittest.main()
