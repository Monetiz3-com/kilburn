"""The queue's reason for a task that waits for a card that was closed and did not land says what is known: the
factory's own mark (stage done) with its change not on main, the account GitHub names as the closer (a person, or an
account of the factory), or that GitHub did not say. It never says "by hand", which nothing here knows."""

import unittest

import test_queue as queued


class WhatTheQueueKnowsOfAClosedCard(unittest.TestCase):
    setUp = queued.Queue.setUp
    wave = queued.Queue.wave
    run_queue = queued.Queue.run_queue
    open_cards = queued.Queue.open_cards

    def why(self):
        self.run_queue()
        lines = self.run_queue()
        self.assertNotIn((3, 'w1/c'), self.open_cards())
        return next(x for x in lines if 'w1/c' in x)

    def test_a_card_closed_by_someone_else_names_them_and_says_they_are_not_the_factorys(self):
        self.run_queue()
        self.gh.close_issue(1, by='a-person')
        said = self.why()
        self.assertIn('closed by a-person, not one of the factory', said)
        self.assertNotIn('by hand', said)

    def test_a_card_closed_by_an_account_of_the_factory_says_so(self):
        self.run_queue()
        self.gh.close_issue(1)  # as the runner's own account
        said = self.why()
        self.assertIn("closed by the factory's account", said)
        self.assertNotIn('by hand', said)

    def test_a_card_marked_done_and_closed_by_the_factory_says_its_change_is_not_on_main(self):
        self.run_queue()
        self.gh.issues_[1]['labels'].append({'name': 'stage/done'})
        self.gh.close_issue(1)  # the factory's own account
        said = self.why()
        self.assertIn('the factory closed it as done, but its change is not on main', said)
        self.assertNotIn('by hand', said)

    def test_a_done_label_does_not_make_a_persons_closing_the_factorys(self):
        self.run_queue()
        self.gh.issues_[1]['labels'].append({'name': 'stage/done'})  # anyone with triage may set it
        self.gh.close_issue(1, by='a-person')
        said = self.why()
        self.assertIn('marked done (stage/done) and closed by a-person, not one of the factory', said)
        self.assertNotIn('the factory closed it', said)

    def test_a_done_label_with_no_closer_to_read_says_that_github_did_not_say(self):
        self.run_queue()
        self.gh.issues_[1]['labels'].append({'name': 'stage/done'})
        self.gh.issues_[1]['state'] = 'closed'
        self.assertIn('marked done (stage/done) and GitHub did not say who closed it', self.why())

    def test_the_newest_closing_is_the_one_that_counts_after_a_reopen(self):
        self.run_queue()
        self.gh.close_issue(1, by='a-person')
        self.gh.reopen_issue(1)
        self.gh.close_issue(1)  # the factory's account, last
        self.assertIn("closed by the factory's account", self.why())

    def test_each_account_of_the_factory_is_read_as_the_factorys(self):
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger='bot-merge')
        for key in ('builder', 'reviewer', 'merger'):
            with self.subTest(account=key):
                self.setUp()
                self.cfg['accounts'] = dict(self.cfg['accounts'], merger='bot-merge')
                self.run_queue()
                self.gh.close_issue(1, by=self.cfg['accounts'][key])
                self.assertIn("closed by the factory's account", self.why())

    def test_the_login_is_matched_whatever_its_case(self):
        self.run_queue()
        self.gh.close_issue(1, by=self.cfg['accounts']['builder'].upper())
        self.assertIn("closed by the factory's account", self.why())

    def test_a_read_of_the_events_that_fails_says_that_github_did_not_say(self):
        self.run_queue()
        self.gh.close_issue(1, by='a-person')
        self.gh.fail('label_events', times=5)
        self.assertIn('closed, and GitHub did not say by whom', self.why())

    def test_a_card_closed_with_no_closer_to_read_says_that_github_did_not_say(self):
        self.run_queue()
        self.gh.issues_[1]['state'] = 'closed'
        self.assertIn('closed, and GitHub did not say by whom', self.why())
        self.assertIn('reopen', self.why())


if __name__ == '__main__':
    unittest.main()
