"""`protect --replace-existing` against protection in GitHub's real shape: nothing the owner has is weakened, each thing
the factory raises is said, checks bound to an app keep it, a repository ruleset is said and refused, a half-made
owners-file branch is finished and one with other content is left alone, and the workflows a push or a release would
start are all found. In-memory GitHub of test_protect (nothing here reaches a network)."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from readers.workflows import push_workflows
from test_protect import RepoGitHub, cfg, read_shape

from sfk import mergejob
from sfk.common import FactoryError

FLAGS = (
    'required_linear_history block_creations required_conversation_resolution lock_branch allow_fork_syncing'.split()
)


def real(**over):
    """A full protection as GitHub answers a read: every field there is, in its nested shape."""
    p = {
        'required_status_checks': {
            'strict': False,
            'contexts': ['ci/build', 'lint'],
            'checks': [{'context': 'ci/build', 'app_id': 15368}, {'context': 'lint', 'app_id': None}],
        },
        'enforce_admins': {'enabled': False},
        'required_pull_request_reviews': {
            'dismissal_restrictions': {'users': [{'login': 'lead'}], 'teams': [{'slug': 'core'}], 'apps': []},
            'dismiss_stale_reviews': False,
            'require_code_owner_reviews': True,
            'required_approving_review_count': 3,
            'require_last_push_approval': False,
            'bypass_pull_request_allowances': {'users': [{'login': 'rm'}], 'teams': [], 'apps': [{'slug': 'deploy'}]},
        },
        'restrictions': {'users': [{'login': 'lead'}], 'teams': [{'slug': 'core'}], 'apps': [{'slug': 'ci-app'}]},
        'allow_force_pushes': {'enabled': False},
        'allow_deletions': {'enabled': False},
    }
    p.update({k: {'enabled': True} for k in FLAGS})
    p.update(over)
    return p


def run(c, raw, **kw):
    gh, out = RepoGitHub(), []
    gh.raw = raw
    try:
        setup.protect(c, out=out.append, gh=gh, **kw)
    finally:
        gh.said = '\n'.join(out)
    return gh


def weaker(before, after):
    """What `after` (a read) has less of than `before`: a lower count, an on rule gone, a list that lost one."""
    lost = []
    b, a = before['required_pull_request_reviews'], after['required_pull_request_reviews']
    if a['required_approving_review_count'] < b['required_approving_review_count']:
        lost.append('count')
    for k in ('dismiss_stale_reviews', 'require_code_owner_reviews', 'require_last_push_approval'):
        if b.get(k) and not a.get(k):
            lost.append(k)
    for k in ('dismissal_restrictions', 'bypass_pull_request_allowances'):
        if a.get(k) != b.get(k):
            lost.append(k)
    for k in FLAGS + ['enforce_admins']:
        if before[k]['enabled'] and not after[k]['enabled']:
            lost.append(k)
    for k in ('users', 'teams', 'apps'):
        if not {x.get('login') or x.get('slug') for x in before['restrictions'][k]} <= {
            x.get('login') or x.get('slug') for x in after['restrictions'][k]
        }:
            lost.append('restrictions ' + k)
    if {(x['context'], x['app_id']) for x in before['required_status_checks']['checks']} - {
        (x['context'], x['app_id']) for x in after['required_status_checks']['checks']
    }:
        lost.append('checks')
    return lost


class NothingOfTheOwnersIsWeakened(unittest.TestCase):
    def test_in_job_mode_each_field_is_kept_or_raised_and_each_raise_is_named(self):
        c, before = cfg(merge_mode='job'), real()
        c['accounts']['merger'] = 'merge-bot'
        gh = run(c, before, apply=True, replace=True, knowing=True)
        after = read_shape(gh.prot)
        self.assertEqual(weaker(before, after), [])
        self.assertEqual(after['required_pull_request_reviews']['required_approving_review_count'], 3)
        self.assertEqual(
            {'login': 'lead'}, after['restrictions']['users'][0]
        )  # their list is kept, ours is added to it
        self.assertEqual([u['login'] for u in after['restrictions']['users']], ['lead', c['accounts']['merger']])
        self.assertEqual(after['restrictions']['teams'], [{'slug': 'core'}])
        for raised in (
            'dismiss stale reviews: now off, becomes on',
            'require last push approval: now off, becomes on',
            'enforce admins: now off, becomes on',
            'who may push: now lead, core, ci-app, becomes lead, core, ci-app, merge-bot',
        ):
            self.assertIn(raised, gh.said)
        for kept in ('approving review count', 'linear history', 'lock branch', 'strict'):
            self.assertNotIn(
                kept, gh.said.split('The factory would change:')[1].split('\n')[0]
            )  # not named, not changed

    def test_in_person_mode_strict_is_raised_and_the_owners_pushers_and_admins_are_left(self):
        c, before = cfg(), real()
        gh = run(c, before, apply=True, replace=True, knowing=True)
        after = read_shape(gh.prot)
        self.assertEqual(weaker(before, after), [])
        self.assertEqual(after['restrictions'], before['restrictions'])
        self.assertFalse(after['enforce_admins']['enabled'])
        self.assertIn('strict: now off, becomes on', gh.said)
        self.assertNotIn('who may push', gh.said)

    def test_a_setting_the_factory_needs_off_is_named_when_it_is_changed(self):
        gh = run(cfg(), real(allow_force_pushes={'enabled': True}), apply=True, replace=True, knowing=True)
        self.assertIn('allow force pushes: now on, becomes off', gh.said)
        self.assertFalse(gh.prot['allow_force_pushes'])

    def test_the_look_changes_nothing_and_says_the_same_things(self):
        c = cfg(merge_mode='job')
        c['accounts']['merger'] = 'merge-bot'
        gh = run(c, real())
        self.assertIsNone(gh.prot)
        self.assertIn('enforce admins: now off, becomes on', gh.said)

    def test_checks_bound_to_an_app_keep_it_and_the_factorys_are_added_for_any_app(self):
        c = cfg()
        gh = run(c, real(), apply=True, replace=True, knowing=True)
        sent = gh.prot['required_status_checks']
        self.assertNotIn('contexts', sent)
        self.assertEqual(sent['checks'][0], {'context': 'ci/build', 'app_id': 15368})
        self.assertEqual(sent['checks'][1], {'context': 'lint', 'app_id': -1})
        own = mergejob.protection(c)['required_status_checks']['contexts']
        self.assertEqual([x['context'] for x in sent['checks'][2:]], own)
        self.assertTrue(all(x['app_id'] == -1 for x in sent['checks'][2:]))

    def test_the_protection_of_a_branch_with_none_is_still_what_the_factory_sets_wholesale(self):
        c = cfg()
        gh = run(c, None, apply=True)
        self.assertEqual(gh.prot, mergejob.protection(c))


def good_rules(c, **over):
    """Rules that truly give everything: reviews, the factory's checks, no force pushes, no deleting."""
    checks = [{'context': x} for x in mergejob.protection(c)['required_status_checks']['contexts']]
    pr = dict({'required_approving_review_count': 1, 'dismiss_stale_reviews_on_push': True}, **over)
    return [
        {'type': 'pull_request', 'parameters': pr},
        {'type': 'required_status_checks', 'parameters': {'required_status_checks': checks}},
        {'type': 'non_fast_forward'},
        {'type': 'deletion'},
    ]


