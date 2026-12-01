"""AD12: what GitHub shows merged counts as landed only when the id is bound to the branch and the change was merged at
a head that passed the factory's own scan and test; the merge job's use of it is proven through a machine pass. Nothing
here runs in a real account."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_mergejob import FEATURE, Project

from repo_helpers import manifest
from sfk import mergejob


class Landed(unittest.TestCase):
    def project(self, files=None):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        p = Project({'page_issue': 7}, files=files or FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p

    def merged(self, p, task='T1', body=None, gates=True, creator='runner-person'):
        pr = p.pr(task, {'src/feature.txt': 'done\n'}, body=body)
        p.gh.protected = gates  # the old queue's merge of a change the factory never gated needs no protection
        for ctx in ('factory/grader', 'factory/review') + (('factory/scan', 'factory/test') if gates else ()):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok', creator=creator)  # the protection's own checks
        p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no task line here')
        return pr

    def landed(self, p):
        return adopt.landed(p.gh, p.cfg(), p.root, 'origin/main')

    def test_a_change_that_never_passed_the_factorys_gate_is_not_landed(self):
        p = self.project()
        self.merged(p, gates=False)
        self.assertNotIn('T1', self.landed(p))

    def test_ids_in_the_body_that_the_branch_does_not_carry_are_not_landed(self):
        p = self.project()
        self.merged(p, task='T2', body='Change.\n\nTask: T7\n\nTask: T8\n\nUnproven: nothing.\n')
        self.assertEqual({'T7', 'T8', 'T2'} & set(self.landed(p)), set())

    def test_a_change_the_gate_passed_and_the_old_queue_merged_is_landed(self):
        p = self.project()
        self.merged(p)
        self.assertIn('T1', self.landed(p))

    def test_checks_posted_by_the_builders_account_on_its_own_head_do_not_make_a_change_landed(self):
        p = self.project()
        self.merged(p, creator='bot-build')  # any account may post a status under any name
        self.assertNotIn('T1', self.landed(p))

    def test_with_the_checks_machine_the_two_checks_count_from_the_merger_only(self):
        p = self.project()
        p.gh.protected = True
        mine = dict(p.cfg(), checks_on='machine')
        for who, task in (('runner-person', 'T1'), ('bot-merge', 'T2')):
            pr = p.pr(task, {'src/feature.txt': 'done\n'})
            for ctx in ('factory/grader', 'factory/review', 'factory/scan', 'factory/test'):
                p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok', creator=who)
            p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no task line here')
        got = adopt.landed(p.gh, mine, p.root, 'origin/main')
        self.assertNotIn('T1', got)
        self.assertIn('T2', got)

    def test_the_merge_job_lets_a_task_that_depends_on_it_go_ahead(self):
        files = dict(FEATURE, **manifest('T2', ['src/two.txt'], 'test -f src/two.txt', depends=['T1']))
        p = self.project(files)
        self.merged(p)
        pr = p.pr('T2', {'src/two.txt': 'x\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate', creator='runner-person')
        lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(lines, ['#%d passed: landed on main' % pr['number']])


if __name__ == '__main__':
    unittest.main()
