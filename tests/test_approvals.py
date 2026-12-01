"""Approval records: one format, a write-once store, and a reader that refuses what it should not honour."""

import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import approvals
from sfk.common import FactoryError

CFG = {
    'owners': ['Olive'],
    'approval_accounts': ['dash'],
    'accounts': {'builder': 'bob', 'reviewer': 'rita', 'reviewer2': '', 'merger': 'mia'},
    'approval_source': 'records',
}
V1, V2 = 'a' * 40, 'b' * 40
ITEMS = {
    'card-1': {'version': V1, 'values': ['approve', 'hold']},
    'card-2': {'version': V2, 'values': ['drop', 'more']},
}


PLAIN_COPY = 'cp "$1"/*.json "$2"/'  # the plain copy of the old form: safe now, the second argument is a fresh folder


def rec(item='card-1', version=V1, value='approve', who='olive', at='2030-01-01T10:00:00Z', via='page'):
    return {'item': item, 'version': version, 'value': value, 'who': who, 'at': at, 'via': via}


class Dirs:
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.store = approvals.Store(base / 'records')
        self.applied = approvals.Applied(base / 'applied')

    def read(self, cfg=CFG, items=ITEMS):
        return approvals.read(self.store, self.applied, cfg, items)


class Hold(Dirs, unittest.TestCase):
    CFG = dict(CFG, hold_deadline_hours=72)

    def setUp(self):
        Dirs.setUp(self)
        patch = mock.patch.dict('os.environ', {'FACTORY_NOW': '2030-01-02T10:00:00Z'})
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_hold_within_its_deadline_is_honoured(self):
        self.store.put(rec(value='hold', at='2030-01-01T10:00:00Z'))
        ok, refused = self.read(self.CFG)
        self.assertEqual([r['value'] for r in ok], ['hold'])
        self.assertEqual(approvals.held_at(ok), '2030-01-01T10:00:00Z')

    def test_a_later_approval_replaces_an_earlier_hold_instead_of_conflicting_with_it(self):
        self.store.put(rec(value='hold', at='2030-01-01T10:00:00Z'))
        self.store.put(rec(value='approve', at='2030-01-01T12:00:00Z'))
        ok, refused = self.read(self.CFG)
        self.assertEqual([r['value'] for r in ok], ['approve'])
        self.assertTrue(any('a later decision replaced the hold' in why for _, why in refused), refused)

    def test_a_hold_after_an_approval_is_still_a_conflict_a_person_decides(self):
        self.store.put(rec(value='approve', at='2030-01-01T10:00:00Z'))
        self.store.put(rec(value='hold', at='2030-01-01T12:00:00Z'))
        ok, refused = self.read(self.CFG)
        self.assertEqual(ok, [])
        self.assertTrue(all('conflicting decisions' in why for _, why in refused), refused)

    def test_a_hold_after_an_approval_stays_a_conflict_when_the_hold_runs_out(self):
        self.store.put(rec(value='approve', at='2029-12-20T10:00:00Z'))
        self.store.put(rec(value='hold', at='2029-12-20T12:00:00Z'))  # older than 72 hours at the time of the read
        ok, refused = self.read(self.CFG)
        self.assertEqual(ok, [])  # the approval does not land the change on its own on day four
        self.assertTrue(any('conflicting decisions' in why for _, why in refused), refused)

    def test_a_hold_past_its_deadline_no_longer_applies_and_does_not_block_a_later_approval(self):
        self.store.put(rec(value='hold', at='2029-12-20T10:00:00Z'))
        self.store.put(rec(value='approve', at='2030-01-02T09:00:00Z'))
        ok, refused = self.read(self.CFG)
        self.assertEqual([r['value'] for r in ok], ['approve'])
        self.assertTrue(any('hold ran out after 72 hours' in why for _, why in refused), refused)
        self.assertEqual(approvals.held_at(ok), '')


