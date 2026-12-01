"""The recorder of the profile fixtures never writes a run that could not fetch what it needs: the file stays as it
was, the case is tried once more after a pause, and the recorder says which case it could not record."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import record_profile_outputs as rec

PASSED = ['[info] GreetSpec:', '[info] - says hi', '[info] All tests passed.']
NOT_FETCHED = ['[error] sbt.librarymanagement.ResolveException: download error: response code: 429']


class Recorder(unittest.TestCase):
    def record(self, outputs):
        """Records the sbt case `passed` only, with `outputs` as what its tries print one after the other."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        out = Path(folder.name)
        (out / 'sbt').mkdir()
        (out / 'sbt' / 'passed.txt').write_text('the file as it was\n')
        tries = iter(outputs)
        patches = [
            mock.patch.object(rec, 'OUT', out),
            mock.patch.object(rec, 'CASES', ('passed',)),
            mock.patch.dict(rec.EXTRA, {'sbt': ()}),
            mock.patch.object(rec, 'CANARY_KINDS', ()),
            mock.patch.object(rec.shutil, 'which', lambda name: '/usr/bin/' + name),
            mock.patch.object(rec.time, 'sleep'),
            mock.patch.object(rec, 'attempt', lambda *a: (next(tries), '1.10.7')),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        failed = rec.record('sbt')
        return failed, (out / 'sbt' / 'passed.txt').read_text(), rec.time.sleep

    def test_a_run_that_could_not_fetch_is_not_written_and_is_said(self):
        failed, text, sleep = self.record([NOT_FETCHED, NOT_FETCHED])
        self.assertEqual(failed, ['sbt/passed'])
        self.assertEqual(text, 'the file as it was\n')
        sleep.assert_called_once()  # one pause, then the one more try

    def test_a_second_try_that_fetches_is_written(self):
        failed, text, _ = self.record([NOT_FETCHED, PASSED])
        self.assertEqual(failed, [])
        self.assertTrue(text.startswith('recorded from sbt (1.10.7) on '))
        self.assertIn('All tests passed.', text)

    def test_a_clean_run_is_written_at_once(self):
        failed, text, sleep = self.record([PASSED])
        self.assertEqual(failed, [])
        self.assertIn('All tests passed.', text)
        sleep.assert_not_called()


if __name__ == '__main__':
    unittest.main()
