"""Refusals met on the command line were in file and task-id words (`task 4: needs paths`). Every refusal the
plan chat can show the owner is in the three-part form: what happened, what it means, what to do."""

import copy
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_owner_messages import sentences
from test_plan import PRD, plan_dir, task, wave
from unfit import unfit

from fake import CFG
from helpers import repo_with_origin
from repo_helpers import write
from sfk import plan


class ThePlanCheckInWords(unittest.TestCase):
    def lines(self, **files):
        tmp, root = repo_with_origin()
        self.addCleanup(__import__('shutil').rmtree, str(tmp), True)
        base = plan_dir(**files)
        for f in base.rglob('*'):
            if f.is_file():
                write(root, {str(f.relative_to(base)): f.read_text()})
        out = []
        plan.run(root, dict(copy.deepcopy(CFG), project='existing'), out=out.append)
        return [x for x in out if x.startswith('PROBLEM ')]

    def test_every_problem_is_three_plain_sentences_that_lead_with_words(self):
        bad = self.lines(
            **{
                plan.PRD: PRD.replace('## Later', 'TBD: pricing\n\n## Later'),
                'docs/plan/wave-1.json': wave([task('A', [])], ['R-1', 'R-2']),
            }
        )
        self.assertGreaterEqual(len(bad), 3, bad)
        for line in bad:
            body = line[len('PROBLEM ') :]
            self.assertGreaterEqual(len(sentences(body)), 3, body)
            self.assertFalse(body.lower().startswith(('task ', 'docs/', 'wave')), body)
            self.assertEqual(unfit(body), [], body)

    def test_the_problem_still_names_the_file_and_the_line_in_brackets(self):
        bad = self.lines(**{plan.PRD: PRD.replace('## Later', 'TBD: pricing\n\n## Later')})
        text = ' '.join(bad)
        self.assertIn('docs/program/PRD.md', text)
        self.assertRegex(text, r'line \d+')

    def test_a_clean_plan_has_no_problem(self):
        self.assertEqual(self.lines(), [])


if __name__ == '__main__':
    unittest.main()
