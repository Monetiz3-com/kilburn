"""Practice mode with the owner's own login as the account that lands work: it is also the owner for approvals, the
owners file and protection. Real work keeps the rule that no account an agent uses is the owner."""

import copy
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup, wizard
from test_chat_words_in_setup import Setup
from test_protect import CFG, RepoGitHub

from sfk import approvals, common
from sfk.common import FactoryError

OWN = ('lands work', 'olive'), ('signed in with', 'olive'), ('approve under', 'olive')


def config(mode, **accounts):
    c = copy.deepcopy(CFG)
    c.update(
        mode=mode,
        owners=['olive'],
        accounts=dict(
            c.get('accounts') or {},
            builder='acme-builder',
            reviewer='acme-reviewer',
            runner='olive',
            merger='olive',
            **accounts,
        ),
    )
    return c


class TheOwnersOwnLoginLandsInPractice(Setup):
    def run_set_up(self, extra=()):
        with mock.patch.object(wizard, 'signed_in_login', return_value='olive'):
            return self.by_hand(list(OWN) + list(extra) + [('Write it', 'y'), ('Send the', 'n')])

    def test_set_up_takes_the_owners_login_as_the_lander_and_the_owner_and_says_so_plainly(self):
        self.run_set_up([('practice or real', 'practice')])
        written = self.written()
        self.assertEqual((written['owners'], written['accounts']['merger']), (['olive'], 'olive'))
        self.assertIn(
            'In practice mode your own login (olive) lands work and is also the name you approve under', self.said()
        )

    def test_the_question_says_that_practice_allows_it_and_real_work_does_not(self):
        from projectasks import projectqs

        ask = projectqs.owner_ask('olive')
        self.assertIn('In real work it must differ from the accounts the AIs use', ask)
        self.assertIn('in practice your own login may land work and approve too', ask)

    def test_the_same_names_in_real_work_are_refused(self):
        with self.assertRaises(FactoryError):
            self.run_set_up([('practice or real', 'real'), ('I understand', 'I understand this has not run for real')])

    def test_a_changed_lander_is_signed_for_by_the_owner_and_never_listed_in_the_settings(self):
        import json

        from test_chat_words_in_setup import FILE

        from sfk import answers

        file = dict(FILE, project='existing')
        tail = [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')]
        self.by_hand(tail, answers=dict(file, merger='acme-first'), file=True)
        self.assertNotIn('former_landers', self.written())
        self.assertFalse(self.records())  # nothing changed yet: no record
        self.by_hand(tail, answers=dict(file, merger='acme-second'), file=True)
        (rec,) = self.records()
        self.assertEqual(
            (rec['item'], rec['version'], rec['value']),
            (answers.FORMER_ITEM, answers.name_version('acme-first'), 'approve'),
        )
        self.assertNotIn('former_landers', json.loads((self.root / '.factory' / 'config.json').read_text()))
        self.by_hand(tail, answers=dict(file, merger='acme-second'), file=True)
        self.assertEqual(len(self.records()), 1)  # the same landing account: nothing more is signed

    def records(self):
        import json

        store = self.root.parent / '.factory-records' / 'widgets' / 'approvals'  # named by the repository
        out = [json.loads(f.read_text()) for f in sorted(store.glob('*.json'))] if store.exists() else []
        return [r for r in out if r.get('item') == 'settings/former-lander']

    def test_the_rule_reads_no_settings_without_failing(self):
        self.assertEqual(common.owner_barred({}), set())
        self.assertEqual(common.owner_barred(None), set())

    def test_an_approval_under_that_login_is_an_owners_in_practice_and_an_agents_in_real_work(self):
        self.assertEqual(approvals.who_problem('olive', config('practice')), '')
        self.assertIn('agent account', approvals.who_problem('olive', config('real')))
        self.assertIn('agent account', approvals.who_problem('acme-builder', config('practice')))  # an agent's is never

    def test_the_settings_check_lists_it_only_in_real_work(self):
        self.assertFalse([x for x in common.config_problems(config('practice')) if 'agent account' in x])
        self.assertTrue([x for x in common.config_problems(config('real')) if 'agent account' in x])

    def test_a_login_the_reviewing_account_shares_with_the_lander_is_still_no_owner(self):
        shared = config('practice', reviewer2='')
        shared['accounts']['reviewer'] = 'olive'  # one account both reviews and lands: that is an agent's account
        self.assertIn('agent account', approvals.who_problem('olive', shared))

    def test_protect_applies_with_that_login_as_the_owner_of_the_owners_file(self):
        gh = RepoGitHub('olive')
        gh.writers = ('olive',)  # GitHub vouches for it: it has write access
        lines = []
        setup.protect(config('practice'), apply=True, out=lines.append, gh=gh)
        self.assertTrue(any('opened pull request #1: it adds .github/CODEOWNERS' in x for x in lines), lines)
        self.assertTrue(any('protected main' in x for x in lines))


if __name__ == '__main__':
    unittest.main()
