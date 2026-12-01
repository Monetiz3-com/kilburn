"""A5 (T14, audit): a changed requirement voids the owner's records for the card as well as its reviews. The walk
brings a card to the point where only the owner's record is missing. The requirement the card serves changes on main
and the build's branch is brought up to date with main; the owner's record for that head arrives before the runner has
seen the change. The runner then sends the card back to the spec step and posts the void on GitHub; the record, for a
version built under the old requirement, must not land the card on the machine's passes after it. The runner and the
machine keep separate folders and ledgers (the machine may run on another computer): the void is on GitHub only.

Three tests make the negative one able to fail: the same record lands the card when the runner has not voided it
(control), a record for a new head lands it after the void, and the void is a comment of the runner's on the card."""

import os
import unittest
from unittest import mock

from _paths import slow

from walk import Walk

from repo_helpers import git_
from sfk import approvals, flow, mergejob, runner

OLD = '- R-1: a user can export a report as CSV'
NEW = '- R-1: a user can export a report as CSV with a header row'
ENV = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T11:00:00Z'}


@slow
class TheOwnersRecordAfterARequirementChanges(unittest.TestCase):
    def setUp(self):
        w = self.w = Walk()
        names = [fn.__name__ for fn, _ in Walk.STEPS]
        upto = names.index('the_machine_waits_for_the_owners_record') + 1  # the card waits for the owner's record
        for fn, _ in Walk.STEPS[:upto]:
            fn(w)
            w.settle()
        self.build = [p for p in w.job.prs if p['head']['ref'] == 'task/%d' % w.card][-1]
        old = self.build['head']['sha']
        git_(w.p.root, 'fetch', '-q', 'origin')
        git_(w.p.root, 'checkout', '-q', '-B', 'main', 'origin/main')
        prd = w.p.root / 'docs/program/PRD.md'
        w.p.main_commit('the requirement changes', {'docs/program/PRD.md': prd.read_text().replace(OLD, NEW)})
        w.job.update_branch(self.build['number'], old)  # the build is up to date with the new main
        self.head = w.job.pr(self.build['number'])['head']['sha']
        self.assertNotEqual(self.head, old)
        self.record(self.head)  # the owner's record for the version it read, before the runner saw the change

    def record(self, head):
        self.w.signed_record(approvals.item('card', str(self.w.card)), head, 'approve', '2030-01-01T10:00:00Z')

    def runner_pass(self):
        with mock.patch.dict(os.environ, ENV):
            runner.tick(self.w.gh, self.w.runner_cfg(), self.w.runner_root, launch=self.w.launch)

    def machine_passes(self, k=3):
        w = self.w
        with mock.patch.dict(os.environ, ENV):
            for _ in range(k):
                head = w.job.pr(self.build['number'])['head']['sha']
                for ctx in ('factory/scan', 'factory/test'):  # the runner's gates on the head
                    w.job.post_status(head, ctx, 'success', 'runner gate')
                mergejob.machine_once(w.job, w.p.cfg(), w.p.root, out=lambda *_: None)

    def landed(self):
        return str(self.w.card) in self.w.landed()  # the keys are task ids: the card's own, not its spec's

    def test_control_the_same_record_lands_the_card_when_the_runner_has_not_voided_it(self):
        self.machine_passes()
        self.assertTrue(self.landed(), self.w.landed())

    def test_a_record_written_before_the_change_does_not_land_the_card_after_it(self):
        self.runner_pass()
        voided = flow.voided_heads(self.w.job.comments(self.w.card), self.w.cfg['accounts']['runner'])
        self.assertEqual(voided, {self.head})  # the void is on GitHub, a comment of the runner's on the card
        self.machine_passes()
        self.assertEqual(self.w.job.pr(self.build['number'])['head']['sha'], self.head)
        self.assertFalse(self.landed(), self.w.landed())

    def test_a_record_for_a_new_version_lands_it_after_the_void(self):
        self.runner_pass()
        self.w.p.main_commit('an unrelated landing', {'elsewhere.txt': 'x\n'})
        self.w.job.update_branch(self.build['number'], self.head)  # a new head: nothing carries the voided record
        new = self.w.job.pr(self.build['number'])['head']['sha']
        self.assertNotEqual(new, self.head)
        self.machine_passes()
        self.assertFalse(self.landed(), self.w.landed())  # the old record still counts for nothing
        self.record(new)
        self.machine_passes()
        self.assertTrue(self.landed(), self.w.landed())

    def test_only_the_runners_own_comment_voids_a_record(self):
        line = flow.void_line('a' * 40)
        mine = {'body': line, 'user': {'login': 'Runner'}}
        other = {'body': line.replace('a', 'b'), 'user': {'login': 'someone'}}
        self.assertEqual(flow.voided_heads([mine, other], 'runner'), {'a' * 40})


if __name__ == '__main__':
    unittest.main()
