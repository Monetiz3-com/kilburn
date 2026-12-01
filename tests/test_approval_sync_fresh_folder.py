"""`approval_sync` never gets the store to write into. The command copies into a fresh empty folder the kit makes for
each call; the kit takes in only whole records the store does not hold, as read-only files. A plain `cp` (two
arguments, the second the folder) therefore works on every pass, for every account: records are read-only, and a copy
over one fails for any account but root, which is why the fault hid on machines that run tests as root. A held record
is never replaced."""

import base64
import contextlib
import errno
import io
import json
import os
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from test_approvals import CFG, rec

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import approvals
from sfk.common import FactoryError


class Case(unittest.TestCase):
    def setUp(self):
        base = Path(tempfile.mkdtemp())
        self.cloud = base / 'cloud'
        self.cloud.mkdir()
        self.store = approvals.Store(base / 'records')
        self.base = base

    def cmd(self, body):
        p = self.base / ('pull-%d.sh' % len(list(self.base.glob('pull-*'))))
        p.write_text('#!/bin/sh\n' + body)
        p.chmod(0o755)
        return [str(p), str(self.cloud), '{store}']

    def run_sync(self, body='cp "$1"/*.json "$2"/'):
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            approvals.sync(dict(CFG, approval_sync=self.cmd(body)), self.store)
        return said.getvalue()


