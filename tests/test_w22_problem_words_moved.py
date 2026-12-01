"""One problem of `factory plan check` as the owner reads it, character for character: what happened, what it means and
what to do, with the file and the line in brackets at the end of the first sentence when the problem names them."""

import unittest

import _paths  # noqa: F401

from planning import problemwords

AFTER = ' The factory opens no work from a plan with a problem. Fix it in the plan, then check the plan again.'


class ProblemWords(unittest.TestCase):
    def test_a_problem_that_names_a_file_and_a_line_says_them_in_brackets(self):
        self.assertEqual(
            problemwords.in_words('plans/w1.json:3: two tasks share the id T1.'),
            'The plan has a problem: two tasks share the id T1 (plans/w1.json, line 3).' + AFTER,
        )

    def test_a_problem_that_names_none_says_what_happened_only(self):
        self.assertEqual(
            problemwords.in_words('no file named here'), 'The plan has a problem: no file named here.' + AFTER
        )

    def test_a_problem_of_two_lines_keeps_them_and_the_line_number_is_the_first(self):
        self.assertEqual(
            problemwords.in_words('w.json:12: first line\nsecond line.'),
            'The plan has a problem: first line\nsecond line (w.json, line 12).' + AFTER,
        )

    def test_the_file_is_what_comes_before_the_last_colon_pair(self):
        self.assertEqual(
            problemwords.in_words('x:y:1: not a line number'),
            'The plan has a problem: not a line number (x:y, line 1).' + AFTER,
        )

    def test_a_line_that_is_not_in_the_form_is_said_whole(self):
        self.assertEqual(problemwords.in_words(' leading:4: odd '), 'The plan has a problem:  leading:4: odd.' + AFTER)


if __name__ == '__main__':
    unittest.main()
