"""What a first hour on an owner's own computer meets that this one does not, shown here with stand-ins that are real
programs on the PATH: an older git, a Mac's `vm_stat` and `sysctl`, and a temporary folder that is a link."""

import copy
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # (puts scripts/ on the import path; `real_memory_mb` is the reading itself)

from onboarding import setup

from fake import CFG
from sfk import budget, leftovers


class StandIns(unittest.TestCase):
    def measured(self):
        """This test is of the reading itself: the real one, not the memory every other test states."""
        p = mock.patch.object(budget, '_memory_mb', _paths.real_memory_mb)
        p.start()
        self.addCleanup(p.stop)

    def setUp(self):
        self.bin = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(self.bin), True))
        mock.patch.dict(os.environ, {'PATH': str(self.bin) + os.pathsep + os.environ['PATH']}).start()
        self.addCleanup(mock.patch.stopall)

    def program(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/sh\n' + body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def git_says(self, version):
        real = shutil.which('git', path=os.environ['PATH'].split(os.pathsep, 1)[1])
        self.program(
            'git', 'if [ "$1" = "--version" ]; then echo "git version %s"; exit 0; fi\nexec %s "$@"\n' % (version, real)
        )

    def test_an_old_git_is_said_in_words_by_doctor_and_a_new_one_is_not(self):
        self.git_says('2.10.1 (Apple Git-78)')
        said = []
        count = setup.check_setup(copy.deepcopy(CFG), said.append, Path(tempfile.mkdtemp()))
        line = next(x for x in said if 'git is too old' in x)
        self.assertTrue(line.startswith('PROBLEM'), line)  # a problem: its worktree commands would fail
        self.assertIn('needs version 2.31 or newer', line)
        self.assertIn('the code map', line)  # and which of the kit's steps need it
        self.assertIn('2.10.1', line)
        self.assertIn('Update git', line)
        self.assertGreaterEqual(count, 1)
        self.git_says('2.30.1 (Apple Git-130)')  # the Command Line Tools of macOS 11: told now, not at the first grade
        self.assertTrue(setup.git_line().startswith('PROBLEM'), setup.git_line())
        self.git_says('2.37.1 (Apple Git-137)')  # works, but cannot carry an approval over a merge
        said = []
        setup.check_setup(copy.deepcopy(CFG), said.append, Path(tempfile.mkdtemp()))
        line = next(x for x in said if 'older than 2.38' in x)
        self.assertTrue(line.startswith('info'), line)
        for fine in ('2.39.5 (Apple Git-154)', '2.38.0'):
            self.git_says(fine)
            self.assertEqual(setup.git_line(), '')
        self.program('git', 'echo "not a git version line"\n')
        self.assertEqual(setup.git_line(), '')  # what cannot be told is not called old

    def no_proc(self):
        """This computer as a Mac sees it: no /proc to read."""
        real_is_dir = Path.is_dir

        def is_dir(path):
            return False if str(path) == '/proc' else real_is_dir(path)

        return (
            mock.patch.object(budget.Path, 'read_text', side_effect=OSError),
            mock.patch.object(Path, 'is_dir', is_dir),
        )

    def test_a_macs_vm_stat_and_ps_are_read_from_the_programs_themselves(self):
        """The free memory comes from `vm_stat` and a process's start from `ps`, run for real here as stand-ins that
        print what a Mac prints (16 KB pages on Apple silicon), with no /proc to read."""
        self.measured()
        self.program(
            'vm_stat',
            "printf 'Mach Virtual Memory Statistics: (page size of 16384 bytes)\\n"
            'Pages free:                               65536.\\nPages active:                            999999.\\n'
            "Pages inactive:                           32768.\\nPages speculative:                        16384.\\n'\n",
        )
        self.program('ps', 'case "$*" in "-o lstart= -p "*) echo "Tue Nov 14 22:13:20 2023" ;; *) exit 1 ;; esac\n')
        a, b = self.no_proc()
        with a, b:
            self.assertEqual(budget._memory_mb(), (65536 + 32768 + 16384) * 16384 // (1024 * 1024))  # 1792 MB
            self.assertEqual(leftovers.start_mark(os.getpid()), 'Tue Nov 14 22:13:20 2023')

    def test_a_mac_whose_tools_say_nothing_reads_as_unknown_and_not_as_a_crash(self):
        self.measured()
        self.program('vm_stat', 'exit 1\n')
        self.program('ps', 'exit 1\n')
        a, b = self.no_proc()
        with a, b:
            self.assertEqual(budget._memory_mb(), 0)
            self.assertEqual(leftovers.start_mark(os.getpid()), '')


class ALinkedTemporaryFolder(unittest.TestCase):
    """/tmp is a link to /private/tmp on a Mac: a path made under the temporary folder and the same path as git or
    the system prints it (resolved) must be judged alike, in the worktree the merge job makes and in the scan of it."""

    def test_the_merge_jobs_worktree_and_the_scan_of_it_work_under_a_linked_temporary_folder(self):
        import tempfile as tf

        from helpers import repo_with_origin, sh
        from sfk import leaks, mergejob

        real = Path(tempfile.mkdtemp())
        link = Path(tempfile.mkdtemp()) / 'tmp'
        os.symlink(str(real), str(link))
        for d in (real, link.parent):
            self.addCleanup(lambda d=d: shutil.rmtree(str(d), True))
        _tmp, root = repo_with_origin()
        self.addCleanup(lambda: shutil.rmtree(str(_tmp), True))
        head = sh('git', '-C', str(root), 'rev-parse', 'HEAD').strip()
        (root / 'k.py').write_text('K = "%s"\n' % ('ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'))
        sh('git', '-C', str(root), 'add', '.')
        sh('git', '-C', str(root), 'commit', '-qm', 'k')
        new = sh('git', '-C', str(root), 'rev-parse', 'HEAD').strip()
        with mock.patch.object(tf, 'tempdir', str(link)), mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            with mergejob.composed(root, head, new) as work:
                self.assertTrue(str(work).startswith(str(link)), work)  # made under the link, not its target
                listed = sh('git', '-C', str(root), 'worktree', 'list', '--porcelain')
                self.assertIn(
                    str(work.resolve()), [x.split(' ', 1)[1] for x in listed.splitlines() if x.startswith('worktree ')]
                )
                found = leaks.scan_paths([work], str(work), [], tree=True)
                self.assertEqual([os.path.relpath(k, str(work)) for k in found], ['k.py'])
        self.assertFalse(
            any('factory-grade-' in x for x in os.listdir(str(real))), 'the worktree folder was left behind'
        )


if __name__ == '__main__':
    unittest.main()