class Sync(Case):
    def test_a_plain_copy_run_again_and_again_brings_each_record_in_once_as_read_only(self):
        name = approvals.Store(self.cloud).put(rec())
        for _ in range(3):  # three calls in one pass of the machine, and the next passes
            self.assertEqual(self.run_sync(), '')
        held = self.store.dir / name
        self.assertEqual(held.read_text(), (self.cloud / name).read_text())
        self.assertEqual(stat.S_IMODE(held.stat().st_mode), 0o444)
        self.assertEqual([p.name for p in self.store.files()], [name])  # no temporary file is left in the store

    def test_the_command_is_given_an_empty_folder_that_is_not_the_store_and_it_is_gone_after(self):
        approvals.Store(self.cloud).put(rec())
        self.run_sync()
        seen = self.base / 'seen'
        self.run_sync('echo "$2" > %s; ls -A "$2" | wc -l >> %s' % (seen, seen))
        folder, count = seen.read_text().split()
        self.assertNotEqual(Path(folder).resolve(), self.store.dir.resolve())
        self.assertEqual(count, '0')  # the records already held are not in it
        self.assertFalse(os.path.exists(folder))

    def test_a_copy_of_a_held_record_spelled_otherwise_is_silent_and_the_held_one_stays(self):
        name = approvals.Store(self.cloud).put(rec())
        self.run_sync()
        before = (self.store.dir / name).read_bytes()
        other = self.base / 'same-record-spelled-otherwise.json'  # whole, and named by its content, but other bytes
        other.write_text(json.dumps(rec(), indent=4))
        said = self.run_sync('cp %s "$2"/%s' % (other, name))
        self.assertEqual(said, '')
        self.assertEqual((self.store.dir / name).read_bytes(), before)

    def test_a_file_that_is_not_a_whole_record_is_left_out_and_said_in_the_note(self):
        name = approvals.Store(self.cloud).put(rec())
        self.run_sync('head -c 40 "$1"/%s > "$2"/%s; echo junk > "$2"/other.json' % (name, name))
        self.assertEqual(
            approvals.NOTES, ['2 files in the cloud store are not whole approval records and are ignored.']
        )  # one plain sentence: no hash, no brackets, no "and 0 wait"
        self.assertEqual(self.store.files(), [])

    def test_a_whole_record_under_a_name_that_is_not_the_hash_of_its_content_is_left_out(self):
        name = approvals.Store(self.cloud).put(rec())
        self.run_sync('cp "$1"/%s "$2"/%s' % (name, 'a' * 64 + '.json'))
        self.assertEqual(self.store.files(), [])

    def test_a_file_over_the_size_of_a_record_is_left_out_as_the_reader_would_refuse_it(self):
        name = approvals.Store(self.cloud).put(rec())
        big = self.base / 'big.json'
        big.write_text((self.cloud / name).read_text() + ' ' * approvals.MAX_BYTES)
        self.run_sync('cp %s "$2"/%s' % (big, name))
        self.assertEqual(self.store.files(), [])

    def test_a_hidden_file_is_never_taken_in(self):
        name = approvals.Store(self.cloud).put(rec())
        self.run_sync('cp "$1"/%s "$2"/.%s' % (name, name))
        self.assertEqual(self.store.files(), [])

    def test_at_most_so_many_new_records_are_taken_in_and_the_rest_wait_with_a_line_saying_so(self):
        for n in range(5):
            approvals.Store(self.cloud).put(rec(item='card-%d' % n))
        with mock.patch.object(approvals, 'TAKE_IN', 3):
            self.run_sync()
            self.assertEqual(len(self.store.files()), 3)
            self.assertEqual(approvals.NOTES, ['2 more files in the cloud store are read by the next pass.'])
            self.run_sync()  # the next sync takes the rest
        self.assertEqual(len(self.store.files()), 5)
        self.assertEqual(approvals.NOTES, [])

    def test_with_a_public_key_only_a_record_that_verifies_is_taken_in(self):
        from helpers import need_openssl

        need_openssl()
        key, pub = self.base / 'k.pem', self.base / 'k.pub'
        run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, **k)  # noqa: E731
        run('openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', str(key))
        run('openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(pub))
        unsigned = rec(item='card-1')
        good = dict(rec(item='card-2'))
        good['sig'] = base64.b64encode(
            run('openssl', 'dgst', '-sha256', '-sign', str(key), input=approvals.signed_text(good).encode()).stdout
        ).decode()
        for r in (unsigned, good):
            approvals.Store(self.cloud).put(dict(r))
        cfg = dict(CFG, approval_sync=self.cmd('cp "$1"/*.json "$2"/'), approval_public_key=str(pub))
        with contextlib.redirect_stderr(io.StringIO()):
            approvals.sync(cfg, self.store)
        self.assertEqual([p.name for p in self.store.files()], [approvals.name_of(good)])
        self.assertIn('not signed', approvals.NOTES[0])

    def test_the_number_of_records_one_sync_takes_in_is_two_hundred(self):
        self.assertEqual(approvals.TAKE_IN, 200)

    def test_a_quoted_store_in_the_text_form_is_refused_with_a_sentence_before_anything_runs(self):
        for quoted in ('"{store}"', "'{store}'"):
            with self.assertRaises(FactoryError) as caught:
                approvals.sync(dict(CFG, approval_sync='cp x %s' % quoted), self.store)
            self.assertIn('{store} in quotes', str(caught.exception))

    def test_the_text_form_of_the_setting_runs_as_a_command_and_not_character_by_character(self):
        name = approvals.Store(self.cloud).put(rec())
        script = self.cmd('cp "$1"/*.json "$2"/')[0]
        approvals.sync(dict(CFG, approval_sync='%s %s {store}' % (script, self.cloud)), self.store)
        self.assertTrue((self.store.dir / name).is_file())

    def test_a_file_system_with_no_hard_links_is_said_in_one_sentence(self):
        approvals.Store(self.cloud).put(rec())
        with mock.patch.object(os, 'link', side_effect=OSError(errno.EPERM, 'no links')):
            with self.assertRaises(FactoryError) as caught:
                self.run_sync()
            self.assertIn('no hard links', str(caught.exception))
            with self.assertRaises(FactoryError) as put:
                approvals.Store(self.base / 'other').put(rec())
        self.assertIn('no hard links', str(put.exception))

    def test_the_kits_own_leftovers_of_a_killed_run_older_than_a_day_are_cleared_and_a_fresh_one_is_kept(self):
        old, new = self.store.dir / '.new-old', self.store.dir / '.new-new'
        self.store.dir.mkdir(parents=True)
        for p in (old, new):
            p.write_text('x')
        long_ago = time.time() - 3 * 86400
        os.utime(old, (long_ago, long_ago))
        approvals.Store(self.cloud).put(rec())
        self.run_sync()
        self.assertFalse(old.exists())
        self.assertTrue(new.exists())

    def test_a_link_in_the_folder_is_not_followed_even_when_it_is_named_by_the_hash_of_what_it_reaches(self):
        elsewhere = self.base / 'elsewhere.json'  # a whole record outside the folder the command was given
        elsewhere.write_text(json.dumps(rec()))
        self.run_sync('ln -s %s "$2"/%s' % (elsewhere, approvals.name_of(rec())))
        self.assertEqual(self.store.files(), [])

    def test_a_failing_command_is_still_an_error_and_takes_nothing_in(self):
        approvals.Store(self.cloud).put(rec())
        with self.assertRaises(FactoryError) as caught:
            self.run_sync('cp "$1"/*.json "$2"/; echo broken >&2; exit 3')
        self.assertIn('approval_sync failed (3)', str(caught.exception))
        self.assertEqual(self.store.files(), [])


class Remembered(Case):
    """A rejected file is judged once; a sync in a machine pass runs once; the files judged in one sync are limited."""

    def junk(self, n=3):
        for i in range(n):
            (self.cloud / ('%064d.json' % i)).write_text('junk %d' % i)

    def test_a_rejected_file_is_not_judged_again_until_its_bytes_change(self):
        self.junk()
        judged = []
        real = approvals.unfit
        with mock.patch.object(approvals, 'unfit', lambda *a: judged.append(a[1]) or real(*a)):
            self.run_sync()
            self.run_sync()
            self.assertEqual(len(judged), 3)  # the second sync looked at none of them
            self.assertEqual(
                approvals.NOTES, ['3 files in the cloud store are not whole approval records and are ignored.']
            )
            (self.cloud / ('%064d.json' % 0)).write_text('junk changed')
            self.run_sync()
        self.assertEqual(len(judged), 4)  # the one whose bytes changed

    def test_the_memory_of_rejected_files_is_dropped_when_the_key_changes(self):
        self.junk(1)
        judged = []
        real = approvals.unfit
        for pub in ('', str(self.base / 'new.pub')):
            Path(pub or os.devnull).touch()
            cfg = dict(CFG, approval_sync=self.cmd('cp "$1"/*.json "$2"/'), approval_public_key=pub)
            with mock.patch.object(approvals, 'unfit', lambda *a: judged.append(1) or real(*a)):
                approvals.sync(cfg, self.store)
                approvals.sync(cfg, self.store)
        self.assertEqual(len(judged), 2)  # once for each key

    def test_at_most_so_many_new_files_are_judged_in_one_sync_and_the_rest_are_said(self):
        self.junk(5)
        with mock.patch.object(approvals, 'LOOKS', 2):
            self.run_sync()
            self.assertEqual(approvals.NOTES[0].count('files in the cloud store'), 2)
            self.assertIn('3 more files', approvals.NOTES[0])
            self.run_sync()
            self.run_sync()
        self.assertEqual(
            approvals.NOTES, ['5 files in the cloud store are not whole approval records and are ignored.']
        )

    def test_in_a_machine_pass_the_command_runs_once_and_a_failed_first_call_is_tried_again(self):
        counter = self.base / 'runs'
        cmd = self.cmd('echo x >> %s; cp "$1"/*.json "$2"/' % counter)
        approvals.Store(self.cloud).put(rec())
        with mock.patch.object(approvals, 'PASS', {}):
            for _ in range(3):
                approvals.sync(dict(CFG, approval_sync=cmd), self.store)
            self.assertEqual(len(counter.read_text().split()), 1)
        approvals.sync(dict(CFG, approval_sync=cmd), self.store)  # outside a pass every call runs
        self.assertEqual(len(counter.read_text().split()), 2)
        bad = self.cmd('echo y >> %s; exit 3' % counter)
        with mock.patch.object(approvals, 'PASS', {}):
            for _ in range(2):
                with self.assertRaises(FactoryError):
                    approvals.sync(dict(CFG, approval_sync=bad), self.store)
        self.assertEqual(counter.read_text().split().count('y'), 2)

    def test_the_machine_pass_opens_and_closes_the_once_a_pass_rule(self):
        from sfk import mergejob

        seen = []
        with mock.patch.object(mergejob, '_machine_once', lambda *a: seen.append(approvals.PASS) or 'done'):
            self.assertEqual(mergejob.machine_once(None, {}, None), 'done')
        self.assertEqual(seen, [{}])
        self.assertIsNone(approvals.PASS)


if __name__ == '__main__':
    unittest.main()