class ARulesetIsSeenAndNeverEdited(unittest.TestCase):
    def go(self, rules, have=None, c=None, **kw):
        gh = RepoGitHub()
        gh.rules, gh.raw = rules, have
        out, err = [], None
        try:
            setup.protect(c or cfg(), out=out.append, gh=gh, **kw)
        except FactoryError as e:
            err = str(e)
        return gh, '\n'.join(out), err

    def test_rules_with_no_readable_settings_are_never_complete(self):
        rules = [
            {'type': 'pull_request'},
            {'type': 'required_status_checks'},
            {'type': 'non_fast_forward'},
            {'type': 'deletion'},
        ]
        gh, said, err = self.go(rules, apply=True)
        self.assertIn("this rule's settings could not be read: pull_request", said)
        self.assertIn("this rule's settings could not be read: required_status_checks", said)
        self.assertIn('together lack what is listed above', err or '')

    def test_a_ruleset_that_names_other_checks_and_asks_for_no_approval_is_refused_and_lists_the_four_checks(self):
        c = cfg(merge_mode='job')
        c['accounts']['merger'] = 'merge-bot'
        rules = good_rules(c, required_approving_review_count=0, dismiss_stale_reviews_on_push=False)
        rules[1] = {'type': 'required_status_checks', 'parameters': {'required_status_checks': [{'context': 'ci/x'}]}}
        gh, said, err = self.go(rules, c=c, apply=True)
        for check in ('factory/scan', 'factory/test', 'factory/grader', 'factory/review'):
            self.assertIn(check, said.split('Add to yours')[1])
        self.assertIn('an approving review before merging', said)
        self.assertIn('together lack what is listed above', err or '')
        self.assertIsNone(gh.prot)

    def test_the_look_names_the_rules_and_lists_only_what_they_lack(self):
        rules = good_rules(cfg())[:2]
        gh, said, err = self.go(rules)
        self.assertIsNone(err)
        self.assertIn('covered by a repository ruleset (rules: pull_request, required_status_checks)', said)
        self.assertIn('the kit does not edit rulesets', said)
        self.assertIn('Add to yours: no force pushes; no deleting.', said)
        self.assertIsNone(gh.prot)

    def test_a_lone_rule_leaves_the_rest_on_the_list(self):
        _, said, _ = self.go([{'type': 'non_fast_forward'}])
        self.assertIn('an approving review before merging', said)
        self.assertIn('these checks required: factory/scan', said)
        self.assertNotIn('no force pushes', said.split('Add to yours')[1])

    def test_apply_is_refused_with_or_without_the_flag_while_something_is_lacking_and_changes_nothing(self):
        for replace in (False, True):
            gh, _, err = self.go(good_rules(cfg())[:2], apply=True, replace=replace)
            self.assertIn('together lack what is listed above', err or '')
            self.assertEqual((gh.prot, gh.prs, gh.branches, gh.main_writes), (None, [], {}, []))

    def test_rules_that_truly_give_everything_say_ok_and_set_no_classic_protection(self):
        gh, said, err = self.go(good_rules(cfg()), apply=True)
        self.assertIsNone(err)
        self.assertIn('it gives all the factory needs', said)
        self.assertIn('the kit does not see who may bypass a ruleset or whether it is only evaluating', said)
        self.assertIsNone(gh.prot)

    def test_complete_classic_protection_with_any_rule_is_not_refused(self):
        c = cfg()
        gh, said, err = self.go([{'type': 'update'}], have=read_shape(mergejob.protection(c)), apply=True)
        self.assertIsNone(err)
        self.assertIn('already protected as the factory needs it', said)


