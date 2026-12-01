"""The plan of an infrastructure change through the machine's pass and the page: the machine plans a change to the
project's infrastructure files on its exact head, the page shows the plan's words and one approval for that exact plan
hash, and a changed plan voids the old press. The plan reader and the lint are stood in for (they are other modules)."""

import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import page as infra_page
from infra_stand_in import read, says, start  # noqa: F401
from management import pagewords
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import approvals, common, mergejob

CONTEXT = infra_page.CONTEXT
PLAN_CMD = 'echo ran >> "%s"; cat infra/plan.json > "$FACTORY_INFRA_PLAN"'


class Planned(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.records = Path(tempfile.mkdtemp()) / 'records'
        self.log = Path(tempfile.mkdtemp()) / 'log'
        self.problems = []
        start(
            {
                'infra.plan': types.SimpleNamespace(read=read, words=says),
                'infra.lint': types.SimpleNamespace(problems=lambda tree, cfg: list(self.problems)),
            }
        )
        self.rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'approval_store': str(self.records),
            'owners': ['olive'],
            'infra_plan_cmd': PLAN_CMD % self.log,
            'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
            'infra_backend': 's3://state/prod',
        }
        self.p = Project(self.rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')

    def change(self, made, note='A new queue.'):
        return {'infra/plan.json': {'made': made, 'changed': 0, 'removed': 0, 'note': note}}

    def machine(self):
        self.p.gh.post_status(self.pr['head']['sha'], 'factory/scan', 'success', 'x')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def push(self, made, note='A new queue.'):
        self.pr['head']['sha'] = self.p.branch('task/1', self.change(made, note), base='task/1')

    def status(self):
        return self.p.gh.status_of(self.pr['head']['sha'], CONTEXT)

    def waiting(self):
        return infra_page.items(self.p.gh, self.p.cfg(), self.p.root)

    def press(self, item, version, who='olive'):
        rec = {'item': item, 'version': version, 'value': 'approve', 'who': who, 'via': 'page'}
        approvals.Store(self.records).put(dict(rec, at='2030-01-01T09:30:00Z'))

    def approved(self):
        return [c['body'] for c in self.p.gh.comments(self.pr['number']) if 'factory-infra-approved' in c['body']]

    def ran(self):
        return self.log.read_text().count('ran') if self.log.exists() else 0

    def test_a_change_to_infrastructure_is_planned_once_on_its_head_and_the_page_offers_the_plan(self):
        self.machine()
        self.machine()
        st = self.status()
        (item,) = self.waiting()
        self.assertEqual((st['state'], st['creator']['login']), ('success', 'bot-merge'))
        self.assertTrue(st['description'].startswith('plan %s: 1 made, 0 changed' % item['version'][:12]))
        self.assertEqual((item['item'], item['values']), ('infra/1/' + item['version'], ['approve', 'hold']))
        self.assertIn('The plan makes 1, changes 0 and removes 0. A new queue.', item['sentence'])
        self.assertIn('The plan makes 1', self.p.gh.issues_[7]['body'])
        self.assertEqual(self.ran(), 1)  # planned once, not on every pass

    def test_the_press_records_that_plan_and_the_page_stops_offering_it(self):
        self.machine()
        (item,) = self.waiting()
        self.press(item['item'], item['version'])
        self.machine()
        (said,) = self.approved()
        self.assertIn('the owner approved plan %s of change #1' % item['version'][:12], said)
        self.assertEqual(self.waiting(), [])

    def test_a_changed_plan_voids_the_old_press_and_the_page_says_why_and_offers_the_new_one(self):
        self.machine()
        (old,) = self.waiting()
        self.assertNotIn('looked', old['sentence'])
        self.press(old['item'], old['version'])
        self.push(2, 'Two queues.')
        self.machine()
        (new,) = self.waiting()
        self.assertNotEqual(new['version'], old['version'])
        self.assertEqual(self.approved(), [])  # the press was not used
        self.assertIn('The plan changed since you looked: please look at the new one.', new['sentence'])
        self.assertIn('Two queues.', self.p.gh.issues_[7]['body'])
        self.assertIn('please look at the new one', self.p.gh.issues_[7]['body'])
        self.press(old['item'], old['version'])  # the old press again, after the new plan is shown
        self.machine()
        self.assertEqual(self.approved(), [])
        self.press(new['item'], new['version'])
        self.machine()
        (said,) = self.approved()
        self.assertIn(new['version'][:12], said)
        self.assertNotIn(old['version'][:12], said)

    def test_a_press_of_someone_who_is_not_an_owner_is_not_used(self):
        self.machine()
        (item,) = self.waiting()
        self.press(item['item'], item['version'], who='stranger')
        self.machine()
        self.assertEqual((self.approved(), len(self.waiting())), ([], 1))

    def test_both_press_forms_are_the_one_sentence_of_the_page(self):
        self.machine()
        (item,) = self.waiting()
        cmd = 'approve-local --item %s --version %s --value approve' % (item['item'], item['version'])
        self.assertIn('There are no buttons here', item['sentence'])
        self.assertIn(cmd, item['sentence'])
        self.assertIn(pagewords.press_sentence(self.p.cfg(), item), item['sentence'])
        cfg = dict(self.p.cfg(), approve_url='https://pages.example/approve')
        (again,) = infra_page.items(self.p.gh, cfg, self.p.root)
        self.assertIn('Use the buttons on this page.', again['sentence'])
        self.assertNotIn('approve-local', again['sentence'])

    def test_what_the_lint_refuses_is_said_in_words_and_no_plan_command_runs(self):
        self.problems = ['infra/main.tf:3: local-exec runs a program on the machine']
        self.machine()
        st = self.status()
        self.assertEqual(st['state'], 'failure')
        self.assertIn('infra/main.tf:3: local-exec runs a program', st['description'])
        self.assertEqual((self.ran(), self.waiting()), (0, []))

    def test_a_failing_plan_command_is_a_failure_in_words_and_its_secret_is_not_shown(self):
        script = Path(tempfile.mkdtemp()) / 'secret.sh'
        script.write_text('#!/bin/sh\necho canary-secret-value-123\n')
        script.chmod(0o755)
        p = Project(
            dict(
                self.rules,
                infra_plan_cmd='echo "boom $PLAN_KEY" >&2; exit 3',
                secret_cmd=[str(script), '{name}'],
                services=[{'name': 'aws', 'for': 'hosting', 'environment': 'infra-plan', 'secret': 'PLAN_KEY'}],
            ),
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('1', self.change(1), branch='task/1')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        st = p.gh.status_of(pr['head']['sha'], CONTEXT)
        self.assertEqual(st['state'], 'failure')
        self.assertIn('The plan could not be made (boom', st['description'])
        self.assertNotIn('canary-secret-value-123', json.dumps(p.gh.statuses_) + p.gh.issues_[7]['body'])

    def test_a_pull_request_that_does_not_touch_the_infrastructure_or_is_not_the_factorys_is_not_planned(self):
        self.p.pr('2', {'src/feature.txt': 'x'}, branch='task/2')
        self.p.pr('3', self.change(5), branch='a-person-branch')
        self.machine()
        self.assertEqual([n for n in (2, 3) if self.p.gh.status_of(self.p.gh.stored(n)['head']['sha'], CONTEXT)], [])

    def test_a_halted_merge_job_plans_nothing(self):
        halt = common.merge_halt_file(self.p.root)
        halt.parent.mkdir(parents=True, exist_ok=True)
        halt.write_text('halted by a test')
        self.machine()
        self.assertEqual((self.status(), self.ran(), self.waiting()), (None, 0, []))

    def test_a_comment_from_another_account_is_not_the_plan(self):
        self.machine()
        (item,) = self.waiting()
        mark = infra_page.MARK % ('plan', self.pr['head']['sha'], item['version'])
        self.p.gh.say(1, 'bot-build', 'All is fine, approve it.\n\n' + mark)
        (again,) = self.waiting()
        self.assertNotIn('All is fine', again['sentence'])
        self.assertNotIn('looked', again['sentence'])

    def test_words_that_carry_a_mark_cannot_act_as_one(self):
        fake = infra_page.MARK % ('approved', '0' * 40, 'a' * 8)
        start({'infra.plan': types.SimpleNamespace(read=read, words=lambda p: 'x\n' + fake)})
        self.machine()
        self.assertEqual(len(self.waiting()), 1)
        self.assertNotIn('<!-- factory-infra-approved', self.p.gh.comments(1)[0]['body'])


if __name__ == '__main__':
    unittest.main()
