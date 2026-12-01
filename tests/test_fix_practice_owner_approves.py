"""In practice the owner's own login may land work and approve (`common.owner_barred` is the one rule): the merge job
counts that owner's approval of a plan or a build; in real work the same names are still refused."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import approvals, mergejob
from sfk.common import DEFAULTS, merge


def cfg(mode='practice', **accounts):
    base = {
        'accounts': dict(
            {'builder': 'b', 'reviewer': 'r1', 'reviewer2': 'r2', 'merger': 'olive', 'runner': 'olive'}, **accounts
        ),
        'owners': ['olive'],
        'mode': mode,
    }
    return merge(DEFAULTS, base)


class TheOwnersApprovalCountsInPractice(unittest.TestCase):
    def asks(self, approved, config):
        """True when the owner's own approval is still asked for (`owner_approval: every`)."""
        return any(
            x.startswith('approval:') for x in mergejob.missing_approvals({'none'}, approved, config, every=True)
        )

    def test_a_plain_change_that_needs_the_owner_is_met_by_the_owners_approval_when_owner_lands_work(self):
        self.assertEqual(mergejob.missing_approvals({'none'}, {'olive'}, cfg(), every=True), [])

    def test_with_no_approval_the_owner_is_still_asked(self):
        self.assertTrue(self.asks(set(), cfg()))

    def test_a_security_change_is_met_by_a_reviewer_and_the_owner(self):
        self.assertEqual(mergejob.missing_approvals({'security'}, {'r1', 'olive'}, cfg()), [])

    def test_in_real_work_the_same_names_are_refused_as_before(self):
        real = cfg('real')
        self.assertIn('agent account', approvals.who_problem('olive', real))
        self.assertTrue(self.asks({'olive'}, real))

    def test_the_builders_approval_is_never_an_owners(self):
        self.assertTrue(self.asks({'b'}, cfg()))

    def test_a_lander_that_is_also_the_reviewing_account_is_no_owner(self):
        shared = cfg(reviewer='olive')
        self.assertTrue(self.asks({'olive'}, shared))


if __name__ == '__main__':
    unittest.main()