class Store(Dirs, unittest.TestCase):
    def test_a_record_is_a_file_named_by_the_hash_of_its_content_and_is_write_once(self):
        name = self.store.put(rec())
        self.assertEqual(name, approvals.name_of(rec()))
        self.assertEqual(self.store.put(rec()), name)  # the same content: the same one file
        files = list(self.store.dir.iterdir())
        self.assertEqual(len(files), 1)
        self.assertEqual(stat.S_IMODE(files[0].stat().st_mode) & 0o222, 0)  # read-only

    def test_a_put_never_replaces_a_file(self):
        name = self.store.put(rec())
        path = self.store.dir / name
        path.chmod(0o644)
        path.write_text('{}')
        with self.assertRaises(FactoryError):
            self.store.put(rec())  # same name, different content on disk: refuse, do not overwrite
        self.assertEqual(path.read_text(), '{}')

    def test_a_record_that_does_not_validate_is_never_written(self):
        with self.assertRaises(FactoryError):
            self.store.put(rec(value='bless'))


class Reader(Dirs, unittest.TestCase):
    def refused(self, reason):
        _, bad = self.read()
        self.assertEqual(len(bad), 1, bad)
        self.assertIn(reason, bad[0][1])
        return bad

    def put_raw(self, text, name=None):
        self.store.dir.mkdir(parents=True, exist_ok=True)
        name = name or approvals.name_of(rec())
        (self.store.dir / name).write_text(text)

    def test_a_valid_record_is_returned(self):
        self.store.put(rec())
        ok, bad = self.read()
        self.assertEqual((len(ok), bad), (1, []))
        self.assertEqual(ok[0]['item'], 'card-1')

    def test_a_malformed_record_is_refused(self):
        self.put_raw('not json')
        self.refused('not valid JSON')

    def test_a_record_with_a_missing_or_wrong_typed_field_is_refused(self):
        r = rec()
        del r['via']
        self.put_raw(json.dumps(r))
        self.refused('via')

    def test_an_unknown_extra_field_is_refused(self):
        self.put_raw(json.dumps(dict(rec(), extra=1)))
        self.refused('extra')

    def test_a_file_whose_name_is_not_the_hash_of_its_content_is_refused(self):
        self.put_raw(json.dumps(rec()), name='0' * 64 + '.json')
        self.refused('name')

    def test_someone_not_in_owners_is_refused(self):
        self.store.put(rec(who='mallory'))
        self.refused('not an owner')

    def test_owners_match_without_regard_to_case_and_the_dashboard_identity_counts(self):
        self.store.put(rec(who='OLIVE'))
        self.store.put(rec(item='card-2', version=V2, value='drop', who='dash'))
        ok, bad = self.read()
        self.assertEqual((len(ok), bad), (2, []))

    def test_an_agent_accounts_record_is_refused_by_records_as_under_review(self):
        cfg = dict(CFG, owners=['olive', 'Rita'])
        self.store.put(rec(who='rita'))
        ok, bad = self.read(cfg)  # an agent's account is never the owner, by records as by reviews
        self.assertEqual(ok, [])
        self.assertIn('agent account', bad[0][1])
        self.assertIn('agent account', approvals.who_problem('rita', dict(cfg, approval_source='review')))

    def test_a_version_other_than_the_items_current_one_is_refused(self):
        self.store.put(rec(version=V2))
        self.refused('current version')

    def test_an_item_that_is_not_waiting_is_refused(self):
        self.store.put(rec(item='card-9'))
        self.refused('not waiting')

    def test_a_value_the_item_does_not_offer_is_refused(self):
        self.store.put(rec(value='drop'))
        self.refused('does not offer')

    def test_a_value_outside_the_known_six_is_refused(self):
        self.put_raw(json.dumps(rec(value='bless')))
        self.refused('value')

    def test_a_record_for_an_older_version_does_not_land_the_newer_one(self):
        self.store.put(rec(version='c' * 40))
        ok, bad = self.read()
        self.assertEqual(ok, [])
        self.assertEqual(len(bad), 1)

    def test_the_same_record_applied_twice_acts_once(self):
        self.store.put(rec())
        ok, _ = self.read()
        self.applied.mark(ok[0])
        ok, bad = self.read()
        self.assertEqual(ok, [])
        self.assertIn('already applied', bad[0][1])

    def test_two_records_for_the_same_decision_act_once(self):
        self.store.put(rec())
        self.store.put(rec(at='2030-01-01T10:00:05Z'))  # pressed twice: two files
        ok, bad = self.read()
        self.assertEqual(len(ok), 1)
        self.assertEqual(len(bad), 1)
        self.assertIn('already applied', bad[0][1])

    def test_two_different_decisions_for_one_item_and_version_are_all_refused(self):
        self.store.put(rec(value='approve', at='2030-01-01T10:00:10Z'))
        self.store.put(rec(value='hold', at='2030-01-01T10:00:11Z'))
        ok, bad = self.read()
        self.assertEqual(ok, [])
        self.assertEqual(len(bad), 2)
        for _, why in bad:
            self.assertIn('conflicting decisions for card-1', why)
            self.assertIn('approve, hold', why)

    def test_a_hold_that_was_applied_does_not_stop_a_later_approve_of_the_same_version(self):
        self.store.put(rec(value='hold'))
        ok, _ = self.read()
        self.applied.mark(ok[0])
        self.store.put(rec(value='approve', at='2030-01-02T10:00:00Z'))
        ok, bad = self.read()
        self.assertEqual([r['value'] for r in ok], ['approve'])
        self.assertEqual([why for _, why in bad], ['already applied'])  # the hold itself is history

    def test_decisions_for_other_items_or_versions_are_not_in_conflict(self):
        self.store.put(rec(value='approve'))
        self.store.put(rec(item='card-2', version=V2, value='drop'))
        ok, bad = self.read()
        self.assertEqual((len(ok), bad), (2, []))

    def test_a_store_folder_that_does_not_exist_yields_nothing(self):
        approvals.Store(Path(tempfile.mkdtemp()) / 'none')  # a folder that does not exist yields nothing
        ok, bad = self.read()
        self.assertEqual((ok, bad), ([], []))


