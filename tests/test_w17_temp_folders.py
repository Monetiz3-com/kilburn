"""The temporary folders: the tests and the product leave none behind. A fast run once left about three thousand, a
computer's disk filled, and a product that leaks a folder per run fills an owner's disk the same way."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard

from helpers import no_fetch

TESTS = Path(__file__).resolve().parent


class TheProductLeavesNothing(unittest.TestCase):
    def test_set_up_removes_the_folder_it_makes_to_work_out_its_own_files(self):
        t = test_wizard.NineQuestions('run_')
        t.setUp()
        self.addCleanup(t.doCleanups)
        scratch = tempfile.mkdtemp(prefix='scratch-')
        with mock.patch.object(tempfile, 'tempdir', scratch):
            t.run_(dict(test_wizard.NINE, project='new'))
        self.assertEqual(os.listdir(scratch), [])


class TheTestsLeaveNothing(unittest.TestCase):
    def test_a_test_process_removes_every_folder_it_made(self):
        no_fetch(self)
        scratch = tempfile.mkdtemp(prefix='scratch-')
        run = subprocess.run(
            [sys.executable, '-m', 'unittest', 'test_wizard.Setup'],
            cwd=str(TESTS),
            env=dict(os.environ, TMPDIR=scratch),
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr[-500:])
        self.assertEqual(os.listdir(scratch), [], 'folders left behind (the home, the stand-in gh, fixtures)')


if __name__ == '__main__':
    unittest.main()
