"""A failed staging pauses landings, but the machine's own card for that failure is still graded and landed, and only
that card: the pause is cleared by the version that fixes it. Through the machine pass and the page."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project, manifest
from sfk import mergejob, selfreport


def script(text):
    return 'sh -c %r' % text


class StagingFailed(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'staging_cmd': script('true'),
            'verify_cmd': script('test -f ok.txt'),  # the repair adds this file
            'production_cmd': script('true'),
        }
        self.p = Project(rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def machine(self):
        for pr in self.p.gh.open_prs():  # the runner's gates are on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def cards(self):
        return [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]

    def test_the_card_for_the_failed_staging_lands_alone_and_the_next_version_that_verifies_clears_the_pause(self):
        self.machine()
        self.machine()  # staging failed, was tried once more by itself, failed again: the machine opens its card
        (card,) = self.cards()
        n = str(card['number'])
        page = self.p.gh.issues_[7]['body']
        self.assertIn('paused', page)
        self.assertIn('card %s' % n, page)  # the page says the fix is on its way, and which card it is
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.pr(n, {'ok.txt': 'ok\n'})
        for _ in range(8):
            self.machine()
            if n in self.p.landed():
                break
        self.assertIn(n, self.p.landed())  # the repair landed, though staging had failed
        self.assertNotIn('T1', self.p.landed())  # and nothing else went with it
        self.assertEqual(len(self.cards()), 1)
        for _ in range(3):
            self.machine()
        self.assertIn('T1', self.p.landed())  # staged and verified: the pause is over, the next change lands
        self.assertEqual(len(self.cards()), 1)

    def test_after_main_moves_the_page_still_names_the_card_and_tells_the_owner_to_wait_for_it(self):
        self.machine()
        self.machine()
        (card,) = self.cards()
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        for _ in range(3):
            self.machine()  # the card's own plan is a new version that fails too
        page = self.p.gh.issues_[7]['body']
        self.assertIn('card %s' % n, page)  # main moved, and the page still names the card that is the fix
        self.assertNotIn('tried once more by itself', page)
        self.assertIn("The machine's card %s is the fix" % n, page)  # and the owner is told not to wait on a retry
        (self.p.root / '.factory' / 'page.json').unlink()  # the page the passes wrote is not part of either change
        self.assertEqual(len(self.cards()), 1)

    def test_a_version_nobody_staged_belongs_to_the_run_of_failures(self):
        self.machine()
        self.machine()
        (card,) = self.cards()
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.p.main_commit('a person fixes a typo in a doc', {'docs/x.md': 'typo fixed\n'})  # two land between passes
        for _ in range(4):
            self.machine()
        self.assertEqual(len(self.cards()), 1)
        self.assertIn('card %s' % n, self.p.gh.issues_[7]['body'])

    def test_a_new_failure_after_the_staging_passed_again_opens_a_new_card_even_while_the_old_one_is_open(self):
        self.machine()
        self.machine()
        self.p.main_commit('a person fixes it', {'ok.txt': 'ok\n'})
        self.machine()  # staged and verified: the failure is over, though its card was never closed
        self.p.main_commit('it breaks again', {'ok.txt': None})
        for _ in range(3):
            self.machine()
        self.assertEqual(len(self.cards()), 2)

    def test_a_failed_staging_tried_only_once_opens_no_card(self):
        self.machine()
        self.assertEqual(self.cards(), [])


if __name__ == '__main__':
    unittest.main()
