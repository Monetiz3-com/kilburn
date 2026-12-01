"""The owner's press is written in the cloud store; the machine pass copies it to its own folder with the command from
config on main before it reads it. Nothing here runs in a real account: the cloud store is a folder and the copy
command a shell script."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_mergejob import FEATURE, Project

from sfk import approvals, mergejob

PLAIN_COPY = 'cp "$1"/*.json "$2"/'  # the plain copy of the old form: safe now, the second argument is a fresh folder


class RecordsReachTheMachine(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.cloud = self.tmp / 'cloud'
        self.cloud.mkdir()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()

    def project(self, sync):
        p = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'machine'),
                'approval_applied': str(self.tmp / 'applied'),
                'approval_sync': sync,
                'page_issue': 7,
            },
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        # the press the cloud's approval function wrote
        approvals.Store(self.cloud).put(
            {
                'item': 'card/T1',
                'version': pr['head']['sha'],
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        return p

    def pull(self, body):
        path = self.tmp / 'pull.sh'
        path.write_text('#!/bin/sh\n' + body)
        path.chmod(0o755)
        return str(path)

    def test_a_press_in_the_cloud_store_lands_the_change_through_the_command_from_config(self):
        pull = self.pull(PLAIN_COPY)
        p = self.project([pull, str(self.cloud), '{store}'])
        said = []
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertIn('T1', p.landed(), said)  # what the machine said is the first thing to read when it fails

    def test_without_the_command_the_press_never_reaches_the_machine_and_nothing_lands(self):
        p = self.project([])
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertNotIn('T1', p.landed())

    def test_a_command_that_fails_lands_nothing_and_says_so(self):
        p = self.project([self.pull('echo cloud unreachable >&2; exit 4'), '{store}'])
        said = []
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertNotIn('T1', p.landed())
        self.assertTrue(any('approval_sync failed' in str(x) for x in said), said)

    def test_set_up_check_names_a_page_with_buttons_but_no_way_to_bring_the_presses_in(self):
        from onboarding import setup

        p = self.project([])
        said = []
        setup.check_setup(dict(p.cfg(), approve_url='https://approve.example.org/press'), said.append, p.root)
        self.assertTrue(any('approval_sync is not set' in x for x in said), said)


if __name__ == '__main__':
    unittest.main()