class Source(unittest.TestCase):
    def test_the_setting_is_records_or_review_and_anything_else_is_refused(self):
        self.assertEqual(approvals.source({'approval_source': 'records'}), 'records')
        self.assertEqual(approvals.source({}), 'review')
        with self.assertRaises(FactoryError):
            approvals.source({'approval_source': 'chat'})

    def test_with_records_a_github_review_by_an_owner_does_not_count(self):
        self.assertNotEqual(approvals.source({'approval_source': 'records'}), 'review')
        self.assertEqual(approvals.source({'approval_source': 'review'}), 'review')


class Sync(Dirs, unittest.TestCase):
    def script(self, body):
        p = Path(tempfile.mkdtemp()) / 'pull.sh'
        p.write_text('#!/bin/sh\n' + body)
        p.chmod(0o755)
        return str(p)

    def test_new_records_are_copied_in_by_the_command_from_config(self):
        remote = Path(tempfile.mkdtemp())
        name = approvals.Store(remote).put(rec())
        cmd = self.script(PLAIN_COPY)
        cfg = dict(CFG, approval_sync=[cmd, str(remote), '{store}'])
        approvals.sync(cfg, self.store)
        self.assertTrue((self.store.dir / name).is_file())
        self.assertEqual(len(self.read()[0]), 1)

    def test_a_failing_command_is_an_error_not_silence(self):
        cfg = dict(CFG, approval_sync=[self.script('echo broken >&2; exit 3'), '{store}'])
        with self.assertRaises(FactoryError):
            approvals.sync(cfg, self.store)

    def test_no_command_means_nothing_is_copied(self):
        self.assertEqual(approvals.sync(CFG, self.store), False)


if __name__ == '__main__':
    unittest.main()
