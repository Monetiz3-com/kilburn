"""On a Mac every temporary folder and many home folders are reached through a link (`/var` is `/private/var`), so one
project folder has two names. A guard that compares paths must call both names one folder, and must still refuse a link
inside the project and a file that is outside it."""

import os
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import planconvert
from freshstart import reads, uninstall


class Outside(unittest.TestCase):
    def setUp(self):
        real = Path(tempfile.mkdtemp()).resolve()
        self.link = Path(str(real) + '-link')
        os.symlink(real, self.link)
        self.addCleanup(self.link.unlink)
        (real / 'project').mkdir()
        (real / 'elsewhere').mkdir()
        for name in ('project/plan.md', 'elsewhere/other.md'):
            (real / name).write_text('x\n')
        self.real, self.root = real / 'project', self.link / 'project'

    def test_a_file_of_the_project_is_inside_by_either_name_of_the_folder(self):
        for root in (self.root, self.real):
            for src in (self.root / 'plan.md', self.real / 'plan.md'):
                self.assertEqual(planconvert.outside(root, src), '', (root, src))

    def test_a_file_that_is_not_in_the_project_is_outside_by_either_name(self):
        for src in (self.link / 'elsewhere' / 'other.md', self.real.parent / 'elsewhere' / 'other.md'):
            self.assertIn('outside the project folder', planconvert.outside(self.root, src))

    def test_a_link_inside_the_project_is_still_refused_however_the_folder_is_named(self):
        os.symlink(self.real.parent / 'elsewhere', self.real / 'jump')
        os.symlink(self.real / 'plan.md', self.real / 'copy.md')
        for src in (self.root / 'jump' / 'other.md', self.real / 'jump' / 'other.md', self.root / 'copy.md'):
            self.assertIn('goes through a link', planconvert.outside(self.root, src), src)

    def test_two_loosenings_are_on_purpose_a_link_that_leads_back_to_the_project_and_another_name_of_it(self):
        os.symlink(self.real, self.real / 'again')  # a link inside the project that is the project
        elsewhere_name = self.real.parent / 'elsewhere' / 'to-project'
        os.symlink(self.real, elsewhere_name)  # another name of the project, from outside it
        for src in (self.real / 'again' / 'plan.md', elsewhere_name / 'plan.md'):
            self.assertEqual(planconvert.outside(self.root, src), '', src)  # it is the project's own file

    def test_the_going_back_check_of_a_path_holds_by_either_name_of_the_folder_and_still_refuses_a_link_or_a_way_out(
        self,
    ):
        (self.real / 'sub').mkdir()
        (self.real / 'sub' / 'f').write_text('x')
        os.symlink(self.real.parent / 'elsewhere', self.real / 'jump')
        for base in (self.root, self.real):
            for p in (self.real / 'sub' / 'f', self.root / 'sub' / 'f'):
                self.assertTrue(uninstall.inside(p, base), (p, base))
            self.assertFalse(uninstall.inside(self.real / 'jump' / 'other.md', base))  # a link on the way
            self.assertFalse(uninstall.inside(self.real.parent / 'elsewhere' / 'other.md', base))  # outside it
            self.assertFalse(uninstall.inside(self.real / 'sub' / '..' / '..' / 'x', base))  # a way out


class AFolderOutsideTheTree(unittest.TestCase):
    def test_the_secret_file_a_read_outside_the_tree_would_open_is_named_by_a_path_that_leads_to_it(self):
        # a Mac's temporary folder is a link: the work area is named through it, the folder walked by its real name; a
        # path made from the two names pointed nowhere, and a guard that cannot find the file lets the read through
        real = Path(tempfile.mkdtemp()).resolve()
        link = Path(str(real) + '-link')
        os.symlink(real, link)
        self.addCleanup(link.unlink)
        (real / 'work').mkdir()
        (real / 'copy').mkdir()
        (real / 'copy' / '.npmrc').write_text('//r.example/:_auth' + 'Token=abc123' + 'def456\n')
        cwd = str(link / 'work')
        found = reads.outside(['../copy'], cwd, lambda p: p.endswith('.npmrc'))
        self.assertEqual(len(found), 1, found)
        self.assertTrue(os.path.samefile(os.path.join(cwd, found[0]), real / 'copy' / '.npmrc'), found)
        # the guard matches what the command typed (`../copy`) against it as text: one spelling, or the read goes on
        self.assertEqual(found, ['../copy/.npmrc'])


if __name__ == '__main__':
    unittest.main()
