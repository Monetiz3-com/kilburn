"""H6: the stale note names a pass that never ran only when the project has opened a card; a project where nothing has
run, or only one pass has and no card was ever opened, shows nothing. Each guard is held by a test."""

import unittest
from datetime import timedelta

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import heartbeat

from fake import CFG, FakeGitHub
from repo_helpers import Project
from sfk.common import fmt, now


class TheStaleNote(unittest.TestCase):
    def setUp(self):
        self.project = Project(
            {
                'checks_on': 'machine',
                'page_issue': 7,
                'runner_interval_seconds': 300,
                'machine_wake_minutes': 60,
                'accounts': dict(CFG['accounts'], merger='bot-merge'),
            }
        )
        self.root, self.cfg = self.project.root, self.project.cfg()
        self.gh = FakeGitHub(login='runner-person')
        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')

    def ran(self, who, ago_seconds=0):
        """`who` leaves its mark, `ago_seconds` ago."""
        self.gh.me = self.cfg['accounts']['runner' if who == 'runner' else 'merger']
        heartbeat.marks.write(
            self.gh,
            self.cfg,
            self.root,
            heartbeat.MARK % who,
            {'at': fmt(now() - timedelta(seconds=ago_seconds))},
            'Last pass of the %s.' % who,
            {self.gh.me.lower()},
        )
        self.gh.me = 'runner-person'

    def card(self):
        self.gh.add_issue(1, 'Goal', labels=(self.cfg['label'],))

    def note(self):
        return heartbeat.stale_note(self.gh, self.cfg, self.root)

    def test_nothing_ever_ran_shows_nothing_with_or_without_cards(self):
        self.assertEqual(self.note(), '')
        self.card()
        self.assertEqual(self.note(), '')

    def test_a_pass_that_never_ran_while_the_other_did_is_named_when_a_card_was_opened(self):
        self.ran('runner')
        self.card()
        self.assertIn('the machine has not run since set-up', self.note())

    def test_the_same_with_no_card_ever_opened_shows_nothing(self):
        self.ran('runner')
        self.assertEqual(self.note(), '')  # the guard: nothing was waiting on the machine

    def test_a_pass_that_ran_once_and_went_quiet_is_shown_with_no_card_at_all(self):
        self.ran('runner', ago_seconds=3 * 3600)
        self.ran('machine')
        self.assertIn('the runner has not run for more than two of its intervals', self.note())

    def test_a_pass_that_never_ran_comes_before_one_that_went_quiet(self):
        self.ran('runner', ago_seconds=3 * 3600)  # the runner went quiet ...
        self.card()
        self.gh.me = 'runner-person'
        self.ran('machine')  # ... the machine is fresh; now make the machine the one that never ran
        for c in self.gh.comments_[7]:
            if 'heartbeat-machine' in c['body']:
                c['body'] = 'not a mark'
        self.assertIn('the machine has not run since set-up', self.note())  # named first, before the quiet runner

    def test_fresh_passes_show_nothing(self):
        self.ran('runner')
        self.ran('machine')
        self.card()
        self.assertEqual(self.note(), '')


if __name__ == '__main__':
    unittest.main()
