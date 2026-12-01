"""A lesson line carries its reason, "because <what it protects>", and one without is refused. A rule whose
reason is narrower or wider than the rule was the commonest way rules went wrong in the earlier projects."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_learn
from test_mergejob import FEATURE, README_TEXT, PlanAndLessonsPRs

from repo_helpers import Project
from sfk import learn

WITH = (
    '- Next time I see a missing header, I will check the CSV first, because the export breaks without it. '
    '(seen: #1; fired: 0; real: 0)'
)
WITHOUT = '- Next time I see a missing header, I will check the CSV first. (seen: #1; fired: 0; real: 0)'


class TheCheck(unittest.TestCase):
    def test_a_line_with_a_reason_is_in_the_agreed_form(self):
        self.assertEqual(learn.lessons_problems(WITH + '\n'), [])

    def test_a_line_with_no_reason_is_refused_and_says_what_to_add(self):
        out = learn.lessons_problems(WITHOUT + '\n')
        self.assertEqual(len(out), 1)
        self.assertIn('because', out[0])
        self.assertIn('reason', out[0])

    def test_an_empty_reason_is_no_reason(self):
        out = learn.lessons_problems(WITH.replace('the export breaks without it', ' ') + '\n')
        self.assertEqual(len(out), 1)


class TheMergeJobsGrade(unittest.TestCase):
    def project(self):
        return Project(
            {'owner_approval': 'every', 'owners': ['the-owner']},
            files=dict(FEATURE, **{'README.md': README_TEXT}),
        )

    def test_a_lessons_change_with_a_line_that_has_no_reason_is_refused(self):
        p = self.project()
        p.pr('2.l', PlanAndLessonsPRs.lessons(None, [WITHOUT + '\n']))
        self.assertIn('no reason', p.run()[0][0])

    def test_a_lessons_change_with_a_reason_waits_for_the_owner(self):
        p = self.project()
        p.pr('2.l', PlanAndLessonsPRs.lessons(None, [WITH + '\n']))
        self.assertIn('waiting for approvals', p.run()[0][0])


class TheProposal(unittest.TestCase):
    setUp, miss, propose, lines = (getattr(test_learn.Learn, n) for n in ('setUp', 'miss', 'propose', 'lines'))

    def test_a_proposed_line_carries_a_reason(self):
        self.miss(1, 'out of scope: src/a.py is outside the paths of task 1')
        self.miss(2, 'out of scope: src/b.py is outside the paths of task 2')
        (line,) = self.lines(self.propose()[0])
        self.assertIn(', because ', line)
        self.assertEqual(learn.lessons_problems(line + '\n'), [])


if __name__ == '__main__':
    unittest.main()
