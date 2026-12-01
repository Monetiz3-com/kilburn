"""The family of a review is what the review itself carries: the family the relay (or the hook) wrote into its first
line, from a configured reviewer account, on this head, as the account's latest approving review of its kind."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG
from repo_helpers import RULES, Project, manifest
from sfk import mergejob, relay
from sfk.common import DEFAULTS

WAITING = 'waiting for approvals: security: two reviewer accounts'


def marked(role, family=''):
    """A review body as the relay writes it (and the hook holds an agent to it)."""
    kind = 'check' if role.endswith('checker') else 'review'
    return 'Factory %s: %s%s\nlooks right' % (kind, role, ' family=' + family if family else '')


CHECK, REVIEW = marked('build_checker', 'claude'), marked('reviewer', 'gpt')
FEATURE = manifest('T1', ['src/**'], 'test -f src/feature.txt')


def risky():
    p = Project(
        {'risk_policy': DEFAULTS['risk_policy'], 'accounts': dict(RULES['accounts'], reviewer2='')},
        files=FEATURE,
    )
    p.main_commit('manifest', manifest('T1', ['src/**'], 'test -f src/feature.txt', risk=['security']))
    return p, p.pr('T1', {'src/feature.txt': 'done\n'})


class FamilyOfAReview(unittest.TestCase):
    def test_one_account_with_two_hand_written_markers_and_no_family_is_refused(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('build_checker'))
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer'))
        out = p.run()[0][0]
        self.assertIn(WAITING, out)
        self.assertIn('a review with no family recorded does not count', out)

    def test_markers_with_a_family_from_an_account_that_is_no_configured_reviewer_are_refused(self):
        p, pr = risky()
        p.gh.review(pr, 'someone-else', 'APPROVED', CHECK)
        p.gh.review(pr, 'someone-else', 'APPROVED', REVIEW)
        self.assertIn(WAITING, p.run()[0][0])

    def test_a_genuine_pair_of_different_families_lands(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'bot-review', 'APPROVED', REVIEW)
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_one_marker_with_a_family_and_one_without_is_refused(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer'))
        self.assertIn(WAITING, p.run()[0][0])

    def test_only_a_configured_reviewer_accounts_family_is_read(self):
        cfg = dict(DEFAULTS, accounts=dict(DEFAULTS['accounts'], reviewer='bot-review', reviewer2=''))
        got = mergejob.approved_families(cfg, {'check': {'bot-review': 'claude', 'someone': 'gpt'}, 'review': {}})
        self.assertEqual(got, {'check': {'claude'}, 'review': set()})

    def test_a_family_word_the_settings_do_not_name_does_not_count(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer', 'zzz'))
        self.assertIn(WAITING, p.run()[0][0])

    def test_the_same_family_under_two_roles_is_refused_and_says_what_was_seen(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('build_checker', 'claude'))
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer', 'claude'))
        out = p.run()[0][0]
        self.assertIn(WAITING, out)
        self.assertIn('approvals from the claude family only', out)

    def test_a_role_that_ran_in_both_families_counts_for_its_latest_approved_review_only(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)  # claude
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer', 'claude'))  # the first try: the same family
        p.gh.review(pr, 'bot-review', 'APPROVED', marked('reviewer', 'gpt'))  # the other family's run, later
        self.assertIn('merged: Task: T1', p.run()[0][0])
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'bot-review', 'APPROVED', REVIEW)
        p.gh.review(
            pr, 'bot-review', 'APPROVED', marked('reviewer', 'claude')
        )  # latest: the earlier gpt no longer counts
        self.assertIn(WAITING, p.run()[0][0])

    def test_a_run_that_asked_for_changes_never_counts_like_an_approval(self):
        p, pr = risky()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'bot-review', 'CHANGES_REQUESTED', REVIEW)
        self.assertIn(WAITING, p.run()[0][0])

    def test_a_carried_head_carries_only_the_heads_the_carry_rule_names(self):
        old, other, new = 'a' * 40, 'b' * 40, 'c' * 40
        reviews = [
            {'user': {'login': 'bot-review'}, 'state': 'APPROVED', 'commit_id': old, 'body': CHECK},
            {'user': {'login': 'bot-review'}, 'state': 'APPROVED', 'commit_id': other, 'body': REVIEW},
        ]
        cfg = dict(DEFAULTS, accounts=dict(DEFAULTS['accounts'], reviewer='bot-review', reviewer2=''))
        got = mergejob.approvers(reviews, new, carried=(old,))
        self.assertEqual(got.families, {'check': {'bot-review': 'claude'}, 'review': {}})
        self.assertFalse(mergejob.two_met(cfg, {'bot-review'}, got.reviews, got.checks, got.families))


class TheRelayWritesTheMarker(unittest.TestCase):
    def post(self, role, body):
        sent = []
        cfg = dict(CFG, repo='o/r')
        rl = relay.Relay(cfg, '/nonexistent', gh_run=lambda key, args, stdin=None: sent.append(stdin) or '{"id":1}')
        ident = relay.Identity(3, role, 'bot-review', 'fam')
        pr = json.dumps({'head': {'ref': 'task/T3'}})
        rl.gh_run = lambda key, args, stdin=None: pr if stdin is None else (sent.append(stdin) or '{"id": 1}')
        ident.card_branches = ('task/T3',)
        with mock.patch.object(relay, 'Records') as rec:
            out = rl.review(ident, {'pr': 1, 'commit_id': 'a' * 40, 'event': 'APPROVE', 'body': body})
        return out, sent, rec

    def test_it_prepends_the_marker_of_the_run_and_records_the_run(self):
        _, sent, rec = self.post('build_checker', 'fine')
        self.assertTrue(json.loads(sent[0])['body'].startswith('Factory check: build_checker family=fam\nfine'))
        self.assertEqual(rec.return_value.append.call_args[0][1]['family'], 'fam')

    def test_it_refuses_a_body_that_already_has_a_marker(self):
        with self.assertRaises(relay.Refused):
            self.post('build_checker', 'Factory review: reviewer\nfine')
