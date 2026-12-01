"""What `factory demo` prints and how: each step line is out at once whatever the output is (a pipe, a file), the first
line promises no number of minutes, and the project's stand-in formatter works with a `sed` that has no `-i`."""

import os
import select
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

ROOT = Path(__file__).resolve().parents[1]
CHILD = r"""
import os, sys, time
sys.path.insert(0, %r)
sys.path.insert(0, %r)
import _paths
from maintainers import demo

flag = sys.argv[1]


class Walk:
    STEPS = [(None, None), (None, None)]

    def run(self, say):
        say('the first step', 'done')
        for _ in range(150):  # the parent lets this go on once it has seen the first line
            if os.path.exists(flag):
                break
            time.sleep(0.1)
        say('the second step', 'done')
        return [('the first step', 'done'), ('the second step', 'done')]


demo.walks = lambda: [('A walk', Walk)]
demo.shutil.which = lambda name: '/usr/bin/' + name
sys.exit(demo.run())
"""


class TheDemoPrintsEachStepAsItEnds(unittest.TestCase):
    def test_the_first_step_line_is_out_while_the_run_goes_on_with_the_output_on_a_pipe(self):
        flag = Path(tempfile.mkdtemp()) / 'go'
        child = subprocess.Popen(
            [sys.executable, '-c', CHILD % (str(ROOT / 'scripts'), str(ROOT / 'tests')), str(flag)],
            stdout=subprocess.PIPE,
            text=True,
            env={
                k: v for k, v in os.environ.items() if k != 'PYTHONUNBUFFERED'
            },  # the pipe's own buffering is the point
        )
        self.addCleanup(child.kill)
        got, end = b'', time.time() + 8
        while time.time() < end and b'step 1 of 2' not in got:
            if select.select([child.stdout], [], [], 0.2)[0]:
                more = os.read(child.stdout.fileno(), 4096)  # what is there now, not what a buffered reader holds
                if not more:
                    break
                got += more
        seen = got.decode().splitlines()
        flag.write_text('go')  # let the run end whatever was seen
        rest = child.communicate(timeout=30)[0]
        self.assertTrue(
            any(x.startswith('step 1 of 2: the first step ... done') for x in seen),
            'the first step line was not out before the run ended (a pipe holds back what is not flushed): %s'
            % (seen,),
        )
        self.assertIn('every step is done', rest)

    def test_the_first_line_promises_no_number_of_minutes(self):
        import io
        from contextlib import redirect_stdout

        from maintainers import demo

        class Walk:
            STEPS = [(None, None)]

            def run(self, say):
                return [('a step', 'done')]

        said = io.StringIO()
        with (
            redirect_stdout(said),
            unittest.mock.patch.object(demo, 'walks', lambda: [('A walk', Walk)]),
            unittest.mock.patch.object(demo.shutil, 'which', lambda name: '/usr/bin/' + name),
        ):
            demo.run()
        first = said.getvalue().splitlines()[0]
        self.assertIn('It takes a few minutes', first)
        self.assertNotRegex(first, r'\d+ (?:minutes|min)|about \d|laptop')


class AFileTheFormatterCannotHandleIsSaidOnceInARun(unittest.TestCase):
    def test_the_same_file_written_again_is_not_said_again_and_another_file_is(self):
        from planning import formatting

        root = Path(tempfile.mkdtemp())
        said = []
        for text in ('{"a": 1}', '{"a": 2}', '{"a": 3}'):  # three writes of one file
            formatting.format_file(root, 'false', root / 'config.json', text, out=said.append)
        formatting.format_file(root, 'false', root / 'as-is.json', '{}', out=said.append)
        self.assertEqual(
            said,
            [
                'the formatter did not handle config.json; it was written as it is',
                'the formatter did not handle as-is.json; it was written as it is',
            ],
        )


class AFileTheFormatterCannotHandleIsSaidAgainAfterAnHour(unittest.TestCase):
    def test_two_writes_inside_the_hour_say_one_line_and_a_write_after_it_says_a_second(self):
        from planning import formatting

        root = Path(tempfile.mkdtemp())
        said, now = [], [1000.0]
        with unittest.mock.patch.object(formatting, 'clock', lambda: now[0]):
            for at in (0, 60, formatting.HOUR - 1, formatting.HOUR):
                now[0] = 1000.0 + at
                formatting.format_file(root, 'false', root / 'lessons.md', '{"a": 1}', out=said.append)
        self.assertEqual(said, ['the formatter did not handle lessons.md; it was written as it is'] * 2)


class TheProjectsStandInFormatterNeedsNoGnuSed(unittest.TestCase):
    def test_a_sed_without_dash_i_formats_the_file_and_the_formatter_says_it_ran_clean(self):
        import walk_old

        tmp = Path(tempfile.mkdtemp())
        (tmp / 'bin').mkdir()
        real = subprocess.run(['which', 'sed'], capture_output=True, text=True).stdout.strip()
        # what the sed of macOS does with the form GNU sed takes: it reads "-i" as a suffix and the script as a file
        (tmp / 'bin' / 'sed').write_text(
            '#!/bin/sh\ncase "$1" in -i*) echo "sed: no such file: $2" >&2; exit 1;; esac\nexec %s "$@"\n' % real
        )
        (tmp / 'bin' / 'sed').chmod(0o755)
        script = tmp / 'format.sh'
        script.write_text(walk_old.FORMAT)
        target = tmp / 'config.json'
        target.write_text('{\n\t"a": 1\n}')
        done = subprocess.run(
            ['sh', str(script), str(target)],
            capture_output=True,
            text=True,
            env=dict(os.environ, PATH='%s:%s' % (tmp / 'bin', os.environ['PATH'])),
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(target.read_text(), '{\n  "a": 1\n}\n')


if __name__ == '__main__':
    import unittest.mock  # noqa: F401

    unittest.main()
