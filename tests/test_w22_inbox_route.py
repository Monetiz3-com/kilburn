"""Routing a confirmed inbox item into the paths the plan already has: only after the owner's yes for that exact item
and proposal, with the proposal checked again where it acts, and never by merging or picking between items that
disagree."""

import copy
import glob
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from inbox import route

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import inboxrules as rules
from sfk import plan, queue

FILES = {
    'docs/plan/requirement.md': tp.REQUIREMENT,
    plan.PRD: tp.PRD,
    'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'])], reqs=('R-1', 'R-2')),
    'README.md': tp.README,
}


def proposal(
    kind='clarification', reqs=('R-2',), text='an export of 20,000 rows finishes in 5 seconds', hash_='h1', **more
):
    return dict({'kind': kind, 'reqs': list(reqs), 'text': text, 'hash': hash_, 'conflicts': []}, **more)


def item(n=31, prop=None, state='waiting', said='make exports bigger'):
    return {
        'n': n,
        'state': state,
        'age_hours': 2,
        'provenance': 'owner',
        'words': '> ' + said,
        'pointer': '',
        'proposal': prop if prop is not None else proposal(),
    }


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        write(self.root, FILES)
        commit_all(self.root, 'plan')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.cfg = copy.deepcopy(CFG)
        self.cfg['main'] = 'main'
        self.gh = FakeGitHub()
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger='bot-merge')
        self.gh.me = 'bot-merge'  # the machine's own pass writes its marks as the merger

    def put(self, it):
        self.gh.add_issue(it['n'], 'an idea\n', labels=('factory-inbox',), title='Inbox item')

    def on_branch(self, branch, path=plan.PRD):
        git_(self.root, 'fetch', '-q', 'origin')
        return git_(self.root, 'show', 'origin/%s:%s' % (branch, path))

    def nothing_was_opened(self):
        self.assertEqual((self.gh.created_prs, [n for n in self.gh.issues_ if n != 31]), ([], []))


class AClarificationAndANewRequirementGoThroughAPlanChange(Project):
    def test_a_yes_for_a_clarification_opens_one_plan_change_with_the_changed_line_and_nothing_else(self):
        it = item()
        self.put(it)
        state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(state, 'routed', line)
        self.assertIn('I opened plan change #', line)
        pr = self.gh.created_prs[0]
        prd = self.on_branch(pr['head'])
        self.assertIn('- R-2: an export of 20,000 rows finishes in 5 seconds', prd)
        self.assertIn('- R-1: a user can export a report as CSV', prd)
        self.assertEqual(
            self.on_branch('main').strip(), tp.PRD.strip()
        )  # main is as it was: the owner approves the change first
        self.assertTrue(any(route.ROUTED_RE.search(c['body']) for c in self.gh.comments(31)))
        self.assertEqual(git_(self.root, 'status', '--short').strip(), '')  # the owner's own folder is untouched

    def test_a_new_requirement_is_a_new_line_with_its_entry_on_the_later_list_and_the_plan_stays_clean(self):
        it = item(prop=proposal(kind='new requirement', reqs=(), text='an export can be cancelled'))
        self.put(it)
        state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(state, 'routed', line)
        prd = self.on_branch(self.gh.created_prs[0]['head'])
        self.assertIn('- R-3: an export can be cancelled', prd)
        self.assertIn('## Later\n- R-3: it came in through the inbox; the planner cuts its tasks next', prd)
        self.assertNotIn('None.\n- R-3', prd)

    def test_a_plan_with_no_later_list_gets_one_for_the_new_requirement(self):
        bare = tp.PRD.replace('## Later\nNone.\n\n', '')
        added = plan.edited_prd(
            bare,
            proposal(kind='new requirement', reqs=(), text='an export can be cancelled'),
            'R-3',
            route.words.NEW_REQUIREMENT_WHY,
        )
        self.assertTrue(added.endswith('## Later\n- R-3: %s' % route.words.NEW_REQUIREMENT_WHY), added[-200:])

    def test_a_line_that_came_from_a_functional_specification_keeps_its_marker(self):
        spec = tp.PRD.replace(
            'a user can export a report as CSV', 'a user can export a report as CSV (spec: docs/functional/a.md)'
        )
        write(self.root, {plan.PRD: spec})
        commit_all(self.root, 'spec')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertIn(
            '(spec: docs/functional/a.md)',
            plan.edited_prd(
                spec, proposal(reqs=['R-1'], text='a user can export CSV'), 'R-1', route.words.NEW_REQUIREMENT_WHY
            ),
        )


