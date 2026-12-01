"""A red main gets one urgent card, and the landing of that card's own spec (a new version, still red) does not open
a second one. Through the machine pass."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project, manifest
from sfk import mergejob, selfreport


class RedMainOneCard(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'test -f ok.txt'}, files=FEATURE)

    def machine(self):
        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def cards(self):
        return [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]

    def test_the_cards_own_spec_landing_on_a_still_red_main_opens_no_second_card(self):
        self.machine()
        self.machine()
        (card,) = self.cards()
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))  # still red
        for _ in range(4):
            self.machine()
        self.assertEqual(len(self.cards()), 1)  # a new version, the same failure
        self.p.pr(n, {'ok.txt': 'ok\n'})
        for _ in range(6):
            self.machine()
            if n in self.p.landed():
                break
        self.assertIn(n, self.p.landed())

    def test_a_version_nobody_tested_belongs_to_the_run_of_red(self):
        self.machine()
        self.machine()
        (card,) = self.cards()
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.p.main_commit('a person fixes a typo in a doc', {'docs/x.md': 'typo fixed\n'})  # two land between passes
        for _ in range(4):
            self.machine()
        self.assertEqual(len(self.cards()), 1)

    def test_the_run_of_red_does_not_reach_back_into_history_nobody_tested(self):
        for i in range(5):
            self.p.main_commit('old work %d' % i, {'old/f%d.txt' % i: 'x\n'})  # from before the factory: never tested
        self.p.main_commit('the change that breaks main', {'src/breaks.txt': 'y\n'})
        self.machine()
        self.machine()
        (card,) = self.cards()
        self.assertIn('src/breaks.txt', card['body'])  # the card's paths are the first failing version's own files
        self.assertNotIn('none named', card['body'])

    def test_a_red_after_a_green_is_a_new_failure_whether_or_not_the_old_card_was_closed(self):
        self.machine()
        self.machine()
        self.assertEqual(len(self.cards()), 1)
        self.p.main_commit('a person fixes main by hand', {'ok.txt': 'ok\n'})  # the card is left open
        self.machine()
        self.p.main_commit('main breaks again, for another reason', {'ok.txt': None})
        for _ in range(3):
            self.machine()
        self.assertEqual(len(self.cards()), 2)  # not blocked by the old open card, and its paths are its own


if __name__ == '__main__':
    unittest.main()
