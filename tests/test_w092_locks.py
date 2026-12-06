"""0.9.2, native Windows (KI-39), piece 3: the one exclusive file lock (`hostos.locks`). The POSIX side is tried for
real; the Windows side is tried through a stand-in for `msvcrt` that records what it is asked, since only a Windows run
can try the real one (the CI job's)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from hostos import locks


class FakeMsvcrt:
    """`msvcrt.locking(fd, mode, nbytes)`: refuses the first `refuse` asks with OSError, as a held lock does."""

    LK_NBLCK = 2

    def __init__(self, refuse=0):
        self.refuse, self.asked = refuse, []

    def locking(self, fd, mode, nbytes):
        self.asked.append((os.lseek(fd, 0, os.SEEK_CUR), mode, nbytes))
        if len(self.asked) <= self.refuse:
            raise OSError(13, 'the file is locked')


class OnThisComputer(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp(), 'a.lock')
        self.addCleanup(shutil.rmtree, self.path.parent, ignore_errors=True)

    def test_the_lock_is_exclusive_between_two_opens_and_a_waiting_one_is_not_asked_for_at_once(self):
        with open(self.path, 'a') as first, open(self.path, 'a') as second:
            locks.lock(first)
            with self.assertRaises(OSError):
                locks.lock(second, wait=False)

    def test_the_lock_is_given_back_when_the_file_is_closed(self):
        with open(self.path, 'a') as first:
            locks.lock(first)
        with open(self.path, 'a') as second:
            locks.lock(second, wait=False)  # held by nobody now

    def test_a_descriptor_is_taken_as_well_as_a_file(self):
        fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR)
        self.addCleanup(os.close, fd)
        locks.lock(fd, wait=False)
        self.assertTrue(locks.AVAILABLE)

    def test_a_process_that_dies_gives_the_lock_back(self):
        scripts = str(Path(_paths.__file__).resolve().parent.parent / 'scripts')
        code = (
            'import os, sys; sys.path.insert(0, %r); from hostos import locks; '
            'f = open(%r, "a"); locks.lock(f); os._exit(0)' % (scripts, str(self.path))
        )
        subprocess.run([sys.executable, '-I', '-c', code], check=True)
        with open(self.path, 'a') as f:
            locks.lock(f, wait=False)


class OnWindowsThroughAStandIn(unittest.TestCase):
    def setUp(self):
        self.path = Path(tempfile.mkdtemp(), 'a.lock')
        self.addCleanup(shutil.rmtree, self.path.parent, ignore_errors=True)

    def fake(self, refuse=0):
        fake = FakeMsvcrt(refuse)
        for name, value in (('fcntl', None), ('msvcrt', fake)):
            patch = mock.patch.object(locks, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        return fake

    def test_the_byte_locked_is_far_from_the_start_so_the_pid_a_lock_file_holds_can_be_read(self):
        fake = self.fake()
        with open(self.path, 'a+') as f:
            locks.lock(f)
            self.assertEqual(f.tell(), 0)  # the position is the start again
        self.assertEqual(fake.asked, [(locks.AT, fake.LK_NBLCK, 1)])
        self.assertGreater(locks.AT, 1 << 20)

    def test_a_lock_held_elsewhere_is_waited_for_and_refused_at_once_when_not_waiting(self):
        fake = self.fake(refuse=2)
        with mock.patch('time.sleep'):
            with open(self.path, 'a+') as f:
                locks.lock(f)
        self.assertEqual(len(fake.asked), 3)
        fake = self.fake(refuse=1)
        with open(self.path, 'a+') as f, self.assertRaises(OSError):
            locks.lock(f, wait=False)
        self.assertEqual(len(fake.asked), 1)


if __name__ == '__main__':
    unittest.main()
