"""`fast.py --python NAME` runs the same fast set under another interpreter, with `python3` and `python` on the
PATH being that interpreter for every child process. Tested with a stand-in interpreter that says what it was given."""

import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import fast

CALL = 'import sys; sys.path.insert(0, %r); import fast; sys.exit(fast.under_python(sys.argv[1:]))'


class UnderAnotherPython(unittest.TestCase):
    def stand_in(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(folder), True))
        exe = folder / 'python3.9'
        exe.write_text(
            '#!/bin/sh\necho "ARGS $*"\n'  # where each name leads: the target of its link (a Mac's readlink has no -f)
            'echo "PYTHON3 $(ls -l "$(command -v python3)" | sed "s/.* -> //")"\n'
            'echo "PYTHON $(ls -l "$(command -v python)" | sed "s/.* -> //")"\necho "PATH1 ${PATH%%:*}"\nexit 7\n'
        )
        exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
        return exe

    def test_the_interpreter_gets_the_run_and_python3_and_python_are_it_for_every_child(self):
        exe = self.stand_in()
        r = subprocess.run(
            [sys.executable, '-c', CALL % str(Path(fast.__file__).parent), '--python', str(exe), '-v'],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 7)  # the stand-in's own exit code is the run's
        lines = dict(x.split(' ', 1) for x in r.stdout.splitlines())
        self.assertTrue(lines['ARGS'].endswith('fast.py -v'), lines)  # `--python NAME` is not passed on
        self.assertEqual(os.path.realpath(lines['PYTHON3']), str(exe.resolve()))
        self.assertEqual(os.path.realpath(lines['PYTHON']), str(exe.resolve()))
        self.assertTrue(os.path.basename(lines['PATH1']).startswith('python-'))  # a folder of its own, first
        self.assertFalse(os.path.exists(lines['PATH1']), 'the folder was left behind')

    def test_a_list_runs_every_interpreter_in_turn_and_answers_with_the_first_that_failed(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(folder), True))
        made = []
        for name, code in (('py-a', 0), ('py-b', 7), ('py-c', 9)):
            exe = folder / name
            exe.write_text('#!/bin/sh\necho "RAN %s"\nexit %d\n' % (name, code))
            exe.chmod(exe.stat().st_mode | stat.S_IXUSR)
            made.append(str(exe))
        out = io.StringIO()
        with redirect_stdout(out):
            code = fast.under_python(['--python', ','.join([made[0], 'python9.99', made[1], made[2]])])
        self.assertEqual(code, 2)  # the missing one is the first failure; none is skipped for it
        r = subprocess.run(
            [sys.executable, '-c', CALL % str(Path(fast.__file__).parent), '--python', ','.join(made)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 7, r.stdout)  # the first that failed, and the one after it still ran
        self.assertEqual(
            [x for x in r.stdout.splitlines() if x.startswith('RAN')], ['RAN py-a', 'RAN py-b', 'RAN py-c']
        )

    def test_a_name_that_is_no_interpreter_is_refused_in_words(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = fast.under_python(['--python', 'python9.99'])
        self.assertEqual(code, 2)
        self.assertIn('no such Python', out.getvalue())
        self.assertIn('uv python install 3.9', out.getvalue())


if __name__ == '__main__':
    unittest.main()
