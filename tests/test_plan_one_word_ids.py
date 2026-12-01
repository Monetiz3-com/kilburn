"""A task id is one word: the card the queue opens carries it on a `Wave task:` line that is read back as one word,
so an id with a space would open a new card on every pass. The plan check refuses it, in the plan chat's own words."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_plan_words
from test_plan import task, wave


class AnIdWithASpace(unittest.TestCase):
    lines = test_attacks_plan_words.ThePlanCheckInWords.lines

    def served(self, tid):
        return self.lines(**{'docs/plan/wave-1.json': wave([dict(task('T1', ['R-1', 'R-2']), id=tid)], ['R-1', 'R-2'])})

    def test_a_task_id_with_a_space_is_a_problem_the_plan_check_reports(self):
        found = self.served('T 9')
        self.assertTrue(any('one word' in x for x in found), found)

    def test_the_same_task_with_a_one_word_id_is_not(self):
        self.assertEqual(self.served('T9'), [])


if __name__ == '__main__':
    unittest.main()