class SettingsThatStopTheFactoryAreSaidAndRefused(unittest.TestCase):
    def test_each_is_printed_in_the_look_and_refused_on_apply_without_the_word(self):
        for over, sentence in (
            ({'lock_branch': {'enabled': True}}, 'your branch is locked: nothing can land until you unlock it'),
            ({'required_conversation_resolution': {'enabled': True}}, 'does not resolve'),
            ({'required_linear_history': {'enabled': True}}, 'linear history is required and squash merging is off'),
            (None, '3 approving reviews are required: the factory supplies 2'),
        ):
            have = real(**over) if over else real()
            for k in FLAGS:  # only the one under test is on
                if not over or k not in over:
                    have[k] = {'enabled': False}
            have['required_pull_request_reviews'] = dict(
                have['required_pull_request_reviews'], required_approving_review_count=3 if not over else 1
            )
            gh, out = RepoGitHub(), []
            gh.raw, gh.squash = have, False  # squash merging is off: linear history blocks
            setup.protect(cfg(), out=out.append, gh=gh)
            self.assertIn(sentence, '\n'.join(out))
            for replace in (False, True):
                with self.assertRaisesRegex(FactoryError, '--keep-blocking'):
                    setup.protect(cfg(), apply=True, replace=replace, out=lambda *_: None, gh=gh)
            self.assertIsNone(gh.prot)
            setup.protect(cfg(), apply=True, replace=True, knowing=True, out=lambda *_: None, gh=gh)
            self.assertIsNotNone(gh.prot)

    def test_linear_history_with_squash_merging_on_is_a_note_and_not_a_refusal(self):
        have = real(lock_branch={'enabled': False}, required_conversation_resolution={'enabled': False})
        have['required_pull_request_reviews']['required_approving_review_count'] = 1
        gh, out = RepoGitHub(), []
        gh.raw = have  # squash merging is on, as the in-memory GitHub answers by default
        setup.protect(cfg(), apply=True, replace=True, out=out.append, gh=gh)
        self.assertIn('note    linear history is required: the factory lands by squash merge', '\n'.join(out))
        self.assertIsNotNone(gh.prot)

    def test_doctor_says_the_same_afterwards(self):
        gh = RepoGitHub()
        gh.raw = real()
        lines = []
        setup.merge_checks(cfg(), lines.append, gh=gh)
        self.assertTrue(any('your branch is locked' in x for x in lines), lines)

    def test_others_who_may_push_are_named_as_staying(self):
        c = cfg(merge_mode='job')
        c['accounts']['merger'] = 'merge-bot'
        gh = run(c, real(), apply=True, replace=True, knowing=True)
        self.assertIn('Others may merge too: lead, team core, app ci-app', gh.said)
        self.assertIn('remove them yourself; doctor says so until then', gh.said)


