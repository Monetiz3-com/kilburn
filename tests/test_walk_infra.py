"""The step of the demo walk for an infrastructure change fails when what it stands on is taken away: the owner's
records (none, or the first only), the owner's mark on a record (the check that refuses an unmarked one, and the
sealing that marks one), and the reader's rules for a known kind. It leaves no folder behind."""

import contextlib
import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import walk_infra
from infra import apply
from infra import page as infra_page
from infra import words as infra_words

from sfk import approvals, infrarules


def broken(**changes):
    """`real_owner_checks` with one of the real checks then taken away, for the run of the step."""
    real = _paths.real_owner_checks

    @contextlib.contextmanager
    def checks(*args, **kw):
        with real(*args, **kw), contextlib.ExitStack() as stack:
            for name, fn in changes.items():
                stack.enter_context(mock.patch.object(approvals, name, fn))
            yield

    return mock.patch.object(_paths, 'real_owner_checks', checks)


class TheStepNeedsTheOwnersRecords(unittest.TestCase):
    STEP = staticmethod(
        walk_infra.an_infrastructure_change_is_planned_approved_twice_applied_once_and_drift_opens_one_card
    )

    def fails(self, patch, words):
        with patch:
            with self.assertRaises(AssertionError) as why:
                self.STEP(object())
        self.assertIn(words, str(why.exception))

    def test_the_step_passes_with_both_records_and_leaves_no_folder_behind(self):
        before = set(os.listdir(tempfile.gettempdir()))
        self.STEP(object())
        self.assertEqual(set(os.listdir(tempfile.gettempdir())) - before, set())

    def test_with_no_record_of_the_owner_the_step_fails_in_words(self):
        self.fails(mock.patch.object(walk_infra, 'press', lambda *_: None), 'record of the first yes was not used')

    def test_with_only_the_first_record_the_step_fails_because_nothing_was_applied(self):
        real, seen = walk_infra.press, []
        patch = mock.patch.object(
            walk_infra, 'press', lambda *a: seen.append(1) or (real(*a) if len(seen) == 1 else None)
        )
        self.fails(patch, 'applied 0 times, not once')

    def test_a_check_of_the_mark_that_lets_an_unmarked_record_pass_fails_the_step(self):
        self.fails(broken(mark_problem=lambda rec, cfg, store_dir: ''), 'a record the owner never marked')

    def test_an_owners_command_that_writes_no_mark_fails_the_step(self):
        self.fails(broken(seal=lambda store, rec: rec), 'record of the first yes was not used')

    def test_without_the_reasons_for_a_known_kind_the_step_fails(self):
        self.fails(mock.patch.object(infrarules, 'wide', lambda *_: []), 'opens a security group to the whole world')

    def test_without_the_row_of_a_landed_change_the_owner_is_stuck_and_the_step_fails(self):
        row = infra_page.row
        patch = mock.patch.object(infra_page, 'row', lambda *a, **k: None if len(a) > 7 and a[7] else row(*a, **k))
        self.fails(patch, 'the owner is stuck')


class TheStepOfTheLostFolder(unittest.TestCase):
    """The step that loses `.factory/infra` fails when what refuses is taken away."""

    STEP = staticmethod(walk_infra.an_infrastructure_apply_with_the_folder_of_this_computer_lost_is_refused_not_guessed)

    def fails(self, patch, words):
        with patch:
            with self.assertRaises(AssertionError) as why:
                self.STEP(object())
        self.assertIn(words, str(why.exception))

    def test_the_step_passes_and_leaves_no_folder_behind(self):
        before = set(os.listdir(tempfile.gettempdir()))
        self.STEP(object())
        self.assertEqual(set(os.listdir(tempfile.gettempdir())) - before, set())

    def test_if_a_lost_ledger_read_as_zero_the_apply_goes_ahead_and_the_step_fails(self):
        self.fails(mock.patch.object(apply, 'lost', lambda *a: False), 'the apply went ahead on the first yes')

    def test_if_the_cost_in_the_status_is_not_used_the_total_is_not_rebuilt_and_the_step_fails(self):
        real = apply.missing
        patch = mock.patch.object(apply, 'missing', lambda *a: {k: None for k in (real(*a) or {})})
        self.fails(patch, 'the rebuilt total did not let the first yes apply')

    def test_without_the_sentence_of_the_lost_total_on_the_page_the_step_fails(self):
        self.fails(mock.patch.object(infra_words, 'UNCHECKED', 'nothing is said'), 'does not offer the second yes')

    def test_if_a_saved_plan_that_is_gone_is_taken_for_present_the_step_fails(self):
        real = apply.saved
        patch = mock.patch.object(
            apply,
            'saved',
            lambda root, h: (
                dict(real(root, h))
                if (apply.keep_dir(root, h) / 'plan.bin').exists()
                else {
                    'hash': h,
                    'cost': None,
                    'made': [],
                    'changed': [],
                    'removed': [],
                    'replaced': [],
                    'wide': [],
                    'unknown': [],
                    'risky': [],
                    'words': '',
                }
            ),
        )
        self.fails(patch, 'staging does not say the saved plan is gone')


if __name__ == '__main__':
    unittest.main()
