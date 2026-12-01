"""A step that says every few seconds that it is still working (the uninstall look, the deploy scan) stops saying it
when the step ends: no line of progress is printed after the step's result, even on a busy machine."""

import io
import time
import unittest
from contextlib import redirect_stdout
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import signscan, uninstall


def slow_print(*a, **k):
    """A line that takes a while to come out, as on a busy machine: the stop is asked while it is on its way."""
    time.sleep(0.2)
    print(*a, **k)


class NoLineAfterTheEnd(unittest.TestCase):
    def test_the_uninstall_watch_prints_nothing_once_stopped(self):
        out = io.StringIO()
        with (
            mock.patch.object(uninstall, 'PROGRESS_EVERY', 0),
            mock.patch.object(uninstall, 'print', slow_print, create=True),
            redirect_stdout(out),
        ):
            watch = uninstall.Watch()
            time.sleep(0.05)
            watch.stop()
            said = out.getvalue()
            time.sleep(0.5)
        self.assertIn('Still looking', said)
        self.assertEqual(out.getvalue(), said)  # nothing came after stop() returned
        self.assertFalse(watch.thread.is_alive())

    def test_the_deploy_scans_beat_ends_with_the_scan(self):
        def slow(*a, **k):
            time.sleep(0.3)  # one line has come out, the next is on its way when the scan ends
            return 'scanned'

        patches = [
            mock.patch.object(signscan, 'BEAT', 0.01),
            mock.patch.object(signscan, 'FETCH', [1]),
            mock.patch.object(signscan, '_scan_files', slow),
            mock.patch.object(signscan, 'print', slow_print, create=True),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(signscan._scan('.', {}), 'scanned')
            said = out.getvalue()
            time.sleep(0.5)
        self.assertIn('still reading the files', said)
        self.assertEqual(out.getvalue(), said)  # nothing came after the scan returned


if __name__ == '__main__':
    unittest.main()
