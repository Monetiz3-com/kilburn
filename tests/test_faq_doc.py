"""docs/FAQ.md answers the questions a sceptical engineer and a non-technical owner ask first. It must hold at least
twenty of them, each answered in a few sentences with a link to where the full answer is, and say near the top that
the kit has not yet run on a real project."""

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

    def test_it_says_first_that_the_kit_is_in_beta_and_has_not_run_on_a_real_project(self):
        top = TEXT.split('\n## ')[0]
        self.assertIn('Kilburn is in beta and has not yet run on a real project', top)
        self.assertNotIn('has not had a real run', TEXT)

    def test_the_safety_answer_keeps_the_guard_the_container_and_what_is_untested(self):
        part = TEXT.split('## Is it safe?')[1].split('\n## ')[0]
        flat = ' '.join(part.split())
        self.assertIn('Start on a practice project', flat)
        self.assertIn('refuses an agent', flat)
        self.assertIn('can get past the guard', flat)
        self.assertIn("only real mode's container is built to stop that", flat)
        self.assertIn('Kilburn is in beta, ready to try on a practice project', ' '.join(TEXT.split()))
        self.assertIn('has not yet been run against a real container tool', flat)


if __name__ == '__main__':
    unittest.main()
