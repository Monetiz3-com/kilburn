"""A project with history gets no practice default and is told why; what set-up costs is said before the owner's yes:
how many times the tests run and, for a very large project, the disk the work areas take."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older
from test_chat_words_in_setup import Setup

from helpers import sh
from sfk.common import FactoryError


class WithHistory(Setup):
    def history(self, n=5):
        for i in range(n):
            (self.root / ('note%d.txt' % i)).write_text('x\n')
            sh('git', 'add', '-A', cwd=self.root)
            sh('git', 'commit', '-q', '-m', 'work %d' % i, cwd=self.root)

    def mode_prompts(self):
        return [q for q in self.asked if q.startswith('Is this a practice project or real work?')]

    def test_a_project_with_history_has_no_default_and_is_told_why_where_it_is_asked(self):
        self.history()
        with self.assertRaises(FactoryError):  # Enter at the mode question is no answer
            self.by_hand([('Write it', 'y')])
        self.assertIn(older.NO_DEFAULT, self.said())
        self.assertNotIn('[practice]', self.mode_prompts()[0])
        self.assertEqual(len(self.mode_prompts()), 3)  # asked again, never filled in
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_the_owner_who_types_practice_goes_on_and_a_new_project_keeps_its_default(self):
        self.history()
        self.by_hand([('Is this a practice', 'practice'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.written()['mode'], 'practice')
        self.setUp()
        self.by_hand([('Write it', 'y'), ('Send the', 'n')])  # one commit: a practice folder
        self.assertNotIn(older.NO_DEFAULT, self.said())
        self.assertIn('[practice]', self.mode_prompts()[0])

    def test_the_number_of_test_runs_is_said_before_the_write_question(self):
        self.by_hand([('Write it', 'n')])
        said = self.said()
        self.assertIn('set-up runs your tests up to %d times' % older.RUNS, said)
        self.assertLess(said.index('set-up runs your tests'), said.index('nothing written'))

    def test_a_very_large_project_is_told_the_disk_its_work_areas_take_and_a_small_one_is_not(self):
        (self.root / 'big.bin').write_bytes(b'x' * 3000)
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'big', cwd=self.root)
        self.by_hand([('Write it', 'n')])
        self.assertNotIn('work areas is a copy', self.said())
        self.lines.clear()
        with mock.patch.object(older, 'BIG_TREE', 1000):
            self.by_hand([('Write it', 'n')])
        self.assertIn('Each of up to 2 work areas is a copy of them', self.said())
        self.assertFalse((self.root / '.factory').exists())  # said before any is made, and nothing was made

    def test_the_summary_lists_each_file_set_up_would_write(self):
        self.by_hand([('Write it', 'n')])
        self.assertIn('What I would write:', self.said())
        self.assertIn('docs/plan/requirement.md', self.said())


if __name__ == '__main__':
    unittest.main()
