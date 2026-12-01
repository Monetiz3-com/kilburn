"""The two marker lines the owner said yes to in their own master document stay when set-up ends well, and go back
when it stops: through the real set-up and the real clean-up at its end."""

import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_set_ups_endings import ANSWERS, Project

from sfk import plan
from sfk.common import FactoryError

OURS = '# Our own requirements\n\nThe app must be fast.\n'


class TheOwnersYesToTheMarkerLines(Project):
    def start(self):
        self.project({plan.PRD: OURS})
        self.doc = Path(self.root) / plan.PRD

    def go(self, **answers):
        with (
            mock.patch('sfk.common.need_terminal', lambda *a, **k: None),
            mock.patch('builtins.input', lambda *a: ''),  # no heading: the end of the file
            mock.patch.object(wizard.setup, 'doctor', lambda *a, **k: 0),
        ):
            return self.set_up(**answers)

    def test_the_lines_are_in_the_file_when_set_up_ends_well_and_the_plan_commands_go_on(self):
        self.start()
        code, said = self.go()
        self.assertEqual(code, 0, said)
        self.assertEqual(plan.master_collision(self.root), '', said)  # the markers are there: nothing is in the way
        self.assertNotIn('did not touch them', said)  # the two lines are set-up's own write, not news about a change
        self.assertIn(plan.REQ_BEGIN, self.doc.read_text())
        self.assertIn(plan.REQ_END, self.doc.read_text())

    def test_a_set_up_that_stops_takes_them_back_with_the_rest(self):
        self.start()
        with mock.patch.object(wizard.publishing, 'publish', side_effect=FactoryError('GitHub is not answering')):
            code, said = self.go()
        self.assertEqual(self.doc.read_text(), OURS)  # as it was: nothing in the project was kept
        self.assertIn('Nothing in your project was kept', said)

    def test_a_set_up_refused_in_the_interview_after_the_yes_takes_the_lines_back_and_says_so(self):
        self.start()
        said = []
        with (
            mock.patch('sfk.common.need_terminal', lambda *a, **k: None),
            mock.patch('builtins.input', lambda *a: ''),
            mock.patch.object(wizard.setup, 'doctor', lambda *a, **k: 0),
            self.assertRaises(FactoryError),
        ):
            wizard.run(
                self.root,
                ask=input,
                out=said.append,
                answers=dict(ANSWERS, reviewer=ANSWERS['builder'], project='existing'),
                env={},
                prove=lambda *a: [],
            )
        self.assertEqual(self.doc.read_text(), OURS)  # as it was
        self.assertTrue(any('taken back' in x and 'master document' in x for x in said), said)


if __name__ == '__main__':
    unittest.main()
