"""The guard's withdrawal of a review it cannot vouch for takes back an approval and a request for changes alike (the
runner's own call, with the account named). The runner's void of a changed requirement takes approvals only
(`dismiss_reviews` defaults to them), so each of the guard's three calls names both kinds and is held to it here."""

import copy
import tempfile
import unittest

import _paths  # noqa: F401  (finds the folders of code)

import test_runner
from management import hookcanary

from fake import FakeGitHub
from sfk.common import ROLES

CFG = test_runner.CFG


class TheGuardsWithdrawalTakesBothKinds(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        self.login = self.cfg['accounts'][ROLES['build_checker'][1]]
        self.gh = FakeGitHub()
        self.gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/review'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1)
        self.head = self.pr['head']['sha']
        self.gh.review(self.pr, self.login, 'APPROVED', 'ok')
        self.gh.review(self.pr, self.login, 'CHANGES_REQUESTED', 'no')
        self.gh.review(self.pr, 'a-person', 'CHANGES_REQUESTED', 'a person says no')

    def states(self):
        return [(r['user']['login'], r['state']) for r in self.gh.reviews_[self.pr['number']]]

    def assert_withdrawn(self):
        self.assertEqual(
            self.states(),
            [(self.login, 'DISMISSED'), (self.login, 'DISMISSED'), ('a-person', 'CHANGES_REQUESTED')],
        )  # both of the account's reviews go, and nobody else's

    def test_a_review_the_run_did_not_guard_is_withdrawn_whichever_way_it_points(self):
        act = {'number': self.pr['number'], 'head': self.head}
        hookcanary.judge(
            self.gh, self.cfg, act, {'run': 'build_checker', 'stage': 'review'}, {}, '', tempfile.mkdtemp()
        )  # a run folder with no record: not guarded
        self.assert_withdrawn()

    def test_a_review_made_by_a_run_that_did_not_finish_its_check_is_withdrawn_whichever_way_it_points(self):
        self.gh.comments_[self.pr['number']] = []  # the fake wrote the line that names the review: none names it now
        d = {'landing': (self.pr['number'], self.head), 'stage': 'review'}
        hookcanary.orphaned(self.gh, self.cfg, d, {'spec_landed': True}, {})
        self.assert_withdrawn()

    def test_the_owners_run_it_again_withdraws_both_once_more(self):
        hookcanary.again(self.gh, {'unguarded_pr': self.pr['number'], 'unguarded_who': self.login})
        self.assert_withdrawn()


if __name__ == '__main__':
    unittest.main()
