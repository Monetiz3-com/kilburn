"""AD12: a factory change that someone else merged is landed (a fact), and when that version had no approval of
the factory's own, the page says so as an owner item that stays until the owner records it handled. Through a machine
pass and the page. Nothing here runs in a real account."""

import base64
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_audit_setup_key import keypair
from test_mergejob import FEATURE, Project

from sfk import mergejob, page

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))
import approve_handler  # noqa: E402


class MergedByAnother(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.tmp = Path(tempfile.mkdtemp())
        self.key = keypair(self.tmp, 'owner')
        self.p = Project(
            {
                'test_cmd': 'true',
                'page_issue': 7,
                'owners': ['the-owner'],
                'approval_public_key': str(self.key[1]),
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
                'approval_applied': str(self.tmp / 'applied'),
            },
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def merged_by(self, who, approved, tested='success'):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        self.p.gh.protected = approved  # the old queue merges a change the factory never approved with no protection
        for ctx in ('factory/grader', 'factory/scan', 'factory/test') + (('factory/review',) if approved else ()):
            self.p.gh.post_status(head, ctx, 'success', 'ok', creator='bot-merge' if ctx != 'factory/scan' else None)
        for ctx in ('factory/scan', 'factory/test'):  # the checks are the runner's own
            self.p.gh.post_status(
                head, ctx, tested if ctx == 'factory/test' else 'success', 'ok', creator='runner-person'
            )
        self.p.gh.merge_pr(pr['number'], head, 'Merged by someone', 'no task line here')
        self.p.gh.stored(pr['number'])['merged_by'] = {'login': who}
        return pr

    def data(self):
        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})[1]

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def items(self):
        return [i for i in self.data()['waiting'] if i['item'].startswith('merged/')]

    def test_a_change_merged_past_a_failing_check_is_not_landed_but_the_owner_is_told(self):
        self.merged_by('an-old-queue-bot', approved=False, tested='failure')
        self.assertNotIn('T1', adopt.landed(self.p.gh, self.p.cfg(), self.p.root, 'origin/main'))  # it did not pass
        self.machine()
        (item,) = self.items()  # but it is on main, and the page says so
        self.assertIn('T1', item['sentence'])

    def test_a_change_someone_else_merged_without_the_factorys_approval_is_landed_and_an_owner_item(self):
        self.merged_by('an-old-queue-bot', approved=False)
        self.assertIn('T1', adopt.landed(self.p.gh, self.p.cfg(), self.p.root, 'origin/main'))
        self.machine()
        (item,) = self.items()
        self.assertEqual(item['values'], ['handled'])
        self.assertIn("merged by an-old-queue-bot without the factory's approval", item['title'] + item['sentence'])

    def test_a_change_with_the_factorys_approval_or_merged_by_the_machine_is_no_item(self):
        self.merged_by('an-old-queue-bot', approved=True)
        self.machine()
        self.assertEqual(self.items(), [])

    def test_the_item_stays_until_the_owner_records_it_handled_and_then_goes(self):
        self.merged_by('an-old-queue-bot', approved=False)
        self.machine()
        self.machine()
        (item,) = self.items()  # still there on the next pass

        def sign(message):
            out = subprocess.run(
                ['openssl', 'dgst', '-sha256', '-sign', str(self.key[0])],
                input=message,
                check=True,
                capture_output=True,
            ).stdout
            return base64.b64encode(out).decode()

        ok, why = approve_handler.handle(
            {'identity': 'the-owner', 'item': item['item'], 'version': item['version'], 'value': 'handled'},
            approve_handler.DirStore(self.tmp / 'records'),
            self.data(),
            allowed=['the-owner'],
            now='2030-01-01T10:00:00Z',
            sign=sign,
        )
        self.assertTrue(ok, why)
        self.machine()
        self.assertEqual(self.items(), [])
        self.machine()
        self.assertEqual(self.items(), [])  # and it does not come back


if __name__ == '__main__':
    unittest.main()
