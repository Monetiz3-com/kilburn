"""The secret scan finishes on a large project, says how far it is, keeps what it found, goes on from where
it stopped, and has a separate bounded pass over history. The generated projects are small in bytes."""

import contextlib
import io
import itertools
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import factory

from helpers import bind_unix, needs_sockets
from sfk import leaks, plan

TOKEN = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # built from parts: this file must scan clean


def project(**files):
    root = Path(tempfile.mkdtemp())
    (root / '.factory').mkdir()
    (root / '.factory' / 'config.json').write_text(
        json.dumps(
            {
                'repo': 'a/b',
                'accounts': {'builder': 'b', 'reviewer': 'r', 'merger': 'm', 'runner': 'u'},
                'owners': ['o'],
            }
        )
    )
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def scan(root, *args):
    out = io.StringIO()
    env = {'FACTORY_ROOT': str(root), 'FACTORY_SCAN_NO_LOCAL': '1'}
    with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out):
        rc = factory.main(['scan', str(root), *args])
    return rc, out.getvalue()


class AScanOfALargeProject(unittest.TestCase):
    def test_a_link_to_nowhere_does_not_stop_the_scan_and_the_finds_are_printed(self):
        root = project(**{'a/one.txt': 'key %s\n' % TOKEN, 'z/two.txt': 'fine\n'})
        (root / 'm-dangling').symlink_to('nowhere')
        rc, out = scan(root)
        self.assertEqual(rc, 1, out)
        self.assertIn('secret:', out)  # what it found is printed
        self.assertIn('could not be read', out)
        self.assertIn('m-dangling', out)  # and the path it could not read is named
        self.assertFalse((root / '.factory' / 'scan-state.json').exists())  # nothing for --resume to stop at again

    def test_copies_and_generated_folders_are_not_read_again_and_it_says_so(self):
        files = {'docs/a/original.md': 'key %s\n' % TOKEN, 'snapshots/s.md': 'key %s\n' % TOKEN, 'dist/x.js': TOKEN}
        files.update({'docs/b/copy%d.md' % i: 'key %s\n' % TOKEN for i in range(300)})  # byte-for-byte copies
        files.update({'src/f%d.py' % i: 'x = %d\n' % i for i in range(300)})
        root = project(**files)
        (root / 'src' / 'blob.bin').write_bytes(b'\0\1\2' * 100 + TOKEN.encode())  # a binary file is not text
        rc, out = scan(root)
        self.assertEqual(rc, 1)
        self.assertEqual(out.count('secret:'), 1, out)  # the first of the copies, once
        self.assertIn('docs/a/original.md', out)
        self.assertIn('300 byte-for-byte copies and 2 generated files (dist, snapshots) were not read', out)

    def test_a_project_that_lives_under_a_folder_called_build_is_still_read(self):
        root = project(**{'a.md': 'key %s\n' % TOKEN, 'b.md': 'other %s\n' % TOKEN[:-1] + 'Z'})
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(base), True)
        moved = base / 'build' / 'proj'  # only the folders inside the scanned one say what is generated
        moved.parent.mkdir()
        shutil.move(str(root), str(moved))
        self.assertEqual(scan(moved)[1].count('secret:'), 2)

    def test_a_scan_that_guards_something_going_out_reads_everything_a_binary_prefix_included(self):
        """Only the owner's whole-tree scan skips; a file named to the plan check or the publish check is read whole."""
        root = project(**{'docs/PRD.md': ''})
        (root / 'docs' / 'PRD.md').write_bytes(b'\0x\nsee ' + ('/ho' + 'me/alice/notes and ' + TOKEN).encode() + b'\n')
        (root / 'a.md').write_text('a\n')
        (root / 'b.md').write_text('a\n')  # a copy of a.md
        kinds = sorted(k for hits in leaks.scan_paths([root / 'docs' / 'PRD.md'], root, []).values() for k, _ in hits)
        self.assertEqual(kinds, ['path', 'secret'])
        found = leaks.scan_paths([root / 'a.md', root / 'b.md'], root, [])  # named files: no copy is left out
        self.assertEqual(found, {})
        self.assertEqual(scan(root)[0], 0)  # the owner's tree scan skips the binary: the plan check does not

    def test_a_stopped_scan_leaves_a_file_the_plan_ignores_and_holds_no_value(self):

        root = project(**{'a%d.md' % i: 'key %s %d\n' % (TOKEN, i) for i in range(12)})
        real, calls = leaks.scan_text, []

        def stopping(*a, **k):
            calls.append(1)
            if len(calls) == 6:
                raise KeyboardInterrupt
            return real(*a, **k)

        with (
            mock.patch.object(leaks, 'scan_text', stopping),
            mock.patch.object(leaks.time, 'monotonic', itertools.count(0, 6).__next__),
        ):
            scan(root)
        text = (root / '.factory' / 'scan-state.json').read_text()
        self.assertNotIn(TOKEN[:8], text)
        self.assertIn('.factory/scan-state.json', plan.IGNORE)

    def test_a_resumed_scan_still_says_what_an_earlier_part_of_it_could_not_read(self):
        files = {'b%02d.md' % i: 'fine %d\n' % i for i in range(12)}
        root = project(**files)
        (root / 'a-dangling').symlink_to('nowhere')  # read first, before the scan is stopped
        (root / 'a-blob.bin').write_bytes(b'\0\1\2' * 100)
        real, calls = leaks.scan_text, []

        def stopping(*a, **k):
            calls.append(1)
            if len(calls) == 6:
                raise KeyboardInterrupt
            return real(*a, **k)

        with (
            mock.patch.object(leaks, 'scan_text', stopping),
            mock.patch.object(leaks.time, 'monotonic', itertools.count(0, 6).__next__),
        ):
            scan(root)
        rc, out = scan(root, '--resume')
        self.assertIn('could not be read', out)
        self.assertIn('a-dangling', out)  # it was met before the stop, and the resumed scan still says so
        self.assertIn('a-blob.bin', out)  # and the binary file it left out
        self.assertFalse((root / '.factory' / 'scan-state.json').exists())

    def test_a_resumed_scan_ends_as_an_unbroken_one_does_nothing_found_but_not_all_read_is_exit_two(self):
        files = {'b%02d.md' % i: 'fine %d\n' % i for i in range(12)}
        broken, whole = project(**files), project(**files)
        for root in (broken, whole):
            (root / 'a-dangling').symlink_to('nowhere')
        real, calls = leaks.scan_text, []

        def stopping(*a, **k):
            calls.append(1)
            if len(calls) == 6:
                raise KeyboardInterrupt
            return real(*a, **k)

        with (
            mock.patch.object(leaks, 'scan_text', stopping),
            mock.patch.object(leaks.time, 'monotonic', itertools.count(0, 6).__next__),
        ):
            self.assertEqual(scan(broken)[0], 1)  # a stopped scan is not a clean one
        rc, out = scan(broken, '--resume')
        want_rc, want = scan(whole)
        self.assertEqual((rc, want_rc), (2, 2))
        last = lambda text: [x for x in text.splitlines() if x.startswith('scan: ') and 'file(s) with hits' in x]  # noqa: E731
        self.assertEqual(last(out), last(want))

    def test_a_scan_that_is_stopped_keeps_what_it_found_and_goes_on_where_it_stopped(self):
        files = {'a%02d.md' % i: ('key %s %d\n' % (TOKEN, i) if i % 7 == 0 else 'fine %d\n' % i) for i in range(30)}
        root = project(**files)
        real, calls = leaks.scan_text, []

        def stopping(*a, **k):
            calls.append(1)
            if len(calls) == 12:
                raise KeyboardInterrupt
            return real(*a, **k)

        with (
            mock.patch.object(leaks, 'scan_text', stopping),
            mock.patch.object(leaks.time, 'monotonic', itertools.count(0, 6).__next__),
        ):
            rc, out = scan(root)
        self.assertEqual(rc, 1)
        self.assertIn('stopped after 11 of 30 files', out)
        self.assertEqual(out.count('secret:'), 2, out)  # a00 and a07 were read
        self.assertIn('scan: 5 of 30 files', out)  # the progress line
        self.assertTrue((root / '.factory' / 'scan-state.json').exists())
        leaks.scan_paths([root / 'a00.md'], root, [])  # a scan that guards a push does not end the place to go on from
        self.assertTrue((root / '.factory' / 'scan-state.json').exists())
        calls.clear()
        with mock.patch.object(leaks, 'scan_text', lambda *a, **k: calls.append(1) or real(*a, **k)):
            rc, out = scan(root, '--resume')
        self.assertEqual(len(calls), 19)  # the 19 files after the 11 it had read, not all 30 again
        self.assertEqual(out.count('secret:'), 5, out)  # a00, a07, a14, a21, a28: what it had and the rest
        self.assertFalse((root / '.factory' / 'scan-state.json').exists())

    def test_a_secret_in_an_old_commit_is_found_by_the_history_pass_and_not_by_the_tree(self):
        root = project(**{'keep.md': 'fine\n', 'old.md': 'key %s\n' % TOKEN})
        env = dict(
            os.environ,
            GIT_AUTHOR_NAME='A',
            GIT_AUTHOR_EMAIL='a@users.noreply.github.com',
            GIT_COMMITTER_NAME='A',
            GIT_COMMITTER_EMAIL='a@users.noreply.github.com',
        )
        for cmd in (['init', '-q'], ['add', '-A'], ['commit', '-qm', 'one']):
            subprocess.run(['git', '-C', str(root), *cmd], check=True, env=env)
        (root / 'old.md').unlink()
        for cmd in (['add', '-A'], ['commit', '-qm', 'two']):
            subprocess.run(['git', '-C', str(root), *cmd], check=True, env=env)
        rc, out = scan(root)
        self.assertEqual((rc, 'secret:' in out), (0, False))
        rc, out = scan(root, '--history')
        self.assertEqual(rc, 1)
        self.assertIn('history:', out)
        self.assertEqual(out.count('secret:'), 1, out)
        self.assertIn('2 commit(s) read', out)
        rc, out = scan(root, '--history', '1')  # bounded: the last commit only
        self.assertEqual((rc, 'secret:' in out, '1 commit(s) read' in out), (0, False, True))
        hits, looked, why = leaks.scan_history(root, minutes=0)
        self.assertEqual(looked, 0)  # it stops inside the read of git, as the limit is passed, not after it
        self.assertIn('time limit', why)


