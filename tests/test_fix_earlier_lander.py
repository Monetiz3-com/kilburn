"""A change the factory's own earlier landing account merged, after it graded that very head, is not "merged without
the factory's approval" once the landing account has changed: but only when the owner's own record says that account
landed work before (set-up writes it when the account changes). A status from anyone else, or a name a settings file
lists, is no proof."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt

from repo_helpers import Project
from sfk import answers

HEAD = 'a' * 40
PR = {'number': 4, 'head': {'sha': HEAD, 'ref': 'task/P1'}}


class Gh:
    def __init__(self, merged_by, statuses):
        self.merged_by, self.rows = merged_by, statuses

    def login(self):
        return 'new-lander'

    def pr(self, n):
        return {'merged_by': {'login': self.merged_by}}

    def statuses(self, sha):
        return self.rows if sha == HEAD else []

    def comments(self, n):
        return []


def status(ctx, who, state='success'):
    return {'context': ctx, 'state': state, 'description': 'x', 'creator': {'login': who}}


class TheEarlierLandersMerge(unittest.TestCase):
    def setUp(self):
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        mock.patch.dict('os.environ', {'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project(
            {
                'approval_store': str(self.outside / 'records'),
                'owners': ['olive'],
                'accounts': dict(Project().cfg()['accounts'], merger='new-lander'),
            }
        )
        self.cfg = self.p.cfg()

    def sign(self, account='old-lander'):
        answers.record_former(self.cfg, self.p.root, account, 'olive')  # what set-up writes, as the owner's own

    def found(self, merged_by, rows, cfg=None, root=True):
        with mock.patch.object(adopt, 'counted_merges', return_value=[('P1', PR)]):
            return adopt.merged_without_approval(Gh(merged_by, rows), cfg or self.cfg, self.p.root if root else None)

    def test_a_merge_by_a_signed_earlier_lander_after_its_own_grade_is_the_factorys(self):
        self.sign()
        self.assertEqual(self.found('old-lander', [status('factory/grader', 'old-lander')]), [])

    def test_the_same_with_its_review_status_alone(self):
        self.sign()
        self.assertEqual(self.found('old-lander', [status('factory/review', 'old-lander')]), [])

    def test_a_stranger_who_posts_the_grade_and_merges_is_flagged_even_when_an_earlier_lander_is_signed(self):
        self.sign()
        self.assertEqual(len(self.found('a-person', [status('factory/grader', 'a-person')])), 1)

    def test_a_name_in_the_settings_with_its_stamp_is_no_proof(self):
        from freshstart import older

        forged = dict(self.cfg, former_landers=['old-lander'])
        older.stamp(forged)  # anyone can recompute the stamp
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')], forged)), 1)

    def test_with_no_signed_record_the_merge_is_flagged_and_the_page_says_what_would_have_made_it_the_factorys(self):
        rows = [status('factory/grader', 'old-lander')]
        self.assertEqual(len(self.found('old-lander', rows)), 1)
        with mock.patch.object(adopt, 'counted_merges', return_value=[('P1', PR)]):
            (item,) = adopt.merged_items(Gh('old-lander', rows), self.cfg, self.p.root)
        self.assertIn('set-up keeps a record, signed by you', item['sentence'])

    def test_a_record_for_another_account_is_none_for_this_one(self):
        self.sign('somebody-else')
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')])), 1)

    def test_a_hold_on_that_account_is_no_record_that_it_landed_work(self):
        from sfk import approvals

        approvals.Store(self.outside / 'records').put(
            {
                'item': answers.FORMER_ITEM,
                'version': answers.name_version('old-lander'),
                'value': 'hold',
                'who': 'olive',
                'at': '2030-01-01T08:00:00Z',
                'via': 'practice',
            }
        )
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')])), 1)

    def put(self, value, at, via='practice', account='old-lander'):
        from sfk import approvals

        approvals.Store(self.outside / 'records').put(
            {
                'item': answers.FORMER_ITEM,
                'version': answers.name_version(account),
                'value': value,
                'who': 'olive',
                'at': at,
                'via': via,
            }
        )

    def test_the_owners_newest_word_decides_a_later_hold_withdraws_it_and_a_later_approval_restores_it(self):
        rows = [status('factory/grader', 'old-lander')]
        self.put('approve', '2030-01-01T08:00:00Z')
        self.assertEqual(self.found('old-lander', rows), [])
        self.put('hold', '2030-01-01T08:05:00Z')
        self.assertEqual(len(self.found('old-lander', rows)), 1)
        self.put('approve', '2030-01-01T08:10:00Z')
        self.assertEqual(self.found('old-lander', rows), [])

    def test_a_hold_in_the_same_second_as_an_approval_wins(self):
        self.put('approve', '2030-01-01T08:00:00Z')
        self.put('hold', '2030-01-01T08:00:00Z')
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')])), 1)

    def real(self, via):
        """The same store, under a project that is real work in a container (main's settings say so: the reader never
        takes them from anywhere else)."""
        self.p = Project(
            {
                'approval_store': str(self.outside / 'records'),
                'owners': ['olive'],
                'mode': 'real',
                'sandbox': {'runtime': 'docker'},
                'accounts': dict(Project().cfg()['accounts'], merger='new-lander'),
            }
        )
        self.put('approve', '2030-01-01T08:00:00Z', via)
        return self.p.cfg()

    def test_a_practice_record_does_not_count_once_the_project_is_real_and_the_page_says_so(self):
        cfg = self.real('practice')
        rows = [status('factory/grader', 'old-lander')]
        self.assertEqual(len(self.found('old-lander', rows, cfg)), 1)
        with mock.patch.object(adopt, 'counted_merges', return_value=[('P1', PR)]):
            (item,) = adopt.merged_items(Gh('old-lander', rows), cfg, self.p.root)
        self.assertIn('a record made in practice mode does not count once the project is real', item['sentence'])

    def test_the_same_record_counts_in_practice(self):
        self.put('approve', '2030-01-01T08:00:00Z', 'practice')
        self.assertEqual(self.found('old-lander', [status('factory/grader', 'old-lander')]), [])

    def test_a_record_made_under_the_protection_the_project_has_now_counts(self):
        cfg = self.real('local')
        self.assertEqual(self.found('old-lander', [status('factory/grader', 'old-lander')], cfg), [])

    def test_with_no_place_for_the_records_nothing_is_believed(self):
        self.sign()
        no_store = dict(self.cfg, approval_store='')
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')], no_store)), 1)
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander')], root=False)), 1)

    def test_a_grade_that_failed_does_not_make_the_merge_the_factorys(self):
        self.sign()
        self.assertEqual(len(self.found('old-lander', [status('factory/grader', 'old-lander', 'failure')])), 1)

    def test_the_current_landing_account_is_as_before(self):
        self.assertEqual(self.found('new-lander', []), [])


if __name__ == '__main__':
    unittest.main()
