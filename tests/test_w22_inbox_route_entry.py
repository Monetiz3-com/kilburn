"""The owner's yes on an inbox item, through the machine's pass and the page: the proposal becomes one plan change the
owner still approves, a second yes opens no second one, an item closes when its plan change has landed, and a drop stays
dropped. With a stand-in for the one read-only run."""

import html
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from inbox import propose, store
from test_mergejob import FEATURE

from repo_helpers import Project, commit_all, git_, write
from sfk import approvals, mergejob, plan

FILES = dict(
    FEATURE,
    **{
        'docs/plan/requirement.md': tp.REQUIREMENT,
        plan.PRD: tp.PRD,
        'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'])], reqs=('R-1', 'R-2')),
        'README.md': tp.README,
    },
)
NEW = 'an export of 20,000 rows finishes in 5 seconds'


class Said(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.records = Path(tempfile.mkdtemp()) / 'records'
        self.rules = {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.records), 'owners': ['olive']}
        self.p = Project(self.rules, files=FILES)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.proposal = {'kind': 'clarification', 'reqs': ['R-2'], 'text': NEW, 'conflicts': []}
        mock.patch.object(propose, 'classifier', lambda cfg, root=None: lambda row: dict(self.proposal)).start()

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def say(self, words='Exports should take 20,000 rows.'):
        return store.write(self.p.gh, self.p.cfg(), words, 'a person')

    def row(self, n):
        return next(r for r in store.items(self.p.gh, self.p.cfg()) if r['n'] == n)

    def press(self, n, value):
        row = self.row(n)
        ref = row['proposal'].get('hash') or 'asis'
        approvals.Store(self.records).put(
            {'item': approvals.item('inbox', n, ref), 'version': ref, 'value': value, 'who': 'olive',
             'at': '2030-01-01T09:30:00Z', 'via': 'page'}
        )  # fmt: skip

    def plan_changes(self):
        return [pr for pr in self.p.gh.prs if pr['head']['ref'].endswith('.p')]

    def prd_on(self, branch):
        git_(self.p.root, 'fetch', '-q', 'origin')
        return git_(self.p.root, 'show', 'origin/%s:%s' % (branch, plan.PRD))

    def test_a_yes_opens_one_plan_change_with_the_changed_line_and_a_second_yes_opens_no_second_one(self):
        n = self.say()
        self.machine()
        self.press(n, 'approve')
        for _ in range(3):  # the pass that acts, and two more
            self.machine()
        changes = self.plan_changes()
        self.assertEqual(len(changes), 1)
        self.assertIn('- R-2: ' + NEW, self.prd_on(changes[0]['head']['ref']))
        self.assertIn('<!-- factory-inbox-routed R-2 ', ' '.join(c['body'] for c in self.p.gh.comments(n)))
        self.assertEqual(self.row(n)['state'], 'waiting')  # open until the plan change has landed
        self.assertNotIn('In your inbox: Exports should take', self.p.gh.issues_[7]['body'])  # no second offer

    def test_the_item_closes_with_the_requirement_once_its_plan_change_has_landed(self):
        n = self.say()
        self.machine()
        self.press(n, 'approve')
        self.machine()
        write(self.p.root, {plan.PRD: tp.PRD.replace('an export of 10,000 rows finishes in 5 seconds', NEW)})
        commit_all(self.p.root, 'the plan change landed')
        git_(self.p.root, 'push', '-q', 'origin', 'HEAD:main')
        self.machine()
        self.assertEqual((self.row(n)['state'], self.row(n)['pointer']), ('closed', 'requirement:R-2'))

    def test_without_a_yes_nothing_opens_in_three_passes_and_a_drop_stays_dropped(self):
        n = self.say()
        self.machine()  # the proposal is made: the pass also opens the cards of the plan, which is not the inbox's
        before = (sorted(self.p.gh.issues_), len(self.p.gh.prs))
        for _ in range(3):
            self.machine()
        self.assertEqual((sorted(self.p.gh.issues_), len(self.p.gh.prs)), before)
        self.press(n, 'drop')
        for _ in range(3):  # and the machine reads the record again at every pass: the item stays closed
            self.machine()
        self.assertEqual(self.row(n)['state'], 'closed')
        self.assertEqual(self.plan_changes(), [])

    def test_the_page_lists_an_item_23_hours_old_and_makes_one_25_hours_old_a_roadblock_at_the_top(self):
        young, old = self.say('Exports should take 20,000 rows.'), self.say('The report needs a second sheet.')
        for n, made in (
            (young, '2029-12-31T10:00:00Z'),
            (old, '2029-12-31T08:00:00Z'),
        ):  # 23 and 25 hours before the pass
            self.p.gh.issues_[n]['created_at'] = made
        self.machine()
        page = html.unescape(self.p.gh.issues_[7]['body'])
        top, rest = page.split('## Waiting for the owner')
        self.assertIn('"The report needs a second sheet." has waited more than 24 hours', top)  # the roadblock, first
        self.assertNotIn('Exports should take 20,000 rows." has waited', top)  # 23 hours is not too long
        self.assertIn('In your inbox: Exports should take 20,000 rows.', rest)  # and it is listed for the owner


if __name__ == '__main__':
    unittest.main()