class TheScanOutputAtSize(unittest.TestCase):
    def test_the_secrets_come_first_and_the_list_is_cut_at_two_hundred_files(self):
        # three thousand name hits used to come before the one key, with no summary
        files = {'a%04d.md' % i: 'the word acme-corp-internal here %d\n' % i for i in range(300)}
        files['zz-last.md'] = 'key %s\n' % TOKEN
        root = project(**files)
        (root / '.factory' / 'local-leak-terms.txt').write_text('acme-corp-internal\n')
        rc, out = scan(root)
        lines = out.splitlines()
        self.assertIn('scan: hits by kind: name 300, secret 1', out)
        self.assertEqual(rc, 1)
        first = [i for i, ln in enumerate(lines) if 'zz-last.md: secret:' in ln]
        self.assertEqual(len(first), 1, out)
        self.assertLess(first[0], 5)  # the key is near the top, not on line 301
        self.assertEqual(len([ln for ln in lines if ln.startswith(str(root))]), 200)
        self.assertIn('101 more file(s) with hits are not listed', out)


class AScanThatCannotReadEverything(unittest.TestCase):
    @needs_sockets
    def test_a_socket_in_the_tree_is_named_and_a_scan_with_no_hits_is_not_reported_as_clean(self):
        # a socket can be listed and cannot be opened, for any user: nothing may read as "no secrets"
        import socket

        root = project(**{'ok.txt': 'fine\n'})
        sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(sock.close)
        bind_unix(sock, root / 'm.sock')
        rc, out = scan(root)
        self.assertEqual(rc, 2, out)  # no hit, but not all of it was scanned
        self.assertIn('m.sock', out)
        self.assertIn('with hits in what could be read; 1 paths were not scanned', out)

    def test_a_folder_the_walk_cannot_enter_is_named(self):
        # what os.walk reports for a folder without permission (root can enter every folder, so it is reported here)
        root = project(**{'ok.txt': 'fine\n'})
        real = os.walk

        def walking(top, onerror=None, **kw):
            onerror(PermissionError(13, 'Permission denied', str(root / 'locked')))
            return real(top, onerror=onerror, **kw)

        with mock.patch.object(leaks.os, 'walk', walking):
            rc, out = scan(root)
        self.assertEqual(rc, 2, out)
        self.assertIn('locked', out)

    def test_a_file_and_a_folder_without_permission_are_named_and_the_rest_is_still_scanned(self):
        if os.geteuid() == 0:  # root reads everything: the socket test above holds the case that root can run
            self.skipTest('run as root: permissions are not checked here')
        root = project(**{'a/one.txt': 'key %s\n' % TOKEN, 'locked/hidden.txt': 'x\n', 'same-size.txt': 'x' * 10})
        (root / 'noperm.txt').write_text('x' * 10)  # the same size as another file: the identity read opens it
        (root / 'noperm.txt').chmod(0)
        (root / 'locked').chmod(0)
        self.addCleanup((root / 'locked').chmod, 0o755)
        rc, out = scan(root)
        self.assertEqual(rc, 1, out)
        self.assertIn('secret:', out)
        self.assertIn('noperm.txt', out)
        self.assertIn('locked', out)


