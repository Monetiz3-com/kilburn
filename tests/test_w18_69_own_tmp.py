"""Every fast-set test process has a temporary folder of its own (under the shared scratch folder), so a
test that counts the files in its temporary folder cannot see another process's live files (the old flake)."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fast

TESTS = Path(__file__).resolve().parent
LOOK = (
    "import os, tempfile, time; d = tempfile.gettempdir(); open(os.path.join(d, 'sfk-agent-live'), 'w').close(); "
    'time.sleep(1.5); print(sorted(os.listdir(d)))'
)


class EveryProcessHasItsOwnTemporaryFolder(unittest.TestCase):
    def test_the_processes_of_one_run_get_different_folders_under_the_scratch_folder(self):
        scratch = tempfile.mkdtemp(prefix='scratch-')
        seen = {}

        def run(cmd, **kw):
            seen[cmd[-1] if cmd[-1] != '--serial' else cmd[-2]] = kw['env']['TMPDIR']
            return subprocess.CompletedProcess(cmd, 0, '{"ran": 0, "failed": []}\n', '')

        with mock.patch.object(fast.subprocess, 'run', run):
            fast.in_a_process('test_a', [], scratch)
            fast.in_a_process('test_b', [], scratch)
        self.assertEqual(len(set(seen.values())), 2, seen)
        for folder in seen.values():
            self.assertEqual(os.path.dirname(folder), scratch)
            self.assertTrue(os.path.isdir(folder))

    def test_two_concurrent_processes_do_not_see_each_others_files(self):
        """The old flake's shape: both create a file in their temporary folder and list it at the same moment."""
        scratch = tempfile.mkdtemp(prefix='scratch-')
        procs = [
            subprocess.Popen(
                [sys.executable, '-c', LOOK],
                env=dict(os.environ, TMPDIR=fast.own_tmp(scratch, name)),
                stdout=subprocess.PIPE,
                text=True,
            )
            for name in ('a', 'b')
        ]
        for p in procs:
            out, _ = p.communicate(timeout=30)
            self.assertEqual(out.strip(), "['sfk-agent-live']")


if __name__ == '__main__':
    unittest.main()