class ASecondYesOpensNoSecondPlanChange(Project):
    def test_while_the_plan_change_is_open_a_second_yes_opens_none_and_after_it_is_closed_unlanded_it_opens_a_new_one(
        self,
    ):
        it = item()
        self.put(it)
        route.apply(self.gh, self.cfg, self.root, it, [it])
        state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual((state, len(self.gh.created_prs)), ('routed', 1))
        self.assertIn('I opened plan change #', line)
        self.gh.stored(self.gh.created_prs[0]['number'])['state'] = 'closed'  # closed by hand, never landed
        self.assertEqual(route.apply(self.gh, self.cfg, self.root, it, [it])[0], 'routed')
        self.assertEqual(len(self.gh.created_prs), 2)


class TheProposalIsCheckedAgainWhereItActs(Project):
    def refused(self, prop, why):
        it = item(prop=prop)
        self.put(it)
        state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(state, 'refused', line)
        self.assertIn(why, line)
        self.nothing_was_opened()

    def test_a_hand_made_proposal_that_names_a_setting_a_file_or_a_control_is_refused(self):
        for extra in ({'setting': 'merge_mode'}, {'file': '.factory/config.json'}, {'control': 'pause'}, {'path': 'x'}):
            self.refused(proposal(**extra), 'names something the inbox may not change on its own')

    def test_a_proposal_whose_words_hold_a_secret_a_mark_or_more_than_one_line_is_refused(self):
        self.refused(proposal(text='use the token ghp_' + 'a' * 36), 'secret')
        self.refused(proposal(text='Opened by the machine: staging-1'), 'mark of the machine')
        self.refused(proposal(text='Wave task: wave-1/A'), 'a file outside')  # also a mark: refused either way
        self.refused(proposal(text='a\nsecond line'), 'on more than one line')
        self.refused(proposal(text='see <!-- x -->'), 'mark of the machine')

    def test_a_new_requirement_for_a_plan_with_its_own_kind_of_ids_is_refused_in_words(self):
        self.cfg['id_pattern'] = r'PRJ-\d+'
        self.refused(
            proposal(kind='new requirement', reqs=(), text='an export can be cancelled'), 'its own kind of ids'
        )

    def test_a_proposal_that_is_of_another_kind_or_names_the_wrong_requirements_is_refused(self):
        self.refused(proposal(kind='delete everything'), 'not one of the kinds a proposal may be')
        self.refused(proposal(kind='requirement'), 'not one of the kinds a proposal may be')
        self.refused(proposal(reqs=['R-1', 'R-2']), 'exactly the requirement it changes')
        self.refused(proposal(reqs=['not-an-id']), 'not a requirement')
        self.refused(proposal(reqs=['../etc']), 'a file outside')
        self.refused(proposal(kind='new requirement', reqs=['not-an-id']), 'not a requirement')


class AQuestionAndAnInstruction(Project):
    def test_a_question_is_answered_in_a_comment_from_the_proposal_and_the_item_closes_with_that_comment(self):
        it = item(prop=proposal(kind='question', reqs=(), text='the export is CSV, set by R-1'))
        self.put(it)
        state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(state, 'closed', line)
        self.assertEqual(self.gh.issues_[31]['state'], 'closed')
        self.assertIn('Here is the answer: the export is CSV, set by R-1', self.gh.comments(31)[0]['body'])
        self.assertIn('answer:%s' % self.gh.comments(31)[0]['id'], self.gh.comments(31)[-1]['body'])
        self.nothing_was_opened()

    def test_an_instruction_waits_for_the_controls_says_so_once_and_changes_nothing(self):
        it = item(prop=proposal(kind='instruction', reqs=(), text='pause the team', scope='team', value='pause'))
        self.put(it)
        for _ in range(3):
            state, line = route.apply(self.gh, self.cfg, self.root, it, [it])
            self.assertEqual(state, 'waits')
            self.assertIn('the controls that carry it out are not on this project yet', line)
        self.assertEqual([c['body'].count(route.WAITS) for c in self.gh.comments(31)], [1])
        self.assertEqual(self.gh.issues_[31].get('state', 'open'), 'open')
        self.nothing_was_opened()


class ItemsThatDisagreeAreNeverPicked(Project):
    def test_two_items_that_disagree_are_both_refused_and_dropping_one_lets_the_other_go_ahead(self):
        a = item(31, proposal(hash_='h1', text='an export of 20,000 rows finishes in 5 seconds'))
        b = item(32, proposal(hash_='h2', text='an export of 5,000 rows finishes in 5 seconds'))
        for it in (a, b):
            self.put(it)
        for it in (a, b):
            state, line = route.apply(self.gh, self.cfg, self.root, it, [a, b])
            self.assertEqual((state, 'does not agree with another item' in line), ('refused', True))
        self.assertEqual(self.gh.created_prs, [])  # the machine closed neither and opened nothing
        b['state'] = 'closed'  # the owner dropped one
        self.assertEqual(route.apply(self.gh, self.cfg, self.root, a, [a, b])[0], 'routed')


