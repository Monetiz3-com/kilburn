"""docs/FAQ.md answers the questions a sceptical engineer and a non-technical owner ask first. It must hold at least
twenty of them, each answered in a few sentences with a link to where the full answer is, and say near the top that
the kit has had no real run."""

import re
import unittest
from pathlib import Path

TEXT = (Path(__file__).resolve().parent.parent / 'docs' / 'FAQ.md').read_text()


class TheQuestions(unittest.TestCase):
    def test_twenty_questions_each_a_question_with_a_short_linked_answer(self):
        parts = re.split(r'(?m)^## ', TEXT)[1:]
        self.assertGreaterEqual(len(parts), 20)
        for part in parts:
            title, answer = part.split('\n', 1)
            self.assertTrue(title.endswith('?'), title)
            self.assertRegex(answer, r'\]\([^)]+\)', title)
            self.assertLessEqual(len(answer.split()), 160, title)

    def test_it_says_first_that_there_has_been_no_real_run(self):
        self.assertIn('has not had a real run', TEXT.split('\n## ')[0])


if __name__ == '__main__':
    unittest.main()
