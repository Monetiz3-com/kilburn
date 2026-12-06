"""0.9.3, native Windows (KI-39), piece 9: a file opened as one file of its own, with no link in its place
(`hostos.safeopen`), and the account's numbers (`hostos.account`). The POSIX side is tried for real; the Windows side
runs on this computer under the one seam's word, with the reparse-point look and the same-file look given stand-ins,
since only a Windows run can make a real junction."""

import errno
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck
from hostos import account, host, safeopen

from helpers import posix_only
from sfk import hook


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / 'real.txt').write_text('hello', encoding='utf-8')

    def read(self, fd):
        with os.fdopen(fd) as f:
            return f.read()


@posix_only('symbolic links, pipes and file numbers of a POSIX computer')
class OnThisComputer(Folder):
    def test_a_plain_file_opens_and_a_link_in_its_place_does_not(self):
        self.assertEqual(self.read(safeopen.open_file(self.tmp / 'real.txt')), 'hello')
        os.symlink(self.tmp / 'real.txt', self.tmp / 'link.txt')
        with self.assertRaises(OSError) as e:
            safeopen.open_file(self.tmp / 'link.txt')
        self.assertEqual(e.exception.errno, errno.ELOOP)
        self.assertEqual(self.read(safeopen.open_file(self.tmp / 'link.txt', follow=True)), 'hello')  # when asked to

    def test_a_pipe_nobody_writes_is_opened_without_waiting(self):
        os.mkfifo(self.tmp / 'pipe')
        fd = safeopen.open_file(self.tmp / 'pipe')
        self.addCleanup(os.close, fd)
        self.assertFalse(stat.S_ISREG(os.fstat(fd).st_mode))  # and the caller sees it is no file

    def test_a_name_in_a_folder_opens_and_a_missing_one_is_not_found(self):
        self.assertEqual(self.read(safeopen.open_in(str(self.tmp), 'real.txt')), 'hello')
        with self.assertRaises(FileNotFoundError):
            safeopen.open_in(str(self.tmp), 'none.txt')
        with self.assertRaises(FileNotFoundError):
            safeopen.open_in(str(self.tmp / 'nofolder'), 'real.txt')

    def test_a_link_for_the_name_or_for_the_folder_is_refused(self):
        os.symlink(self.tmp / 'real.txt', self.tmp / 'link.txt')
        with self.assertRaises(OSError):
            safeopen.open_in(str(self.tmp), 'link.txt')
        os.symlink(self.tmp, self.tmp / 'dirlink')
        with self.assertRaises(OSError):
            safeopen.open_in(str(self.tmp / 'dirlink'), 'real.txt')

    def test_a_file_is_made_with_its_mode_and_only_when_asked(self):
        fd = safeopen.open_in(str(self.tmp), 'new.txt', os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.write(fd, b'x')
        os.close(fd)
        self.assertEqual(stat.S_IMODE((self.tmp / 'new.txt').stat().st_mode), 0o600)

    def test_the_callers_still_answer_as_before_for_a_link_and_a_missing_record(self):
        os.symlink(self.tmp / 'real.txt', self.tmp / 'link.txt')
        self.assertEqual(precheck.plain_lines(str(self.tmp), 'link.txt'), 'plain')
        self.assertEqual(precheck.plain_lines(str(self.tmp), 'none.txt'), [])
        self.assertEqual(precheck.plain_lines(str(self.tmp), 'real.txt'), ['hello'])
        self.assertEqual(hook.plain_lines(str(self.tmp), 'none.txt'), [])
        self.assertEqual(hook.plain_lines(str(self.tmp), 'link.txt'), [hook.BAD])


class OnWindows(Folder):
    """The Windows branch, run here: a name is a link when the stand-in says so, and the file opened is the name's."""

    def windows(self, links=(), same=True):
        return (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.object(safeopen, '_reparse', lambda path: os.path.basename(str(path)) in links),
            mock.patch.object(safeopen.os.path, 'samestat', lambda a, b: same),
        )

    def test_a_plain_file_opens_and_a_reparse_point_in_its_place_does_not(self):
        a, b, c = self.windows()
        with a, b, c:
            self.assertEqual(self.read(safeopen.open_file(self.tmp / 'real.txt')), 'hello')
            self.assertEqual(self.read(safeopen.open_in(str(self.tmp), 'real.txt')), 'hello')
        a, b, c = self.windows(links=('real.txt',))
        with a, b, c:
            for call in (
                lambda: safeopen.open_file(self.tmp / 'real.txt'),
                lambda: safeopen.open_in(str(self.tmp), 'real.txt'),
            ):
                with self.assertRaises(OSError) as e:
                    call()
                self.assertEqual(e.exception.errno, errno.ELOOP)

    def test_a_name_that_is_a_reparse_point_is_never_opened(self):
        opened = []
        real = os.open
        a, b, c = self.windows(links=('real.txt',))
        with a, b, c, mock.patch.object(safeopen.os, 'open', lambda *x, **k: (opened.append(x), real(*x, **k))[1]):
            with self.assertRaises(OSError):
                safeopen.open_file(self.tmp / 'real.txt')
        self.assertEqual(opened, [])  # looked at first: a hostile link is not even opened

    def test_a_device_where_a_file_was_named_is_refused_and_not_left_open(self):
        a, b, c = self.windows()
        closed, real = [], os.close
        device = os.stat_result((stat.S_IFCHR, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        with a, b, c, mock.patch.object(safeopen.os, 'fstat', lambda fd: device):
            with mock.patch.object(safeopen.os, 'close', lambda fd: (closed.append(fd), real(fd))):
                with self.assertRaises(OSError) as e:
                    safeopen.open_file(self.tmp / 'real.txt')
        self.assertEqual(e.exception.errno, errno.ENXIO)
        self.assertEqual(len(closed), 1)

    def test_a_folder_that_is_a_reparse_point_is_refused(self):
        a, b, c = self.windows(links=(self.tmp.name,))
        with a, b, c, self.assertRaises(OSError):
            safeopen.open_in(str(self.tmp), 'real.txt')

    def test_a_file_swapped_between_the_look_and_the_open_is_refused_and_not_left_open(self):
        a, b, c = self.windows(same=False)
        closed = []
        real = os.close
        with a, b, c, mock.patch.object(safeopen.os, 'close', lambda fd: (closed.append(fd), real(fd))):
            with self.assertRaises(OSError) as e:
                safeopen.open_file(self.tmp / 'real.txt')
        self.assertEqual(e.exception.errno, errno.ELOOP)
        self.assertEqual(len(closed), 1)

    def test_a_link_is_followed_only_when_asked_and_a_missing_name_is_not_found(self):
        a, b, c = self.windows(links=('real.txt',))
        with a, b, c:
            self.assertEqual(self.read(safeopen.open_file(self.tmp / 'real.txt', follow=True)), 'hello')
            with self.assertRaises(FileNotFoundError):
                safeopen.open_file(self.tmp / 'none.txt')
            with self.assertRaises(FileNotFoundError):
                safeopen.open_in(str(self.tmp), 'none.txt')

    def test_the_reparse_flag_is_read_from_the_attributes_windows_gives(self):
        class Attr:
            st_file_attributes = safeopen.REPARSE

        class Plain:
            st_file_attributes = 0x20

        for got, want in ((Attr(), True), (Plain(), False)):
            with mock.patch.object(safeopen.os, 'lstat', lambda path, g=got: g):
                self.assertIs(safeopen._reparse('x'), want)
        self.assertFalse(safeopen._reparse(self.tmp / 'nothing'))


class TheAccount(Folder):
    @posix_only('`os.getuid`')
    def test_on_a_posix_computer_the_numbers_are_the_real_ones(self):
        self.assertEqual((account.uid(), account.gid()), (os.getuid(), os.getgid()))
        self.assertTrue(account.owns(os.stat(self.tmp)))
        import types

        self.assertFalse(account.owns(types.SimpleNamespace(st_uid=account.uid() + 1)))  # another's file is not
        self.assertTrue(account.home())

    def test_where_there_are_no_numbers_they_are_zero_and_every_file_is_the_accounts(self):
        import types

        with mock.patch.object(account, 'os', types.SimpleNamespace()):  # an `os` with no `getuid` (Windows)
            self.assertEqual((account.uid(), account.gid()), (0, 0))
            self.assertTrue(account.owns(types.SimpleNamespace(st_uid=0)))

    def test_a_container_user_is_never_taken_from_an_account_without_numbers(self):
        from sfk import sandbox

        with mock.patch.object(account, 'uid', lambda: 0), mock.patch.object(account, 'gid', lambda: 0):
            self.assertEqual(sandbox.user_spec({'user': 'auto'}), '65534:65534')

    def test_the_kits_leftovers_are_removed_only_when_they_are_the_accounts_own_and_old(self):
        from sfk import approvals

        old = self.tmp / 'kit-old'
        old.write_text('x', encoding='utf-8')
        os.utime(old, (1, 1))
        with mock.patch.object(approvals.account, 'owns', lambda st: False):
            approvals.stale(str(self.tmp), 'kit-')
        self.assertTrue(old.exists())  # not the account's own: kept
        approvals.stale(str(self.tmp), 'kit-')
        self.assertFalse(old.exists())

    def test_the_guards_record_is_read_through_safeopen(self):
        seen = []
        real = safeopen.open_in

        def spy(folder, name, *a, **k):
            seen.append((folder, name))
            return real(folder, name, *a, **k)

        with mock.patch.object(safeopen, 'open_in', spy):
            hook.plain_lines(str(self.tmp), 'real.txt')
            precheck.plain_lines(str(self.tmp), 'real.txt')
        self.assertEqual(seen, [(str(self.tmp), 'real.txt')] * 2)

    def test_a_home_with_no_database_is_empty(self):
        with mock.patch.dict('sys.modules', {'pwd': None}):
            self.assertEqual(account.home(), '')


if __name__ == '__main__':
    unittest.main()
