"""The page's first items, in the one order the owner ruled: a secret found, main failing its own tests, production or
staging broken or rolled back, nothing checked since a time, changes held; then the owner's items; then the rest."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt, cutover
from reporting import heartbeat, pagenotes
from test_page import commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import gates, page, release, words


class Order(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': 7}), 1_700_000_000)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def test_the_first_items_come_in_the_ruled_order_and_before_the_owners_items(self):
        for target, value in (
            (adopt, ('observed_findings', lambda gh, cfg, root=None: ['a secret was found'])),
            (gates, ('main_failing_since', lambda gh, cfg, sha: '2030-01-01T00:00:00Z')),
            (release, ('page_notes', lambda gh, cfg, root: ['production was rolled back'])),
            (heartbeat, ('stale_note', lambda gh, cfg, root: 'nothing has been checked since 2029')),
            (cutover, ('held_notes', lambda gh, cfg, root: ['2 changes held: the cut-over is at step 2'])),
            (pagenotes, ('stuck_notes', lambda gh, cfg: ['a service does not start'])),
        ):
            mock.patch.object(target, value[0], value[1]).start()
        self.gh.add_issue(3, 'no sections', labels=('factory',), title='Needs the owner')  # an item for the owner
        body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual(
            data['notes'][:6],
            [
                'a secret was found',
                'Main is failing its own tests, and has been since %s' % words.ago('2030-01-01T00:00:00Z'),
                'production was rolled back',
                'nothing has been checked since 2029',
                '2 changes held: the cut-over is at step 2',
                'a service does not start',
            ],
        )
        order = [
            body.index(x)
            for x in (
                'a secret was found',
                'Main is failing its own tests',
                'production was rolled back',
                'nothing has been checked since 2029',
                'changes held',
                'a service does not start',
            )
        ]
        self.assertEqual(order, sorted(order))
        self.assertLess(order[-1], body.index('#3'))  # then the items waiting for the owner decision, then the rest

    def test_with_nothing_wrong_there_are_no_first_items(self):
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual(data['notes'], [])


if __name__ == '__main__':
    unittest.main()
