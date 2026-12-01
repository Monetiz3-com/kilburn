""" "a record already applied acts once", proved across two machine passes. The owner's
approval of one version of one card lands it once; the same record cannot land the same version a second time, even
after the landing was reverted and the identical commit is offered again."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from repo_helpers import git_
from sfk import approvals, mergejob


class A18ARecordActsOnce(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / 'records'
        self.p = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
                'page_issue': 7,
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def pass_(self):
        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_an_approval_that_landed_a_version_cannot_land_the_same_version_again(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        head = pr['head']['sha']
        approvals.Store(self.store).put(
            {
                'item': 'card/T1',
                'version': head,
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        self.pass_()  # the first machine pass: the record is acted on
        self.assertIn('T1', self.p.landed())
        self.assertEqual(len(self.p.gh.merges), 1)
        # the landing is reverted, and the identical commit is offered again on a new branch
        self.p.main_commit('Revert T1\n\nReverts: T1', {'src/feature.txt': None})
        self.assertNotIn('T1', self.p.landed())
        git_(self.p.root, 'push', '-q', '-f', 'origin', '%s:refs/heads/task/T1' % head)
        body = 'Change.\n\nTask: T1\n\nUnproven: nothing beyond the acceptance tests.\n'
        again = self.p.gh.open_task_pr('task/T1', head, body)
        self.p.gh.review(again, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        lines = self.pass_()  # the second machine pass: the same record, already applied, acts no more
        self.assertEqual(len(lines), 1)
        self.assertIn('waiting for approvals', lines[0])
        self.assertEqual(len(self.p.gh.merges), 1)
        self.assertNotIn('T1', self.p.landed())


if __name__ == '__main__':
    unittest.main()