class AScanInsideOneLargeFile(unittest.TestCase):
    def test_a_large_file_gives_progress_lines_of_its_own_and_not_one_at_its_end(self):
        # the line used to come only between files
        root = project(**{'big.txt': 'x' * (5 << 20)})
        clock = itertools.count(0, 6)  # every look at the clock is six seconds later
        with mock.patch.object(leaks.time, 'monotonic', lambda: next(clock)):
            rc, out = scan(root)
        lines = [ln for ln in out.splitlines() if ln.startswith('scan:') and '(in ' in ln and 'big.txt' in ln]
        self.assertGreaterEqual(len(lines), 3, out)

    def test_text_with_a_utf16_mark_is_read_and_other_binary_files_are_counted_and_named(self):
        # a key in UTF-16 text was missed with no word about it; a skipped file is said
        root = project()
        (root / 'wide.txt').write_bytes(b'\xff\xfe' + ('key %s\n' % TOKEN).encode('utf-16-le'))
        (root / 'blob.bin').write_bytes(b'\0\1\2' * 100)
        rc, out = scan(root)
        self.assertEqual(rc, 1)
        self.assertIn('wide.txt: secret:', out)
        self.assertIn('binary files were not read', out)
        self.assertIn('blob.bin', out)


class AHugeCommitInTheHistory(unittest.TestCase):
    def test_the_history_pass_holds_a_bounded_piece_of_a_commit_and_still_finds_the_key_at_its_end(self):
        root = project()
        (root / 'big.txt').write_text(''.join('line %d of a long generated file\n' % i for i in range(60000)) + TOKEN)
        env = dict(os.environ, GIT_AUTHOR_NAME='A', GIT_AUTHOR_EMAIL='a@users.noreply.github.com')
        env.update(GIT_COMMITTER_NAME='A', GIT_COMMITTER_EMAIL='a@users.noreply.github.com')
        for cmd in (['init', '-q'], ['add', '-A'], ['commit', '-qm', 'one']):
            subprocess.run(['git', '-C', str(root), *cmd], check=True, env=env)
        seen, real = [], leaks.drained
        with (
            mock.patch.object(leaks, 'HISTORY_CHUNK', 64 * 1024),
            mock.patch.object(
                leaks,
                'drained',
                side_effect=lambda sha, lines, *a: seen.append(sum(map(len, lines))) or real(sha, lines, *a),
            ),
        ):
            rc, out = scan(root, '--history')
        self.assertEqual(rc, 1)
        self.assertEqual(out.count('secret:'), 2, out)  # the key once in the tree and once in the history
        self.assertGreater(len(seen), 10)  # the commit (2 MB of added text) was read in many pieces
        self.assertLess(max(seen), 64 * 1024 + 100)  # none larger than the bound and one line


if __name__ == '__main__':
    unittest.main()
