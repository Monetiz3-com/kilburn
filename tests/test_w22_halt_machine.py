"""A pause of the team or the owner's halt starts no model run of any kind, the inbox proposer's included, and a landing
already approved still lands under a pause. Through the real machine pass (`mergejob.machine_once`), with the launch of
a model replaced by a stand-in that records that it was asked."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from inbox import store as inbox
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import agents, approvals, mergejob


class NoModelRunUnderAPauseOrAHalt(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project(
            {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.outside / 'records'), 'owners': ['olive']},
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.store = approvals.Store(self.outside / 'records')
        self.asked = []
        mock.patch.object(agents, 'launch', self.launch).start()
        inbox.write(self.p.gh, self.p.cfg(), 'please add an export', 'a person')  # an item nobody has looked at

    def launch(self, cfg, role, text, cwd, log_dir, task=None, root=None):
        self.asked.append(role)
        log = Path(tempfile.mkdtemp()) / 'agent.log'
        log.write_text('$ cmd\nexit 0\n--- prompt\n%s\n--- stdout\n{}\n--- stderr\n\n' % text)
        return True, log

    def press(self, scope, value):
        self.store.put(
            {
                'item': 'control/' + scope,
                'version': '1',
                'value': value,
                'who': 'olive',
                'at': '2030-01-01T08:00:00Z',
                'via': 'practice',
            }
        )

    def machine(self):
        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_without_a_pause_or_a_halt_the_proposer_runs_the_model(self):
        """The control, and the removal proof: the run is there to be stopped."""
        self.machine()
        self.assertTrue(self.asked)

    def test_under_a_pause_of_the_team_the_proposers_model_run_does_not_start_and_an_approved_landing_lands(self):
        self.press('team', 'pause')
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.machine()
        self.assertEqual(self.asked, [])
        self.assertIn('T1', self.p.landed())

    def test_under_the_owners_halt_the_proposers_model_run_does_not_start(self):
        self.press('halt', 'halt')
        self.machine()
        self.assertEqual(self.asked, [])


if __name__ == '__main__':
    unittest.main()
