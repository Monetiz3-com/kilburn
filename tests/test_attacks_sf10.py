"""Main moving does not cancel the owner's approval of an unrelated card. A clean merge of main keeps the owner's
record, as it keeps reviews, by the same carry rule. Through the merge job."""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import approvals
from sfk.common import DEFAULTS

CHECK = 'Factory check: build_checker\nthe tests pass'


class MainMoves(unittest.TestCase):
    def setUp(self):
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.applied = Path(tempfile.mkdtemp()) / 'applied'
        self.p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.applied),
            },
            files=FEATURE,
        )
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.head = self.pr['head']['sha']
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', CHECK)

    def record(self, version, value='approve', at='2030-01-01T10:00:00Z'):
        approvals.Store(self.store).put(
            {
                'item': approvals.item('card', 'T1'),
                'version': version,
                'value': value,
                'who': 'the-owner',
                'at': at,
                'via': 'test',
            }
        )

    def test_an_unrelated_change_on_main_keeps_the_owners_record_for_the_card(self):
        self.record(self.head)
        self.p.main_commit('an unrelated landing', {'other.txt': 'x\n'})
        out = []
        for _ in range(6):
            out.append(self.p.run()[0][0])
            if 'T1' in self.p.landed():
                break
        self.assertIn('T1', self.p.landed(), out)  # it landed on the record the owner gave for the version it read

    def test_a_change_to_the_cards_own_files_does_not_carry_the_record(self):
        self.record(self.head)
        self.p.main_commit('a conflicting landing', {'src/feature.txt': 'other\n'})
        for _ in range(4):
            self.p.run()
        self.assertNotIn('T1', self.p.landed())

    def moved(self):
        """Main moves by an unrelated landing and the branch is brought up to date: the new head the owner can read."""
        self.p.main_commit('an unrelated landing', {'other.txt': 'x\n'})
        self.p.gh.update_branch(self.pr['number'], self.head)
        new = self.p.gh.pr(self.pr['number'])['head']['sha']
        self.assertNotEqual(new, self.head)
        return new

    def passes(self, k=5):
        for _ in range(k):
            self.p.run()

    def test_approve_then_main_moves_then_hold_on_the_new_version_nothing_lands(self):
        self.record(self.head, 'approve', '2030-01-01T10:00:00Z')
        new = self.moved()
        self.record(new, 'hold', '2030-01-01T11:00:00Z')  # a later decision of the owner's beats the carried approval
        self.passes()
        self.assertNotIn('T1', self.p.landed())

    def test_a_hold_on_the_current_version_always_holds_whatever_its_time_stamp_says(self):
        self.record(self.head, 'approve', '2030-01-01T12:00:00Z')
        new = self.moved()
        self.record(new, 'hold', '2030-01-01T09:00:00Z')  # a clock that is behind: still a hold on this very version
        self.passes()
        self.assertNotIn('T1', self.p.landed())

    def test_any_later_record_of_the_owner_ends_the_carry_whatever_it_says_or_names(self):
        for value, version in (('hold', None), ('drop', None), ('hold', 'older')):
            with self.subTest(value=value, version=version):
                self.setUp()
                self.record(self.head, 'approve', '2030-01-01T10:00:00Z')
                self.moved()
                self.record(version and 'f' * 40 or self.head, value, '2030-01-01T11:00:00Z')
                self.passes()
                self.assertNotIn('T1', self.p.landed())

    def test_hold_then_main_moves_then_approve_the_new_version_it_lands(self):
        self.record(self.head, 'hold', '2030-01-01T10:00:00Z')
        new = self.moved()
        self.record(new, 'approve', '2030-01-01T11:00:00Z')  # the later decision wins
        self.passes()
        self.assertIn('T1', self.p.landed())


if __name__ == '__main__':
    unittest.main()
