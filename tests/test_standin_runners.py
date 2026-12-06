"""A verdict never depends on whether pytest happens to be installed for the machine's python3. Every test
process has `pytest` and `python3 -m pytest` as the stand-in of tests/standin_pytest.py, found before any installed
copy, and it prints the lines the real tool prints (recorded in runner_outputs.py). A fixture that calls the installed
pytest by another road fails the guard here. The stand-in collects unittest-style classes only (what the fixtures
write); a plain `def test_x(): assert False` file would read "no tests ran" where pytest says "1 failed"."""

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from runner_outputs import PYTEST

from sfk import mergejob
from sfk.common import DEFAULTS

HERE = Path(__file__).resolve().parent
FAILING = 'import unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n'

# the roads to a real, installed pytest that bypass the path: the python running the tests, an absolute path, a plugin
OPTIONS = r"(?:['\",\s]+-[A-Za-z]+(?:['\",\s]+\w+)?)*?"  # `-B`, `-I`, `-X dev`: what may stand before -m
MODULE_M = r"['\",\s]*-m['\",\s]*pytest"  # `-m pytest` and `-mpytest`
ROAD_TO_THE_REAL_ONE = re.compile(
    r'sys\.executable[^\n]*pytest'  # the python running the tests
    r'|(?:/[\w./-]*python[\d.]*|\bpython3\.\d+)'
    + OPTIONS
    + MODULE_M  # an interpreter the path wrapper does not stand for
    + r"|['\"]/(?:usr|opt|home|root)[^'\"\n]*pytest"  # an installed pytest by its absolute path
    r'|import pytest|pytest\.main'
)


def real_pytest_calls(text):
    return ROAD_TO_THE_REAL_ONE.findall(text)


def run(*argv, cwd):
    r = subprocess.run(list(argv), cwd=str(cwd), capture_output=True, text=True)
    return r.returncode, [x for x in (r.stdout + r.stderr).splitlines() if x.strip()]


class ThePytestOfAnyTestProcess(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(__import__('tempfile').mkdtemp())
        folder = self.tmp / 'tests' / 'acceptance' / 'T5'
        folder.mkdir(parents=True)
        (folder / 'test_a.py').write_text(FAILING)
        (folder / 'test_ok.py').write_text(
            FAILING.replace('assertTrue(False)', 'assertTrue(True)').replace('test_a', 'test_ok')
        )
        (self.tmp / 'empty').mkdir()
        (self.tmp / 'bad_test.py').write_text('x = 1\n')

    def test_both_roads_are_the_stand_in_and_the_installed_one_is_never_reached(self):
        self.assertEqual(Path(shutil.which('pytest')).name, 'pytest')
        self.assertIn('stand-in', ' '.join(run('pytest', '--version', cwd=self.tmp)[1]))
        self.assertIn('stand-in', ' '.join(run('python3', '-m', 'pytest', '--version', cwd=self.tmp)[1]))
        for form in (['-B', '-m', 'pytest'], ['-I', '-m', 'pytest'], ['-X', 'dev', '-m', 'pytest'], ['-mpytest']):
            for name in ('python3', 'python3.%d' % sys.version_info[1]):  # an option before -m, or -m glued to pytest
                self.assertIn('stand-in', ' '.join(run(name, *form, '--version', cwd=self.tmp)[1]), (name, form))
        running = 'python3.%d' % sys.version_info[1]  # the running version by its versioned name is the stand-in too
        self.assertIn('stand-in', ' '.join(run(running, '-m', 'pytest', '--version', cwd=self.tmp)[1]))
        code, lines = run('python3', '-c', 'import sys; print(sys.version_info[:2])', cwd=self.tmp)
        self.assertEqual(lines, [str(sys.version_info[:2])])  # any other python3 is the one running the tests

    def test_it_prints_the_lines_the_real_tool_prints_for_a_failing_run(self):
        code, lines = run('python3', '-m', 'pytest', 'tests/acceptance/T5/test_a.py', '-q', cwd=self.tmp)
        want = PYTEST['pytest 8.4 on Python 3.9']['failing']
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith('FAILED tests/acceptance/T5/test_a.py::A::test_a - '), lines)
        self.assertEqual(lines[-1], want[-1].replace('0.01s', '0.01s'))

    def test_the_kit_reads_its_runs_as_the_real_tools_would_be_read(self):
        ran = lambda ls: any(re.search(p, x) for p in DEFAULTS['acceptance_ran_patterns'] for x in ls)  # noqa: E731
        norun = lambda ls: mergejob.norun_line(ls, DEFAULTS['acceptance_norun_patterns'])  # noqa: E731
        _, failing = run('pytest', 'tests/acceptance/T5/test_a.py', cwd=self.tmp)
        self.assertTrue(ran(failing) and not norun(failing), failing)
        code, passing = run('pytest', 'tests/acceptance/T5/test_ok.py', cwd=self.tmp)
        self.assertEqual((code, passing[-1][:8]), (0, '1 passed'))
        for argv in (('empty',), ('nothing_here', '-q'), ('bad_test.py',)):
            code, lines = run('pytest', *argv, cwd=self.tmp)
            self.assertTrue(norun(lines), (argv, lines))

    def test_a_folder_collects_its_tests_and_an_option_it_does_not_know_is_a_usage_error(self):
        code, lines = run('pytest', 'tests/acceptance/T5', '-q', cwd=self.tmp)
        self.assertEqual((code, lines[-1]), (1, '1 failed, 1 passed in 0.01s'))
        self.assertEqual(run('pytest', '--rootdir=.', 'tests', cwd=self.tmp)[0], 4)


class NoFixtureCallsTheInstalledPytest(unittest.TestCase):
    def test_a_plant_that_reaches_the_installed_one_is_found_and_no_test_of_ours_does(self):
        for plant in (
            "subprocess.run([sys.executable, '-m', 'pytest', 'x'])",
            "subprocess.run(['/usr/bin/pytest', 'x'])",
            'subprocess.run(["/usr/local/bin/python3", "-m", "pytest", "x"])',  # an absolute interpreter in a list
            'CMD = "/usr/bin/python3.13 -m pytest tests/acceptance -q"',
            'subprocess.run("python3.8 -m pytest x", shell=True)',  # a version that is not the one running
            'CMD = "/usr/bin/python3 -B -m pytest tests/acceptance -q"',  # an option before -m
            'subprocess.run(["/usr/local/bin/python3", "-I", "-m", "pytest", "x"])',
            'CMD = "/usr/bin/python3.13 -X dev -m pytest x"',
            'CMD = "/usr/bin/python3 -mpytest x"',  # -m glued to its module
            'import pytest',
            'pytest.main(["x"])',
        ):
            self.assertTrue(real_pytest_calls(plant), plant)
        mine = {p.name: real_pytest_calls(p.read_text()) for p in HERE.glob('*.py') if p.name != Path(__file__).name}
        # recorded output, a source text a test only reads, and the runner's own check that a given python has no pytest
        text_only = (
            'runner_outputs.py',
            'test_codemap.py',
            'fast.py',
            'test_w21_real_runners.py',
            'test_w21_other_pytests.py',
            'test_w21_judge_doctor.py',
            'test_t092_real_runners.py',
        )  # the last four: three run the real ones, the doctor's holds the words it says and a stand-in python3
        self.assertEqual({k: v for k, v in mine.items() if v and k not in text_only}, {})


if __name__ == '__main__':
    unittest.main()
