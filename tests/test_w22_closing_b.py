"""A new home keeps the old master document as history, in words: moved, not copied twice, not lost, and said."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import newhome
from test_w22_newhome import Project


class TheOldMasterDocument(Project):
    def test_it_is_moved_to_the_old_way_folder_with_its_words_and_said(self):
        got = self.make()
        moved = self.target / 'docs' / 'history' / 'old-way' / 'PRD.md'
        self.assertEqual(moved.read_text(), 'the old master\n')  # its words, unchanged
        self.assertFalse((self.target / 'docs' / 'program' / 'PRD.md').exists())  # the kit's own place is left free
        self.assertEqual(got['left_out']['docs/program/PRD.md'], 'master')
        self.assertIn('  the old master document is kept as history in ' + newhome.HISTORY + 'PRD.md', self.said)
        self.assertEqual(
            self.src.joinpath('docs/program/PRD.md').read_text(), 'the old master\n'
        )  # the old folder as it was

    def test_a_line_before_the_copy_says_how_many_files_and_that_it_may_take_a_minute(self):
        self.make()
        line = [x for x in self.said if x.startswith('Copying the ')]
        self.assertEqual(len(line), 1, self.said)
        self.assertIn('11 files of the commit', line[0])  # the files the commit holds
        self.assertIn('may take a minute', line[0])
        self.assertTrue(self.said[0].startswith('The copy needs about'))  # the disk it needs, before anything is made
        self.assertEqual(self.said[1], line[0])  # then this, before the list of what is left out


if __name__ == '__main__':
    unittest.main()
