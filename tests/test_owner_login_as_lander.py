"""The owner's own login listed as the approver, where that login also lands the work (practice mode), is refused
with the reason, not only with "an agent account"."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import common
from sfk.common import DEFAULTS


class OwnerLoginIsTheLander(unittest.TestCase):
    def said(self, owners, accounts):
        cfg = dict(DEFAULTS, owners=owners, accounts=dict(DEFAULTS['accounts'], **accounts))
        return ' '.join(common.rule_problems(cfg))

    def test_the_lander_login_as_owner_is_refused_and_says_why(self):
        said = self.said([' Me-Owner '], {'merger': 'me-owner'})  # in capitals and padded: still the same login
        self.assertIn('agent account', said)
        self.assertIn('also lands the work: approve under another login', said)

    def test_another_agent_login_is_refused_without_that_reason(self):
        said = self.said(['a-builder'], {'builder': 'a-builder', 'merger': 'me-owner'})
        self.assertIn('agent account', said)
        self.assertNotIn('lands the work', said)


if __name__ == '__main__':
    unittest.main()
