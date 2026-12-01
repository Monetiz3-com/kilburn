"""An owner's project folder, and a Mac's temporary folder, can be very long (a Mac's is already about fifty bytes
before the kit adds a name; a clone in a deep folder adds a hundred more). A Unix socket path holds 103 bytes on a Mac
and 107 on Linux, so nothing the kit binds may depend on the length of either. Here the landing and the approval
press run with every temporary folder, the project included, about 130 bytes long; the relay's socket folder is made."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w14_records_reach_machine as press

import helpers
from sfk import relay
from sfk.common import FactoryError

LONG = os.path.join(*['long-folder-name-%02d' % n for n in range(6)])  # 120 bytes of names


def long_temp(case):
    """Make every `tempfile` folder of this test live under a folder of about 130 bytes; undone after."""
    helpers._template()  # the project every test copies is made once, on the normal temp folder, and outlives this one
    top = tempfile.mkdtemp()
    case.addCleanup(shutil.rmtree, top, ignore_errors=True)
    where = Path(top) / LONG
    where.mkdir(parents=True)
    case.assertGreater(len(str(where)), 120)
    saved = tempfile.tempdir
    tempfile.tempdir = str(where)
    case.addCleanup(setattr, tempfile, 'tempdir', saved)
    return where


class OnALongPath(press.RecordsReachTheMachine):
    """The same four tests as the press from the cloud store lands, with a long project and a long temp folder."""

    def setUp(self):
        self.where = long_temp(self)
        super().setUp()
        self.assertGreater(len(str(self.tmp)), 120)

    def project(self, sync):
        p = super().project(sync)
        self.assertGreater(len(str(p.root)), 120)  # the project itself is on the long path
        return p


class TheRelaySocket(unittest.TestCase):
    def test_a_long_temp_folder_does_not_stop_the_relay_socket_and_the_socket_is_private(self):
        long_temp(self)
        folder = relay.short_folder('sfkr-')
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        self.assertLessEqual(len(os.path.join(folder, 'relay.sock').encode()), relay.SOCKET_LIMIT)
        self.assertEqual(os.stat(folder).st_mode & 0o777, 0o700)  # mkdtemp's own rights: only the runner's account

    def test_where_nothing_fits_it_says_so_in_one_sentence_before_it_tries(self):
        long_temp(self)
        from unittest import mock

        real = tempfile.mkdtemp
        with mock.patch.object(
            relay.tempfile, 'mkdtemp', lambda prefix=None, dir=None: real(prefix=prefix + 'x' * 120)
        ):
            with self.assertRaises(FactoryError) as caught:
                relay.short_folder('sfkr-')
        self.assertIn('too long for a socket: set TMPDIR to a short folder', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
