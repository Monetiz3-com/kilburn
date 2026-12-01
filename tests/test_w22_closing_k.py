"""The README says in one paragraph who does what, in the settings' own role names, and the paragraph keeps to what the
settings hold: each account role the settings define is one the paragraph names or leaves to the account that lands."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk.common import DEFAULTS, config_problems, merge

ROOT = Path(__file__).resolve().parent.parent


def paragraph():
    text = (ROOT / 'README.md').read_text()
    start = text.index('**Who does what.**')
    return ' '.join(text[start : text.index('\n\n', start)].split())


class WhoDoesWhat(unittest.TestCase):
    def test_the_paragraph_names_the_owner_the_builder_the_reviewer_the_account_that_lands_and_the_runner(self):
        said = paragraph()
        for part in (
            'You, the owner',
            'builder account',
            'reviewer account',
            'the account that lands work',
            'the runner',
        ):
            self.assertIn(part, said)
        self.assertIn('no standing control over the other tool', said)

    def test_every_role_the_settings_define_is_one_the_paragraph_knows(self):
        known = {'builder', 'reviewer', 'reviewer2', 'merger', 'runner'}  # reviewer2 is a second reviewing account
        self.assertEqual(set(DEFAULTS['accounts']), known, 'a role was added or removed: say it in the paragraph')
        said = paragraph()
        for role in ('builder', 'reviewer', 'runner'):
            self.assertIn(role, said)

    def test_the_settings_page_names_each_role(self):
        settings = (ROOT / 'docs' / 'SETTINGS.md').read_text()
        for role in DEFAULTS['accounts']:
            self.assertIn(role, settings)


class EachSentenceKeepsToTheSettingItSpeaksOf(unittest.TestCase):
    def accepted(self, **setting):
        key, value = next(
            iter(setting.items())
        )  # only the refusal of an unknown value counts, not what else the project lacks
        return not [
            p for p in config_problems(merge(DEFAULTS, setting)) if p.startswith(key + ' must be') and repr(value) in p
        ]

    def test_the_owners_approval_of_each_landing_or_each_risky_one_is_the_setting_owner_approval(self):
        self.assertIn('owner_approval', paragraph())
        self.assertIn('each risky landing only', paragraph())
        self.assertIn('exact version, where you chose to give one', paragraph())  # not for every build
        self.assertTrue(self.accepted(owner_approval='every') and self.accepted(owner_approval='risk'))
        self.assertFalse(
            self.accepted(owner_approval='some')
        )  # the two values the sentence speaks of are all there are

    def test_with_two_accounts_the_reviewing_account_lands_and_the_setting_is_accounts_pool_two(self):
        self.assertIn('`accounts_pool: two`, the reviewing account lands', paragraph())
        self.assertTrue(self.accepted(accounts_pool='two') and self.accepted(accounts_pool='three'))
        self.assertFalse(self.accepted(accounts_pool='one'))
        self.assertEqual(DEFAULTS['accounts_pool'], 'three')  # the third account that lands is the default

    def test_in_practice_mode_the_owners_own_login_may_land_and_practice_is_a_mode(self):
        self.assertIn('in practice mode your own login may', paragraph())
        self.assertTrue(self.accepted(mode='practice') and self.accepted(mode='real'))

    def test_the_runner_judges_no_change(self):
        self.assertIn('judges no change', paragraph())
        self.assertNotIn('judges nothing', paragraph())


if __name__ == '__main__':
    unittest.main()
