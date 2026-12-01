"""The cut-over lines 29 to 34 of the list. Each goes through the entry a person or the loop
uses: `factory cutover` through the command, the machine pass `mergejob.machine_once`, `page.compute`."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_cutover
from adoption import cutover
from kitkeeping import settingsrules

from fake import FakeGitHub
from repo_helpers import Project
from sfk import approvals, mergejob, page, settingschange
from sfk.common import DEFAULTS, FactoryError

CONFIG = '.factory/config.json'
ALL = tuple(range(len(cutover.STEPS)))


class SettingsChange(unittest.TestCase):
    """31: what the kit opens after the cut-over (the way back, the change clearing the old settings) is landed by the
    factory's own lander on the owner's approval of that exact version, main protected the factory's way."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'project': 'existing',
                'lander': 'factory',
                'adoption': 'enforce',
                'old_queue_label': 'ready-to-merge',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(Path(tempfile.mkdtemp()) / 'applied'),
            }
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        cutover.save(self.p.gh, self.p.cfg(), self.p.root, {'done': [{'step': i + 1} for i in ALL]})

    def open_change(self, branch='factory/setup-2', **changes):
        """The kit's own settings change, as `cutover --back` leaves it: main's file with these values."""
        body = json.loads((Path(self.p.root) / CONFIG).read_text())
        body.update(changes or {'lander': 'old', 'adoption': 'observe'})
        pr = self.p.pr('x', {CONFIG: body}, branch=branch, body='The settings change the kit opened.\n')
        return pr

    def item(self, pr):
        return settingschange.item(pr, settingsrules.seen(self.p.root, self.p.cfg(), pr))['item']

    def approve(self, pr, value='approve', version=''):
        approvals.Store(self.store).put(
            {
                'item': self.item(pr),
                'version': version or pr['head']['sha'],
                'value': value,
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'test',
            }
        )

    def machine(self):
        gh = self.p.gh
        for pr in gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not gh.status_of(pr['head']['sha'], ctx):
                    gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        lines = []
        mergejob.machine_once(gh, self.p.cfg(), self.p.root, out=lines.append)
        return lines

    def main_settings(self):
        self.p.landed()  # fetches
        from helpers import sh

        return json.loads(sh('git', '-C', str(self.p.root), 'show', 'origin/main:' + CONFIG))

    def test_the_kits_own_settings_change_is_landed_on_the_owners_approval_of_that_version(self):
        pr = self.open_change()
        self.machine()
        self.assertEqual(self.p.gh.merges, [], 'nothing lands without the owner')
        self.approve(pr)
        self.machine()
        self.assertEqual(self.main_settings()['lander'], 'old')  # the change that undoes the cut-over is on main
        self.assertEqual(len(self.p.gh.merges), 1)

    def test_the_page_offers_the_owner_the_settings_change_as_an_item(self):
        pr = self.open_change()
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        names = [i['item'] for i in data['waiting']]
        self.assertIn(self.item(pr), names)

    def test_a_settings_change_of_any_key_lands_on_approval_once_the_file_passes_the_rule_check(self):
        pr = self.open_change(staging_cmd='sh release.sh staging')
        self.approve(pr)
        self.machine()
        self.assertEqual(self.main_settings()['staging_cmd'], 'sh release.sh staging')

    def refused_by_the_rule_check(self, **bad):
        pr = self.open_change(**bad)
        self.approve(pr)
        self.machine()
        self.assertEqual(self.p.gh.merges, [], bad)
        self.assertIn('rule check', self.p.gh.status_of(pr['head']['sha'], 'factory/grader')['description'], bad)

    def test_a_settings_file_with_a_rule_that_is_not_one_is_never_landed(self):
        self.refused_by_the_rule_check(risk_policy={'none': 'nobody'})

    def test_a_settings_file_with_a_setting_of_the_wrong_kind_is_never_landed(self):
        self.refused_by_the_rule_check(accounts=7)

    def test_the_page_names_the_keys_that_turn_a_guard_off_first_and_each_with_old_and_new_value(self):
        pr = self.open_change(plan_rounds_notice=9, adoption='observe', accept_scope='affected')
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        said = next(i['sentence'] for i in data['waiting'] if i['item'] == self.item(pr))
        self.assertIn('Turns a guard off or widens what runs: ', said)
        self.assertIn("adoption: 'enforce' -> 'observe'", said)
        self.assertIn('accept_scope:', said)
        self.assertLess(said.index('accept_scope'), said.index('Also changes'))
        self.assertIn('Also changes: plan_rounds_notice: not set -> 9', said)

    def test_a_change_that_lists_timed_workflows_as_checked_is_said_first_in_the_owners_words(self):
        pr = self.open_change(timers_checked=['tidy.yml:' + 'a' * 40, 'nightly.yml:' + 'b' * 40], plan_rounds_notice=9)
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        said = next(i['sentence'] for i in data['waiting'] if i['item'] == self.item(pr))
        self.assertIn(
            'Turns a guard off or widens what runs: these timed workflows were checked by hand and do not merge or '
            'push: tidy.yml, nightly.yml.',
            said,
        )
        self.assertNotIn('timers_checked', said.split('Also changes')[0])  # the key's name is not what the owner reads

    def test_a_setting_the_factory_does_not_know_is_shown_raw_and_named_with_the_guards(self):
        pr = self.open_change(plan_rounds_notice=9, mystery_setting='x')
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        said = next(i['sentence'] for i in data['waiting'] if i['item'] == self.item(pr))
        self.assertIn("A setting the factory cannot describe, shown as it is: mystery_setting: not set -> 'x'.", said)
        self.assertLess(said.index('cannot describe'), said.index('Also changes'))

    def test_a_branch_a_person_pushed_is_shown_with_the_login_and_lands_only_on_the_owners_record(self):
        pr = self.open_change(staging_cmd='sh release.sh staging')
        for found in self.p.gh.prs:
            found['user'] = {'login': 'an-engineer'}
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        said = next(i['sentence'] for i in data['waiting'] if i['item'] == self.item(pr))
        self.assertIn('A settings change by an-engineer, pushed by hand', said)
        self.machine()
        self.assertEqual(self.p.gh.merges, [], 'nothing lands without the owner')
        self.approve(pr)
        self.machine()
        self.assertEqual(self.main_settings()['staging_cmd'], 'sh release.sh staging')

    def test_an_approval_is_void_when_main_changed_the_values_it_replaces(self):
        pr = self.open_change(staging_cmd='sh release.sh staging')
        self.approve(pr)
        before = self.item(pr)
        body = json.loads((Path(self.p.root) / CONFIG).read_text())
        self.p.main_commit('another change to the same setting', {CONFIG: dict(body, staging_cmd='sh other.sh')})
        self.assertNotEqual(self.item(pr), before, 'the owner is asked again with the new old values')
        self.machine()
        self.assertNotIn('staging_cmd', self.main_settings().keys() & {'x'})  # (the approval was for the old stamp)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_change_main_has_since_changed_a_key_of_is_refused_in_both_modes(self):
        for mode in ('records', 'review'):
            with self.subTest(mode):
                self.setUp()
                body = json.loads((Path(self.p.root) / CONFIG).read_text())
                if mode == 'review':
                    self.p.rules.update(approval_source='review')
                    self.p.main_commit('review mode', {CONFIG: dict(body, approval_source='review')})
                pr = self.open_change(staging_cmd='sh a.sh')
                if mode == 'review':
                    self.p.gh.review(pr, 'the-owner', 'APPROVED')
                else:
                    self.approve(pr)
                now = json.loads((Path(self.p.root) / CONFIG).read_text())
                self.p.main_commit('main moved the same key', {CONFIG: dict(now, staging_cmd='sh other.sh')})
                self.machine()
                self.assertEqual(self.p.gh.merges, [], mode)
                said = self.p.gh.status_of(pr['head']['sha'], 'factory/grader')['description']
                self.assertIn('staging_cmd changed on main since this was made', said, mode)

    def stopped(self, **change):
        body = json.loads((Path(self.p.root) / CONFIG).read_text())
        for k, v in change.items():
            body[k] = dict(body[k], **v) if isinstance(v, dict) else v
        pr = self.p.pr('x', {CONFIG: body}, branch='factory/setup-4', body='Settings.\n')
        self.approve(pr)
        self.machine()
        self.assertEqual(self.p.gh.merges, [], change)
        said = self.p.gh.status_of(pr['head']['sha'], 'factory/grader')['description']
        self.assertIn('the factory stops until it is set up again', said, change)

    def test_a_change_that_renames_main_would_stop_the_next_pass_and_is_refused_with_its_reason(self):
        self.stopped(main='trunk')

    def test_a_change_of_the_repository_is_refused_with_its_reason(self):
        self.stopped(repo='other/place')

    def test_a_change_of_the_merge_account_is_refused_with_its_reason(self):
        self.stopped(accounts={'merger': 'someone-else'})

    def test_the_agents_own_hook_refuses_every_way_to_write_the_settings_file(self):
        import test_hook

        from sfk import hook

        c = test_hook.Ctx()
        root = str(c.root)
        for call in (
            test_hook.edit(root + '/.factory/config.json', 'Write'),
            test_hook.edit(str(c.wt) + '/.factory/config.json', 'Edit'),
            test_hook.bash('echo {} > .factory/config.json'),
            test_hook.bash('sed -i s/a/b/ .factory/config.json'),
            test_hook.bash('git push origin HEAD:refs/heads/factory/setup-9'),
        ):
            self.assertNotEqual(hook.decide(call, c.ctx)['decision'], 'allow', call)

    def test_a_change_that_also_touches_another_file_is_never_landed(self):
        body = json.loads((Path(self.p.root) / CONFIG).read_text())
        body.update(lander='old', adoption='observe')
        pr = self.p.pr('x', {CONFIG: body, 'src/other.txt': 'x\n'}, branch='factory/setup-2', body='Settings.\n')
        self.approve(pr)
        self.machine()
        self.assertEqual(self.p.gh.merges, [])

    def test_with_approval_by_github_review_the_owners_review_of_that_exact_head_lands_it(self):
        self.p.rules.update(approval_source='review')
        body = json.loads((Path(self.p.root) / CONFIG).read_text())
        body['approval_source'] = 'review'
        self.p.main_commit('review mode', {CONFIG: body})
        pr = self.open_change()
        self.machine()
        self.assertEqual(self.p.gh.merges, [])
        self.p.gh.review(pr, 'the-owner', 'APPROVED')
        self.machine()
        self.assertEqual(self.main_settings()['lander'], 'old')

    def test_a_record_for_another_version_does_not_land_it(self):
        pr = self.open_change()
        self.approve(pr, version='f' * 40)
        self.machine()
        self.assertEqual(self.p.gh.merges, [])


