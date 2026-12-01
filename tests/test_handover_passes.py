"""Handing an approved change to the old queue: said once, never again while nothing changed, and never for a change
the observation says would have failed."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE, Project

from sfk import mergejob


class Old(unittest.TestCase):
    """A project whose old queue still lands work, the machine pass as the merge job runs it."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def machine(self, p):
        for pr in p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not p.gh.status_of(pr['head']['sha'], ctx):
                    p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)

    def project(self, **rules):
        p = Project(dict({'test_cmd': 'true', 'page_issue': 7}, **rules), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p


class Handover(Old):
    def merge_statuses(self, p, pr):
        return [s for s in p.gh.statuses(pr['head']['sha']) if s['context'] == 'factory/merge']

    def test_a_change_handed_over_is_not_said_again_on_every_pass(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        pr['labels'] = [{'name': 'ready-to-merge'}]
        said = len(self.merge_statuses(p, pr))
        for _ in range(3):
            result = self.machine(p)
        self.assertEqual(len(self.merge_statuses(p, pr)), said)  # no new status, so the loop can go idle
        self.assertFalse(result.acted, result)

    def test_an_approved_change_whose_observation_turns_to_would_fail_is_not_handed_over_again(self):
        from repo_helpers import manifest

        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge', adoption='observe')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)  # it passes its observation and is handed over
        self.assertIn(('label', pr['number'], ('ready-to-merge',)), p.gh.log)
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/merge')['description'], 'handed to the old queue')
        p.main_commit('what the task must show changes', manifest('T1', ['src/**'], 'test -f src/nothing.txt'))
        pr['labels'] = []  # the old queue's own workflow took its label off
        before = len([x for x in p.gh.log if x[0] == 'label'])
        self.machine(p)
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/observe')['state'], 'failure')
        self.assertEqual(len([x for x in p.gh.log if x[0] == 'label']), before)  # no label put back
        said = p.gh.status_of(pr['head']['sha'], 'factory/merge')['description']
        self.assertNotEqual(said, 'handed to the old queue')
        self.assertNotIn('withdrawn', said)  # the approvals stand: it is the change that would fail
        self.assertIn('would fail', said)
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/review')['state'], 'success')  # approved still


class TheNearestOrdinaryCase(Old):
    def test_an_observed_change_that_would_pass_and_is_approved_is_still_handed_over(self):
        p = self.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge', adoption='observe')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.machine(p)
        self.assertIn(('label', pr['number'], ('ready-to-merge',)), p.gh.log)


if __name__ == '__main__':
    unittest.main()
