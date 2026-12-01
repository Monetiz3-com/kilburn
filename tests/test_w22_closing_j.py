"""What the README says of a hand merge ("where the kit's protection for main is on, GitHub refuses a hand merge until
you change that protection yourself") is held by the protection the kit sets: a merge by hand meets the grade's check,
an approving review of someone else, and no administrator skips either; where pushes can be restricted, only the
landing account may merge."""

import copy
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG
from sfk import mergejob


def cfg(**more):
    return dict(copy.deepcopy(CFG), merge_mode='job', **more)


class TheProtectionTheKitSets(unittest.TestCase):
    def test_a_hand_merge_meets_the_grade_an_other_persons_review_and_no_admin_skips_them(self):
        body = mergejob.protection(cfg())
        self.assertTrue(body['enforce_admins'])
        self.assertTrue(body['required_status_checks']['contexts'])  # the kit's own checks are required
        reviews = body['required_pull_request_reviews']
        self.assertEqual(reviews['required_approving_review_count'], 1)
        self.assertTrue(reviews['require_last_push_approval'])  # the one who pushed last cannot be the approver
        self.assertTrue(reviews['dismiss_stale_reviews'])
        self.assertIs(body['allow_force_pushes'], False)  # a force push to main would skip every other rule
        self.assertIs(body['allow_deletions'], False)

    def test_the_owners_review_is_required_when_the_settings_name_owners_and_not_when_they_name_none(self):
        self.assertTrue(
            mergejob.protection(cfg(owners=['acme-owner']))['required_pull_request_reviews'][
                'require_code_owner_reviews'
            ]
        )
        self.assertFalse(
            mergejob.protection(cfg(owners=[]))['required_pull_request_reviews']['require_code_owner_reviews']
        )

    def test_on_an_organisation_only_the_landing_account_may_merge(self):
        c = cfg()
        self.assertEqual(
            mergejob.protection(c)['restrictions'], {'users': [c['accounts']['merger']], 'teams': [], 'apps': []}
        )

    def test_a_protection_without_those_is_named_as_not_the_kits(self):
        weak = {
            'enforce_admins': {'enabled': False},
            'required_pull_request_reviews': None,
            'required_status_checks': None,
            'allow_force_pushes': {'enabled': True},
        }
        problems = ' | '.join(mergejob.protection_problems(weak, cfg()))
        for part in (
            'administrators can bypass',
            'approving review are not required',
            'is not required',
            'force pushes are allowed',
        ):
            self.assertIn(part, problems)

    def test_the_sentence_the_pages_say_is_present_in_both_pages(self):
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        for page in ('README.md', 'docs/POSITIONING.md'):
            text = ' '.join((root / page).read_text().split())
            self.assertIn('GitHub refuses a hand merge that does not meet it', text, page)


if __name__ == '__main__':
    unittest.main()
