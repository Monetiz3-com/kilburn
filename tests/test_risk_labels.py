"""A card's risk label can be lowered only by an owner: the landing job reads the card's history, not only its labels.
Through the merge job's real pass on the in-memory GitHub, in three-account and in two-account mode."""

import unittest

import _paths  # noqa: F401

from repo_helpers import Project, manifest
from sfk.common import FactoryError

THREE = {'accounts': {'builder': 'bot-build', 'reviewer': 'bot-review', 'reviewer2': '', 'merger': 'bot-merge'}}
TWO = {
    'accounts_pool': 'two',
    'page_issue': 5,
    'accounts': {
        'builder': 'bot-build',
        'reviewer': 'bot-review',
        'reviewer2': '',
        'merger': 'bot-review',
        'runner': 'bot-review',
    },
}
PROTECTED = {
    'required_status_checks': {
        'strict': True,
        'contexts': ['factory/scan', 'factory/test', 'factory/grader', 'factory/review'],
    },
    'required_pull_request_reviews': {'dismiss_stale_reviews': True, 'require_last_push_approval': True},
    'allow_force_pushes': {'enabled': False},
    'allow_deletions': {'enabled': False},
    'enforce_admins': {'enabled': True},
}


class Lowering(unittest.TestCase):
    MODE = THREE

    def project(self, **more):
        rules = dict(
            self.MODE,
            risk_policy={'none': 'none', 'security': 'reviewer'},
            **dict(more, owners=more.get('owners', ['the-owner'])),
        )
        p = Project(rules, files=manifest('1', ['src/**'], 'true'))
        landing = rules['accounts']['merger']
        p.gh.me = landing
        p.gh.protected = dict(PROTECTED, restrictions={'users': [{'login': landing}], 'teams': [], 'apps': []})
        p.gh.add_issue(1, 'the card', labels=('factory', 'risk/security'), author='runner-person')
        p.gh.add_issue(5, 'the page', labels=('factory-page',), title='Page')
        self.pr = p.pr('1', {'src/a': '1'})
        return p

    def says(self, p):
        return [c['body'] for c in p.gh.comments_[1] if 'risk label' in c['body']]

    def test_a_builder_who_removes_the_label_from_its_own_card_changes_nothing(self):
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='bot-build')
        self.assertIn('waiting for approvals: security', p.run()[0][0])
        self.assertEqual(p.gh.merges, [])
        self.assertEqual(len(self.says(p)), 1)
        self.assertIn('removed by bot-build, who is not an owner: it still counts', self.says(p)[0])
        p.run()
        self.assertEqual(len(self.says(p)), 1)  # said once
        p.gh.review(self.pr, 'bot-review', 'APPROVED')
        self.assertIn('merged', p.run()[0][0])

    def test_an_owner_who_removes_it_lowers_what_the_change_needs(self):
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='The-Owner')
        self.assertIn('merged', p.run()[0][0])
        self.assertEqual(self.says(p), [])

    def test_a_label_added_by_anyone_counts_and_an_owner_can_take_it_off_again(self):
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='the-owner')
        p.gh.add_labels(1, ['risk/security'], by='bot-build')  # adding only raises
        self.assertIn('waiting for approvals: security', p.run()[0][0])
        p.gh.remove_label(1, 'risk/security', by='the-owner')
        self.assertIn('merged', p.run()[0][0])

    def test_a_history_that_cannot_be_read_makes_the_pass_wait_and_guess_nothing_lower(self):
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='the-owner')
        p.gh.fail('label_events', FactoryError('HTTP 502 Bad Gateway'), times=1)
        self.assertIn('error', p.run()[0][0])
        self.assertEqual(p.gh.merges, [])
        self.assertIn('merged', p.run()[0][0])  # read again, the owner's removal stands

    def test_a_card_with_no_risk_label_ever_lands_as_before(self):
        p = self.project()
        p.gh.issues_[1]['labels'] = [{'name': 'factory'}]
        p.gh.events_[1] = [e for e in p.gh.events_[1] if e['label']['name'] == 'factory']
        self.assertIn('merged', p.run()[0][0])

    def test_a_card_that_cannot_be_read_makes_the_pass_wait_and_a_missing_one_does_not(self):
        from sfk.github import refused

        for text in ('gh: HTTP 502 Bad Gateway', 'gh: API rate limit exceeded (HTTP 429)', 'gh: the request timed out'):
            p = self.project()
            p.gh.remove_label(1, 'risk/security', by='bot-build')
            p.gh.fail('issue', refused(text), times=100)
            self.assertEqual(p.gh.merges, [], text)
            self.assertNotIn('merged', ' '.join(p.run()[0]), text)  # no approval, no landing, however it reads
            self.assertEqual(p.gh.merges, [], text)
        p = self.project()
        p.gh.fail('issue', refused('gh: Not Found (HTTP 404)'), times=100)  # no such card: as before
        self.assertNotIn('error', p.run()[0][0])

    def test_a_blank_owner_never_makes_a_removal_with_no_login_an_owners(self):
        from sfk import mergejob

        card = {'number': 1, 'labels': []}
        gh = type(
            'G',
            (),
            {
                'label_events': lambda self, n: [
                    {'id': 1, 'event': 'labeled', 'label': {'name': 'risk/security'}, 'actor': {'login': 'x'}},
                    {'id': 2, 'event': 'unlabeled', 'label': {'name': 'risk/security'}, 'actor': None},
                ],
                'comments': lambda self, n: [],
                'login': lambda self: 'me',
            },
        )()
        for blank in ([''], [' '], ['', 'the-owner']):
            cfg = {'risk_labels': ['risk/security'], 'owners': blank, 'approval_accounts': ['  ']}
            self.assertEqual(mergejob.carried(gh, cfg, card), ['risk/security'], blank)

    def test_an_owner_listed_only_in_approval_accounts_lowers_it(self):
        p = self.project(approval_accounts=['the-dashboard'])
        p.gh.remove_label(1, 'risk/security', by='the-dashboard')
        self.assertIn('merged', p.run()[0][0])

    def test_a_history_that_does_not_account_for_the_cards_labels_waits(self):
        say = 'does not account for the label'
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='bot-build')
        p.gh.events_[1] = []  # the reviewer's repro: an empty list answered with a 200 after the builder's removal
        line = p.run()[0][0]
        self.assertIn(say + ' factory', line)  # it names the first label it cannot account for, and the way out
        self.assertIn('take it off this card and put it back', line)
        self.assertEqual(p.gh.merges, [])
        q = self.project()  # a label that is no risk label, with no event of its own: the history is not whole
        q.gh.events_[1] = [e for e in q.gh.events_[1] if e['label']['name'] != 'factory']
        self.assertIn(say + ' factory', q.run()[0][0])
        r = self.project()  # a risk label present now with no event
        r.gh.events_[1] = [e for e in r.gh.events_[1] if e['label']['name'] != 'risk/security']
        self.assertIn(say + ' risk/security', r.run()[0][0])
        self.assertEqual(q.gh.merges + r.gh.merges, [])

    def test_a_builders_comment_with_the_marker_does_not_silence_the_notice(self):
        p = self.project()
        p.gh.remove_label(1, 'risk/security', by='bot-build')
        eid = p.gh.events_[1][-1]['id']
        p.gh.say(1, 'bot-build', 'x <!-- risk-label-removed:%s -->' % eid)
        p.run()
        self.assertEqual(len(self.says(p)), 1)
        self.assertIn('who is not an owner', self.says(p)[0])

    def test_blank_owners_are_refused_by_the_settings_check(self):
        from sfk.common import config_problems

        for key in ('owners', 'approval_accounts'):
            for blank in ([''], [' '], ['the-owner', '']):
                cfg = dict(Project(self.MODE).cfg(), **{key: blank})
                self.assertTrue(any('blank' in b for b in config_problems(cfg)), (key, blank))
        self.assertFalse(any('blank' in b for b in config_problems(dict(Project(self.MODE).cfg(), owners=['o']))))

    def test_a_label_whose_event_differs_only_in_case_is_accounted_for(self):
        p = self.project()
        for e in p.gh.events_[1]:
            e['label']['name'] = e['label']['name'].upper()  # the repository renamed the label in case only
        self.assertNotIn('does not account', p.run()[0][0])


class LoweringWithTwoAccounts(Lowering):
    MODE = TWO


class TheRealClient(unittest.TestCase):
    def test_the_history_is_read_from_the_issues_events_and_all_its_pages(self):
        import json
        import os
        from types import SimpleNamespace
        from unittest import mock

        from sfk import github

        seen = []

        def transport(cmd, env=None, stdin=None, timeout=None):
            seen.append(cmd[-1])
            page = [{'event': 'labeled', 'label': {'name': 'risk/security'}, 'actor': {'login': 'a'}}] * (
                100 if cmd[-1].endswith('&page=1') else 1
            )
            return SimpleNamespace(returncode=0, stdout=json.dumps(page), stderr='')

        with mock.patch.object(github, 'run', transport), mock.patch.dict(os.environ, {'ANY_KEY': 'k'}):
            got = github.GitHub('acme/widgets', 'ANY_KEY').label_events(3)
        self.assertEqual(len(got), 101)
        self.assertTrue(all('repos/acme/widgets/issues/3/events' in x for x in seen), seen)


if __name__ == '__main__':
    unittest.main()
