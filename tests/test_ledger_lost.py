"""What happens today when the ledger of records already acted on is lost and the owner's records are read again: a
record binds to the exact version of what it was given for, so a re-read finds nothing that is still offered."""

import shutil
import unittest
from pathlib import Path

import test_attacks_owner as owner

from sfk import decisions
from sfk.common import halt_file


class LedgerLost(unittest.TestCase):
    setUp, page, halt_team, press, item = (
        owner.Halts.setUp,
        owner.Halts.page,
        owner.Halts.halt_team,
        owner.Halts.press,
        owner.Halts.item,
    )

    def applied(self):
        return Path(self.p.cfg()['approval_applied'])

    def apply(self):
        return decisions.apply(self.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_a_lifted_halt_that_comes_again_is_not_lifted_by_the_old_record_after_the_ledger_is_lost(self):
        self.halt_team()
        first = self.item('team')[0]['version']
        self.press('team', first)
        self.assertEqual(len(self.apply()), 1)  # the owner started the team again
        self.assertFalse(halt_file(self.p.root).exists())
        shutil.rmtree(self.applied(), ignore_errors=True)  # the ledger is lost
        self.halt_team()  # the very same halt comes again
        again = self.item('team')[0]['version']
        self.assertNotEqual(first, again)  # it is a new halt: the old record is for the old one
        self.assertEqual(self.apply(), [])
        self.assertTrue(halt_file(self.p.root).exists())  # still halted: nothing was lifted a second time

    def test_a_record_read_again_after_the_ledger_is_lost_finds_nothing_offered_when_nothing_changed(
        self,
    ):
        self.halt_team()
        self.press('team', self.item('team')[0]['version'])
        self.apply()
        shutil.rmtree(self.applied(), ignore_errors=True)
        self.assertEqual(self.apply(), [])  # nothing is offered any more, so nothing is read as an answer


if __name__ == '__main__':
    unittest.main()
