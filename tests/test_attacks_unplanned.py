"""Unplanned work was switched off unless the owner knew a setting. Set-up switches it on for a new project
and says so; during adoption of an existing one it stays off until the cut-over."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_unplanned import CARD, Unplanned
from test_wizard import NINE, NineQuestions

from sfk import flow


class SetUpSwitchesItOn(unittest.TestCase):
    setUp, written = NineQuestions.setUp, NineQuestions.written

    def go(self, **answers):
        from onboarding import wizard

        from fake import FakeGitHub

        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, checks_on='computer', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return '\n'.join(lines)

    def test_a_new_project_gets_it_and_is_told(self):
        said = self.go(project='new')
        self.assertIs(self.written()['sort_cards'], True)
        self.assertIn('work nobody planned', said)

    def test_an_existing_project_does_not_get_it_before_the_cut_over(self):
        self.go(project='existing')
        self.assertFalse(self.written().get('sort_cards'))


class DuringAdoptionItStaysOff(unittest.TestCase):
    setUp, world, tick = (getattr(Unplanned, n) for n in ('setUp', 'world', 'tick'))
    person_merges_specs = Unplanned.person_merges_specs

    def test_a_card_is_not_sorted_while_the_project_only_observes(self):
        self.cfg.update(sort_cards=True, adoption='observe')
        self.gh.add_issue(1, CARD)
        w = self.world()
        self.tick(w, 3)
        self.assertNotIn('sorter', w.ran)

    def test_it_sorts_once_the_adoption_is_over(self):
        self.cfg.update(sort_cards=True)
        self.gh.add_issue(1, CARD)
        w = self.world(sorter=lambda text: True)
        self.tick(w, 3)
        self.assertIn('sorter', w.ran)


del flow

if __name__ == '__main__':
    unittest.main()