class TheOwnersFileBranchIsFinishedOrLeftAlone(unittest.TestCase):
    def apply(self, gh):
        out = []
        try:
            setup.protect(cfg(), apply=True, out=out.append, gh=gh)
        except FactoryError:
            pass
        return '\n'.join(out)

    def test_a_pull_request_that_failed_after_the_branch_is_opened_on_the_next_run(self):
        gh = RepoGitHub()
        with mock.patch.object(gh, 'create_pr', side_effect=FactoryError('boom')):
            self.apply(gh)
        self.assertEqual((len(gh.prs), setup.CODEOWNERS in gh.branches['factory/owners-file']), (0, True))
        said = self.apply(gh)
        self.assertEqual(len(gh.prs), 1)
        self.assertNotIn('was already proposed', said)

    def test_a_file_that_failed_after_the_branch_is_written_and_proposed_on_the_next_run(self):
        gh = RepoGitHub()
        with mock.patch.object(gh, 'put_file', side_effect=FactoryError('boom')):
            self.apply(gh)
        self.assertEqual((gh.prs, gh.branches['factory/owners-file']), ([], {}))
        self.apply(gh)
        self.assertEqual(len(gh.prs), 1)
        self.assertIn('/.github/ @the-owner', gh.branches['factory/owners-file'][setup.CODEOWNERS])

    def test_a_branch_with_other_content_is_named_and_nothing_is_changed(self):
        gh = RepoGitHub()
        gh.branches['factory/owners-file'] = {setup.CODEOWNERS: 'something else\n'}
        said = self.apply(gh)
        self.assertIn('a branch of this name', said.lower())
        self.assertIn('exists with other content', said)
        self.assertEqual((gh.prs, gh.branches['factory/owners-file'][setup.CODEOWNERS]), ([], 'something else\n'))

    def test_that_path_stops_before_branch_protection_is_applied(self):
        gh = RepoGitHub()
        gh.branches['factory/owners-file'] = {setup.CODEOWNERS: 'something else\n'}
        with self.assertRaisesRegex(FactoryError, 'branch protection left unchanged'):
            setup.protect(cfg(), apply=True, out=lambda *_: None, gh=gh)
        self.assertIsNone(gh.prot)

    def test_an_unrelated_file_on_a_branch_that_gets_the_owners_file_is_named(self):
        gh = RepoGitHub()
        gh.branches['factory/owners-file'] = {'notes.txt': 'x'}
        self.assertIn('notes.txt', self.apply(gh))
        self.assertEqual(len(gh.prs), 1)