class TheItemClosesWhenItsPlanChangeHasLanded(Project):
    def test_it_stays_open_until_the_plan_on_main_holds_what_it_proposed_and_then_closes_with_that_requirement(self):
        it = item()
        self.put(it)
        route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(route.settle(self.gh, self.cfg, self.root, [it], lambda *_: None), [])
        self.assertEqual(self.gh.issues_[31].get('state', 'open'), 'open')
        write(
            self.root,
            {plan.PRD: tp.PRD.replace('an export of 10,000 rows finishes in 5 seconds', it['proposal']['text'])},
        )
        commit_all(self.root, 'the plan change landed')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        said = []
        self.assertEqual(route.settle(self.gh, self.cfg, self.root, [it], said.append), [31])
        self.assertEqual(self.gh.issues_[31]['state'], 'closed')
        self.assertIn('requirement:R-2', self.gh.comments(31)[-1]['body'])
        self.assertTrue(rules.holds(self.gh, self.cfg, self.root, it, 'requirement:R-2'))

    def test_a_clarification_that_is_part_of_the_current_line_is_not_settled_while_its_plan_change_is_open(self):
        it = item(prop=proposal(text='5 seconds'))  # already part of R-2's line on main
        self.put(it)
        route.apply(self.gh, self.cfg, self.root, it, [it])
        self.assertEqual(route.settle(self.gh, self.cfg, self.root, [it], lambda *_: None), [])
        self.assertEqual(self.gh.issues_[31].get('state', 'open'), 'open')
        write(self.root, {plan.PRD: tp.PRD.replace('an export of 10,000 rows finishes in 5 seconds', '5 seconds')})
        commit_all(self.root, 'the plan change landed')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertEqual(route.settle(self.gh, self.cfg, self.root, [it], lambda *_: None), [31])


class WhatMayCarryScopeAndValue(unittest.TestCase):
    def test_only_an_instruction_may_carry_them(self):
        extra = {'scope': 'team', 'value': 'pause'}
        self.assertEqual(rules.problem(CFG, proposal(kind='instruction', reqs=(), **extra), acting=True), '')
        self.assertIn('change on its own', rules.problem(CFG, proposal(**extra), acting=True))


if __name__ == '__main__':
    unittest.main()


class TheRoutingCloneIsPartial(Project):
    def test_the_routing_clone_holds_the_plans_files_and_none_of_the_projects_code_and_no_folder_is_left(self):
        write(self.root, {'code/big.bin': 'x' * 1000})
        commit_all(self.root, 'code')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        before = set(glob.glob(tempfile.gettempdir() + '/factory-inbox-*'))
        folder, where = route.scratch(self.root, self.cfg)
        try:
            self.assertTrue((where / plan.PRD).is_file())
            self.assertFalse((where / 'code' / 'big.bin').exists())
            self.assertIn('code/big.bin', git_(where, 'ls-files'))
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        with mock.patch.object(route, 'git', side_effect=route.FactoryError('clone failed')):
            with self.assertRaises(route.FactoryError):
                route.scratch(self.root, self.cfg)
        self.assertEqual(set(glob.glob(tempfile.gettempdir() + '/factory-inbox-*')), before)  # nothing leaked

    def test_removal_a_clone_that_checks_everything_out_has_the_code(self):
        write(self.root, {'code/big.bin': 'x' * 1000})
        commit_all(self.root, 'code')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        with mock.patch.object(queue, 'plan_files', lambda c: ['/*']):
            folder, where = route.scratch(self.root, self.cfg)
        try:
            self.assertTrue((where / 'code' / 'big.bin').exists())
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def clone_calls(self, strip):
        """The git calls of the routing clone, and whether a file of the code existed when the clone call ended."""
        write(self.root, {'code/big.bin': 'x' * 1000})
        commit_all(self.root, 'code')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        real, calls, written = route.git, [], []

        def spy(cwd, *args, **kw):
            args = tuple(a for a in args if not (strip and a == '--no-checkout'))
            r = real(cwd, *args, **kw)
            calls.append(args)
            if args[:1] == ('clone',):
                written.append((Path(args[-1]) / 'code' / 'big.bin').exists())
            return r

        with mock.patch.object(route, 'git', spy):
            folder, _ = route.scratch(self.root, self.cfg)
        shutil.rmtree(folder, ignore_errors=True)
        return calls, written

    def test_the_clone_is_made_with_no_checkout_so_no_file_of_the_code_is_written_by_it(self):
        calls, written = self.clone_calls(strip=False)
        clone = next(c for c in calls if c[:1] == ('clone',))
        self.assertIn('--no-checkout', clone)
        self.assertLess(calls.index(clone), next(i for i, c in enumerate(calls) if c[:1] == ('sparse-checkout',)))
        self.assertEqual(written, [False])

    def test_removal_without_no_checkout_the_whole_project_is_written_first_and_shrunk_after(self):
        self.assertEqual(self.clone_calls(strip=True)[1], [True])
