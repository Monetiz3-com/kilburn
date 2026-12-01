"""The key of each of the machine's own urgent cards is made from the version, so that one failure is one card and a
second, different failure is a second: a constant key would make the second find the first one's card and open none."""

import copy
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG, FakeGitHub
from sfk import selfreport

ONE, TWO = 'a' * 40, 'b' * 40


class OneCardForEachFailure(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(CFG)
        self.cfg['accounts']['merger'] = 'bot-merge'
        self.gh = FakeGitHub(login=self.cfg['accounts']['merger'])  # the machine's own account opens its cards
        for p in (
            mock.patch.object(selfreport, 'files_between', lambda root, old, new: []),
            mock.patch.object(selfreport, 'streak', lambda root, sha, state: sha),  # each red is its own run
        ):
            p.start()
            self.addCleanup(p.stop)

    def cards(self):
        return [i for i in self.gh.issues_.values() if selfreport.MARKER in i['body']]

    def opened(self, call):
        """(the card of the first failure, the same failure again, a different one) and how many cards stand."""
        first, again, other = call(ONE), call(ONE), call(TWO)
        return first, again, other, len(self.cards())

    def check(self, call, prefix):
        first, again, other, count = self.opened(call)
        self.assertIsNotNone(first)
        self.assertIsNone(again, 'the same failure opened a second card')
        self.assertIsNotNone(other, "a different failure found the first one's card and opened none")
        self.assertEqual(count, 2)
        self.assertEqual(
            sorted(selfreport.MARKER + prefix + v[:12] for v in (ONE, TWO)),
            sorted(i['body'].split('\n')[-2] for i in self.cards()),
        )

    def test_a_red_main(self):
        self.check(lambda v: selfreport.main_red(self.gh, self.cfg, '/x', v, 'it broke'), 'main-red-')

    def test_a_failed_staging(self):
        self.check(lambda v: selfreport.staging_failed(self.gh, self.cfg, '/x', v, v, 'it broke'), 'staging-')

    def test_a_rolled_back_release(self):
        self.check(lambda v: selfreport.rolled_back(self.gh, self.cfg, '/x', v, '', 'it broke'), 'rollback-')


if __name__ == '__main__':
    unittest.main()