class EveryShapeOfAPushTriggerIsFound(unittest.TestCase):
    SEEN = {
        'list': 'on:\n  - push\n',
        'list after': 'on:\n  - pull_request\n  - push\n',
        'flow list': 'on: [pull_request, push]\n',
        'branches map': 'on:\n  push:\n    branches: [main]\n',
        'flow map': 'on: {push: {branches: [main]}}\n',
        'flow map without branches': 'on: {push: {}}\n',
        'word': 'on: push\n',
        'quoted key word': '"on": push\n',
        'quoted key list': "'on': [push]\n",
        'star': "on:\n  push:\n    branches: ['**']\n",
        'one star': "on:\n  push:\n    branches:\n      - '*'\n",
        'pattern': "on:\n  push:\n    branches: ['ma*']\n",
        'alias': 'x: &t [main]\non:\n  push:\n    branches: *t\n',
        'tags only': "on:\n  push:\n    tags: ['v*']\n",
        'paths only': "on:\n  push:\n    paths: ['src/**']\n",
        'branches ignored': 'on:\n  push:\n    branches-ignore: [main]\n',
        'push with no list, pull requests with one': 'on:\n  push:\n  pull_request:\n    branches: [develop]\n',
        'the same as flow maps': 'on: {push: {}, pull_request: {branches: [develop]}}\n',
        'after a comment': 'on:  # when\n  push: # here\n    branches: [main]\n',
    }
    NOT = {
        'another branch': 'on:\n  push:\n    branches: [develop]\n',
        'pull requests only': 'on:\n  pull_request:\n    branches: [main]\n',
        'the list is the pr': 'on:\n  pull_request:\n    branches: [main]\n  push:\n    branches: [develop]\n',
        'the same as flow maps': 'on: {pull_request: {branches: [main]}, push: {branches: [develop]}}\n',
        'a timer': "on:\n  schedule:\n    - cron: '0 3 * * *'\n",
        'no trigger': 'name: x\njobs: {}\n',
    }
    LATER = {
        'after a workflow': 'on:\n  workflow_run:\n    workflows: [build]\n    types: [completed]\n',
        'a release': 'on:\n  release:\n    types: [published]\n',
        'a release in a list': 'on: [release]\n',
    }

    def found(self, text):
        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'w.yml').write_text(text + 'jobs: {}\n')
        return push_workflows(root, 'main')

    def test_each_shape_that_runs_on_a_push_is_found(self):
        for name, text in self.SEEN.items():
            self.assertEqual(self.found(text), (['w.yml'], []), name)

    def test_what_does_not_run_on_a_push_is_not_named(self):
        for name, text in self.NOT.items():
            self.assertEqual(self.found(text), ([], []), name)

    def test_a_workflow_run_or_a_release_is_listed_apart(self):
        for name, text in self.LATER.items():
            self.assertEqual(self.found(text), ([], ['w.yml']), name)

    def test_protect_says_each_in_words_before_it_does_anything(self):
        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'a.yml').write_text('on: [pull_request, push]\n')
        (root / '.github' / 'workflows' / 'b.yml').write_text('on:\n  release:\n    types: [published]\n')
        out = []
        with mock.patch.object(setup, 'lander_on_main', return_value='factory'):
            setup.protect(cfg(), out=out.append, gh=RepoGitHub(), root=root)
        self.assertIn('pushed to main (a.yml)', out[0])
        self.assertIn('may run after another workflow or a release (b.yml)', out[0])


if __name__ == '__main__':
    unittest.main()
