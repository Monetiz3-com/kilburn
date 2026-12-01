"""After the owner presses HOLD the page says the card is held and does not also say the press was not used."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_w13_page as base

from sfk import approvals, page


class HoldPress(unittest.TestCase):
    def setUp(self):
        cfg = {'approval_source': 'records', 'approval_store': str(Path(tempfile.mkdtemp()) / 'records')}
        self.p, _ = base.waiting_card(cfg)
        self.addCleanup(mock.patch.stopall)
        self.store = approvals.open_store(self.p.cfg(), self.p.root)[0]
        mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T11:00:00Z'}).start()
        self.item = self.data()['waiting'][0]

    def data(self):
        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})[1]

    def press(self, value, version=None):
        self.store.put(
            {
                'item': self.item['item'],
                'version': version or self.item['version'],
                'value': value,
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )

    def unused(self):
        return [n for n in self.data()['notes'] if 'was not used' in n]

    def test_a_hold_in_force_is_not_said_to_be_unused(self):
        self.press('hold')
        self.assertEqual(self.unused(), [])

    def test_a_hold_on_a_version_that_is_not_the_one_waiting_still_is(self):
        self.press('hold', version='2' * 40)
        self.assertEqual(len(self.unused()), 1)

    def test_a_hold_that_ran_out_is_said_so(self):
        self.press('hold')
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-10T11:00:00Z'}):  # past the hold's deadline
            said = self.unused()
        self.assertTrue(said and 'ran out' in said[0], said)


if __name__ == '__main__':
    unittest.main()
