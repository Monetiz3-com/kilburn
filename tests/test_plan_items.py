"""A plan (or lessons) pull request waiting for the owner is offered on the page under the item `plan/<pull request
number>` with its exact head as the version, the one name the merge job reads. Through the real path: the checker's
review through the runner's tick, the page's offer, a record for exactly that offer, the machine pass that lands it."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_plan_card as tpc
from test_plan import task, wave

from repo_helpers import Project
from sfk import agents, approvals, flow, page, runner
from sfk.common import DEFAULTS

CARD = '## Goal\nApprove this plan change.\n\n## Acceptance\n- the checks pass\n'


class PlanItems(unittest.TestCase):
    def setUp(self):
        import test_mergejob as tm  # it needs the scripts folder on the path, which `fake` (imported above) sets

        self.tm = tm
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(Path(tempfile.mkdtemp()) / 'applied'),
                'page_issue': 90,
            },
            files=dict(self.tm.FEATURE, **{'README.md': self.tm.README_TEXT}),
        )
        self.machine = self.p.gh
        self.machine.add_issue(90, 'page', labels=('factory-page',), title='Page')
        self.gh = copy.copy(self.machine)  # the runner's view of the same GitHub
        self.gh.me = 'runner-person'
        self.cfg = copy.deepcopy(self.p.cfg())
        self.root = Path(tempfile.mkdtemp())
        for m in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', self.tm.mergejob.WRAPPER_ENV: '["env"]'}),
        ):
            m.start()
            self.addCleanup(m.stop)

    def open_plan(self, verdict):
        """`factory plan open`'s result (the card and the pull request on task/1.p), read by the checker."""
        self.gh.add_issue(1, CARD, labels=('factory', 'plan'), title='Plan: PRD')  # opened by the runner's account
        one = wave([task('A', ['R-1', 'R-2'])], ['R-1', 'R-2'])  # a new project's first wave holds one task
        self.pr = self.p.pr('1.p', dict(self.tm.PlanAndLessonsPRs.PLAN, **{'docs/plan/wave-1.json': one}))
        self.head = self.pr['head']['sha']
        for ctx in ('factory/scan', 'factory/test'):  # the runner's own gates, posted as its account
            self.gh.post_status(self.head, ctx, 'success', 'runner gate')
        self.p.run()  # the machine grades the head first (its own status is one of the checks the runner waits for)
        checker = tpc.Checker(self.gh, verdict=verdict)
        for _ in range(3):
            runner.tick(self.gh, self.cfg, self.root, launch=checker.launch, gate=tpc.no_gate)

    def offered(self):
        _, data = page.compute(self.p.root, self.p.cfg(), self.machine, {'failing': [], 'ok': True})
        return {i['item']: i for i in data['waiting']}

    def press(self, item, value):
        approvals.Store(self.store).put(
            {
                'item': item['item'],
                'version': item['version'],
                'value': value,
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )

    def test_a_clean_plan_is_offered_as_plan_n_with_its_head_and_a_record_for_that_offer_lands_it(self):
        self.open_plan('APPROVED')
        name = approvals.item('plan', self.pr['number'])
        items = self.offered()
        self.assertIn(name, items)
        self.assertEqual((items[name]['version'], items[name]['values']), (self.head, ['approve', 'hold']))
        self.assertIn('What you get', [h for h, _ in items[name]['screen']])  # the one screen is on this item
        self.assertNotIn(approvals.item('card', 1), items)  # no second item for the same plan
        self.assertIn('waiting for approvals', self.p.run()[0][0])
        self.press(items[name], 'approve')
        self.assertIn('merged: Task: 1.p', self.p.run()[0][0])

    def test_a_plan_with_the_checkers_questions_open_takes_hold_and_accept_and_accept_lands_it(self):
        self.open_plan('CHANGES_REQUESTED')
        name = approvals.item('plan', self.pr['number'])
        item = self.offered()[name]
        self.assertEqual((item['version'], item['values']), (self.head, ['hold', 'accept']))
        self.press(item, 'accept')
        self.assertIn('merged: Task: 1.p', self.p.run()[0][0])

    def test_under_review_a_plan_with_questions_is_not_offered_accept(self):
        self.p2 = None
        cfg = dict(self.cfg, approval_source='review')
        self.open_plan('CHANGES_REQUESTED')
        st = flow.read_state(self.gh.comments(1), 'runner-person')[1]
        f = {'is_plan': True, 'plan_pr': self.gh.prs_for_branch('task/1.p')[-1], 'plan_kind': 'plan', 'state': st}
        got = page.plan_items(f, {'waiting': 'questions'}, cfg)
        self.assertEqual(got[0]['values'], ['hold'])

    def test_a_record_for_another_name_of_the_plan_is_refused_on_the_page(self):
        self.open_plan('APPROVED')
        stale = {'item': approvals.item('card', '1.p'), 'version': self.head}
        self.press(stale, 'approve')
        self.assertNotIn('merged', self.p.run()[0][0])
        _, data = page.compute(self.p.root, self.p.cfg(), self.machine, {'failing': [], 'ok': True})
        self.assertTrue(
            any('was not used' in n and 'not waiting for you any more' in n for n in data['notes']), data['notes']
        )


if __name__ == '__main__':
    unittest.main()
