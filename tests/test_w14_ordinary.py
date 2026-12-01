"""AD37: after the cut-over the project is an ordinary one, and a card opened by a person with write access counts.
Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import cutover
from test_mergejob import FEATURE, Project

from fake import FakeGitHub
from sfk import page


class AfterTheCutOver(unittest.TestCase):
    def cards_on_the_page(self, finished, author='carol', perm='write'):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project(
            {'project': 'existing', 'adoption': 'enforce', 'lander': 'factory', 'page_issue': 7, 'test_cmd': 'true'},
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.gh.add_issue(9, 'Task: 9\n\nGoal: a thing', labels=('factory',), title='A person opened this', author=author)
        p.gh.perms[author] = perm
        if finished:  # every step of the checklist is recorded as done
            cutover.save(p.gh, p.cfg(), p.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.notes = data['first']
        return [c['n'] for c in data['cards']]

    def test_a_card_a_person_with_write_access_opened_counts_once_the_cut_over_is_done(self):
        self.assertIn(9, self.cards_on_the_page(True))

    def test_the_same_card_is_not_counted_before_the_cut_over_is_done(self):
        self.assertNotIn(9, self.cards_on_the_page(False))

    def test_a_card_opened_by_someone_without_write_access_is_never_counted(self):
        self.assertNotIn(9, self.cards_on_the_page(True, author='mallory', perm='none'))

    def test_the_page_names_a_stranger_s_card_that_is_not_counted_and_how_to_count_it(self):
        self.cards_on_the_page(True, author='mallory', perm='none')
        said = ' '.join(self.notes)
        self.assertIn(
            'because a person without write access opened or edited it, or because that could not be checked', said
        )
        self.assertIn(': #9.', said)
        self.assertIn('a settings change names it (`trusted_cards`), and the owner approves that change', said)

    def test_a_read_of_github_that_fails_does_not_make_the_page_claim_a_stranger_opened_the_card(self):
        from sfk.common import FactoryError

        def fail(self, login):
            raise FactoryError('GitHub is not answering')

        with mock.patch.object(FakeGitHub, 'permission', fail):
            self.cards_on_the_page(True, author='carol', perm='write')
        said = ' '.join(self.notes)
        self.assertIn(': #9.', said)  # left out because it could not be checked, and the words say that too
        self.assertNotIn('opened by a person without write access', said)
        self.assertIn('or because that could not be checked', said)

    def test_the_page_says_nothing_of_it_when_no_card_is_left_out_or_before_the_cut_over(self):
        self.cards_on_the_page(True)
        self.assertNotIn('without write access', ' '.join(self.notes))
        self.cards_on_the_page(False, author='mallory', perm='none')
        self.assertNotIn('without write access', ' '.join(self.notes))


if __name__ == '__main__':
    unittest.main()