class HandOverWhileObserving(unittest.TestCase):
    """32: set-up asks whether approved work is handed to the old queue, and every adopted project is observed: the
    answer works while observing (a ruling of the first adoption: off unless switched on)."""

    CHECK = 'Factory check: build_checker\nthe tests pass'

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def project(self, handover=True):
        from test_mergejob import FEATURE

        rules = {'test_cmd': 'true', 'page_issue': 7, 'lander': 'old', 'adoption': 'observe'}
        rules.update(old_queue_label='ready-to-merge', old_queue_handover=handover, risk_policy=DEFAULTS['risk_policy'])
        self.p = Project(rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.add_issue(self.pr['number'], 'the change as an issue', labels=())

    def machine(self):
        for ctx in ('factory/scan', 'factory/test'):
            if not self.p.gh.status_of(self.pr['head']['sha'], ctx):
                self.p.gh.post_status(self.pr['head']['sha'], ctx, 'success', 'runner gate')
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def labelled(self):
        return [x for x in self.p.gh.log if x[0] == 'label']

    def test_an_approved_change_is_handed_to_the_old_queue_while_the_project_is_observed(self):
        self.project()
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.machine()
        self.assertEqual(self.labelled(), [('label', self.pr['number'], ('ready-to-merge',))])
        self.assertEqual(self.p.gh.merges, [])
        self.machine()  # the next pass keeps it: the label is for the version that is still approved
        self.assertEqual([x for x in self.p.gh.log if x[0] == 'unlabel'], [])

    def test_the_label_comes_off_when_the_approval_is_withdrawn_while_observing(self):
        self.project()
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.machine()
        self.p.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED', self.CHECK)
        self.machine()
        self.assertEqual([x[0] for x in self.p.gh.log if x[0] == 'unlabel'], ['unlabel'])
        self.assertNotEqual(self.p.gh.status_of(self.pr['head']['sha'], 'factory/review')['state'], 'success')

    def test_a_change_observed_before_it_was_approved_is_handed_over_once_approved(self):
        self.project()
        self.machine()  # observed, not approved
        self.assertEqual(self.labelled(), [])
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.machine()
        self.assertEqual(len(self.labelled()), 1)

    def test_a_change_held_while_the_cut_over_goes_on_is_handed_over_when_it_is_undone(self):
        self.project()
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        cutover.save(self.p.gh, self.p.cfg(), self.p.root, {'done': [{'step': 1}]})
        self.machine()
        self.assertEqual(self.labelled(), [])  # held: the old queue is frozen
        cutover.save(self.p.gh, self.p.cfg(), self.p.root, {'done': []})
        self.machine()
        self.assertEqual(len(self.labelled()), 1)

    def test_with_the_hand_over_off_nothing_is_labelled(self):
        self.project(handover=False)
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.machine()
        self.assertEqual(self.labelled(), [])


class UnreadableProtection(unittest.TestCase):
    """33: while the cut-over is under way an unreadable branch protection is "cannot tell", said on the page: the
    machine pass and the page computation go on."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7, 'lander': 'old', 'old_queue_label': 'ready-to-merge'})
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        cutover.save(self.p.gh, self.p.cfg(), self.p.root, {'done': [{'step': i + 1} for i in range(6)]})

        def refuse(branch):
            raise FactoryError('GitHub answered HTTP 403 for the branch protection')

        self.p.gh.protection = refuse

    def test_the_machine_pass_goes_on_and_the_page_says_the_protection_cannot_be_read(self):
        lines = []
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lines.append)
        self.assertTrue(any('cannot be read, so it cannot be told' in x for x in lines), lines)
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('cannot be read, so it cannot be told' in x for x in data['first']), data['first'])


class WayBackWhenOld(test_cutover.Cutover):
    def test_the_way_back_opens_no_change_once_main_says_the_old_process_lands(self):
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': 1}]})
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main'][CONFIG] = json.dumps({'repo': 'acme/widgets'})
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append, builder=builder)  # main: lander old
        self.assertEqual(builder.created_prs, [])

    def test_the_page_names_the_settings_change_of_step_7_that_the_way_back_leaves_open(self):
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': 1}]})
        pr = self.gh.open_pr(8, author='bot-build')
        pr['head']['ref'] = 'factory/setup'  # step 7's change, not merged: main still says the old process lands
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        note = cutover.undone_note(self.gh, self.cfg, self.root)
        self.assertIn('the old process lands again', note)
        self.assertIn('the settings change #%d from step 7 is still open: close it' % pr['number'], note)

    def test_after_the_way_back_an_unreadable_protection_does_not_stop_the_page(self):
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)

        def refuse(branch):
            raise FactoryError('HTTP 403')

        self.gh.protection = refuse
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('The cut-over was undone' in x for x in data['first']), data['first'])


class SecondGuardsThroughTheMachinePass(UnreadableProtection):
    """The second guard of the way back (30) and of the unreadable protection (33), each alone, through the
    machine pass: with main saying the old process lands, going back opens no change and an unreadable protection
    never stops the pass that writes the page."""

    def setUp(self):
        super().setUp()
        cutover.save(self.p.gh, self.p.cfg(), self.p.root, {'done': []})  # the way back leaves the checklist empty

    def test_going_back_while_main_says_old_opens_no_change_and_the_next_pass_runs(self):
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main'][CONFIG] = json.dumps({'repo': 'acme/widgets'})
        cutover.back(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None, builder=builder)
        self.assertEqual(builder.created_prs, [])
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_an_unreadable_protection_after_the_way_back_does_not_stop_the_machine_pass(self):
        cutover.back(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)  # must not raise
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('The cut-over was undone' in x for x in data['first']), data['first'])


class StaleSettingsChange(test_cutover.Cutover):
    """34: a settings change that conflicts with main (the file was edited by hand since) is replaced, not kept."""

    def setUp(self):
        super().setUp()
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: self.full_protection()
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS) - 2)]})
        self.builder = FakeGitHub(login='bot-build')
        self.builder.create_branch('main', 'x')
        self.builder.pushed['main'][CONFIG] = json.dumps({'repo': 'acme/widgets', 'lander': 'old'})

    def run_cutover(self):
        cutover.run(self.gh, self.cfg, self.root, out=self.lines.append, builder=self.builder)

    def test_a_settings_change_that_conflicts_with_main_is_closed_and_opened_again(self):
        self.run_cutover()
        self.builder.prs[0]['mergeable'] = False  # GitHub's reading after a hand edit of the same file on main
        self.run_cutover()
        self.assertEqual([p['head'] for p in self.builder.created_prs], ['factory/setup', 'factory/setup-2'])
        self.assertEqual([p['state'] for p in self.builder.prs], ['closed', 'open'])

    def test_a_settings_change_that_still_merges_is_kept_and_brought_up_to_date(self):
        self.run_cutover()
        self.run_cutover()
        self.assertEqual(len(self.builder.created_prs), 1)

    def test_the_page_says_to_run_the_cut_over_again_not_to_merge_a_conflicting_change(self):
        pr = self.gh.open_pr(8, author='bot-build')
        pr['head']['ref'] = 'factory/setup'
        pr['mergeable'] = False
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The cut-over is at step 7 of')]
        self.assertIn('conflicts with main: run the cut-over command again', line)


class OldQueueRun(test_cutover.Cutover):
    """29: step 2 waits for a run of the old queue on any commit, not only on main's tip and the open heads."""

    def test_step_two_waits_for_a_run_still_going_on_an_earlier_main(self):
        self.gh.workflow_runs_ = {'e' * 40: [{'name': 'Old queue', 'status': 'in_progress'}]}
        self.go()
        self.assertEqual(self.go(), 1)
        self.assertIn('a run of Old queue is still going', self.lines[-1])
        self.gh.workflow_runs_ = {'e' * 40: [{'name': 'Old queue', 'status': 'completed'}]}
        self.assertEqual(self.go(), 2)

    def test_a_run_waiting_for_a_slot_or_an_environment_is_still_going(self):
        self.go()
        for status in ('pending', 'waiting', 'requested', 'queued'):
            self.gh.workflow_runs_ = {'e' * 40: [{'name': 'Old queue', 'status': status}]}
            self.assertEqual(self.go(), 1, status)


class GoingBack(test_cutover.Cutover):
    """30: the way back, once the factory lands but the checklist is not complete, is never a dead end."""

    def test_the_way_back_opens_the_settings_change_when_the_factory_lands_with_the_checklist_unfinished(self):
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS) - 1)]})
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main'][CONFIG] = json.dumps({'repo': 'acme/widgets'})
        for _ in range(2):  # the second run (the page told the owner to) finds the change again, never nothing
            cutover.back(self.gh, self.cfg, self.root, out=self.lines.append, builder=builder)
            self.assertEqual(len(builder.created_prs), 1)
            self.assertEqual(json.loads(builder.pushed[builder.created_prs[0]['head']][CONFIG])['lander'], 'old')


CASES = (
    SettingsChange,
    HandOverWhileObserving,
    UnreadableProtection,
    SecondGuardsThroughTheMachinePass,
    StaleSettingsChange,
    OldQueueRun,
    WayBackWhenOld,
    GoingBack,
)
for _case in CASES[3:]:
    _case.__slow__ = False


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for case in CASES:
        suite.addTests(case(n) for n in vars(case) if n.startswith('test_'))
    return suite


if __name__ == '__main__':
    unittest.main()
