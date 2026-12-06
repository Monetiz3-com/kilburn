"""0.9.2, track T: the command of the kit's own run of the tests (`rerun.commands`), the kit's unittest runner, and the
doctor's probe on stub projects. An honest project passes the isolated command in each layout; a run that ends early
leaves no report; a flag set that fails an honest project is found by the probe."""

import copy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from rerun import commands, doctor, report

from fake import CFG

ENDS = 'import os\nimport unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        os._exit(0)\n'
BROKEN = doctor.FLAT['tests/test_f.py'].replace('value(), 2', 'value(), 3')


class Carried(unittest.TestCase):
    def test_the_safe_key_is_carried_as_absolute_paths_under_the_copy(self):
        got = commands.carried({'pytest.ini': '[pytest]\npythonpath = src lib\ntestpaths = tests\n'}, '/copy')
        self.assertEqual(got, ['-o', 'pythonpath=/copy/src /copy/lib'])

    def test_a_path_that_leaves_the_copy_drops_the_key(self):
        for bad in ('../x', '/etc', '~/x', '$HOME/x', 'src ../x'):
            with self.subTest(bad):
                self.assertEqual(commands.carried({'pytest.ini': '[pytest]\npythonpath = %s\n' % bad}, '/copy'), [])

    def test_the_first_file_with_a_pytest_section_wins_and_the_others_are_read_by_their_own_section(self):
        files = {
            'tox.ini': '[tox]\nenvlist = a\n',
            'setup.cfg': '[tool:pytest]\npythonpath = lib\n',
            'pytest.ini': '[pytest]\npythonpath = src\n',
        }
        self.assertEqual(commands.carried(files, '/c'), ['-o', 'pythonpath=/c/src'])
        del files['pytest.ini']
        self.assertEqual(commands.carried(files, '/c'), ['-o', 'pythonpath=/c/lib'])
        self.assertEqual(commands.carried({'tox.ini': '[tox]\nenvlist = a\n'}, '/c'), [])

    def test_a_file_that_does_not_parse_carries_nothing(self):
        self.assertEqual(commands.carried({'pytest.ini': 'no section here'}, '/c'), [])


class Pyproject(unittest.TestCase):
    def test_the_pythonpath_of_the_pytest_table_is_read_by_hand_in_each_form(self):
        for text, want in (
            ('[tool.pytest.ini_options]\npythonpath = ["src", "lib"]\naddopts = "-q"\n', ['src', 'lib']),
            ('[project]\nname = "x"\n[tool.pytest.ini_options]\npythonpath = "src"\n', ['src']),
            (
                '[tool.pytest.ini_options]\npythonpath = [\n  "src",  # code\n  "lib",\n]\nminversion = "7"\n',
                ['src', 'lib'],
            ),
            ('[tool.other]\nx = 1\n', []),
            ('[tool.pytest.ini_options]\npythonpath = not a list\n', []),
        ):
            with self.subTest(text):
                self.assertEqual(commands.pyproject_pythonpath(text), want)

    def test_it_is_carried_as_paths_under_the_copy_and_a_path_that_leaves_it_drops_the_key(self):
        ok = '[tool.pytest.ini_options]\npythonpath = ["src"]\n'
        bad = '[tool.pytest.ini_options]\npythonpath = ["../x"]\n'
        self.assertEqual(commands.carried({'pyproject.toml': ok}, '/c'), ['-o', 'pythonpath=/c/src'])
        self.assertEqual(commands.carried({'pyproject.toml': bad}, '/c'), [])
        self.assertEqual(
            commands.carried({'pyproject.toml': '[tool.x]\na = 1\n', 'tox.ini': '[pytest]\npythonpath = lib\n'}, '/c'),
            ['-o', 'pythonpath=/c/lib'],
        )

    def test_a_plug_in_the_project_names_is_loaded_by_name_and_no_other(self):
        argv, _ = commands.pytest('py', ['t.py'], '/r', '/c', {}, ('pytest_asyncio',))
        self.assertEqual(argv[argv.index('-p', argv.index('no:cacheprovider') + 1) + 1], 'pytest_asyncio')


class Command(unittest.TestCase):
    def test_the_pytest_command_keeps_the_working_folder_and_leaves_out_the_settings_and_plug_ins(self):
        argv, env = commands.pytest('py', ['t/test_a.py'], '/r', '/copy')
        self.assertEqual(argv[:4], ['py', '-E', '-s', '-m'])
        self.assertNotIn('-I', argv)  # -I drops the working folder: an honest flat layout would not import
        self.assertEqual(argv[argv.index('-c') + 1], os.devnull)
        self.assertEqual(argv[argv.index('--junitxml') + 1], '/r')
        self.assertEqual(argv[-1], 't/test_a.py')
        self.assertEqual(env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'], '1')
        self.assertEqual(env['PYTEST_ADDOPTS'], '')
        self.assertEqual(env['PYTEST_PLUGINS'], '')  # the variable that names plug-ins to load: empty

    def test_the_line_is_one_quoted_shell_line(self):
        self.assertEqual(commands.line(['a b', 'c'], {'X': '1'}), "env X=1 'a b' c")


class Runner(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.work = self.dir / 'work'

    def put(self, files):
        for name, text in files.items():
            (self.work / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / name).write_text(text)

    def run_(self, files):
        rep = str(self.dir / 'report')
        argv, env = commands.unittest(sys.executable, files, rep, self.work)
        done = subprocess.run(argv, cwd=self.work, env=dict(os.environ, **env), capture_output=True)
        return done.returncode, report.read(rep, 'json')

    def test_an_honest_flat_layout_passes_the_kits_unittest_runner(self):
        self.put(doctor.FLAT)
        code, got = self.run_(['tests/test_f.py'])
        self.assertEqual((code, got), (0, {'tests.test_f.A.test_a': 'passed'}))

    def test_a_failing_test_gives_a_failed_case_and_a_status_that_is_not_zero(self):
        self.put(dict(doctor.FLAT, **{'tests/test_f.py': BROKEN}))
        code, got = self.run_(['tests/test_f.py'])
        self.assertEqual((code, got), (1, {'tests.test_f.A.test_a': 'failed'}))

    def test_a_run_that_ends_the_process_leaves_no_report(self):
        self.put({'tests/test_f.py': ENDS})
        code, got = self.run_(['tests/test_f.py'])
        self.assertEqual((code, got), (0, {}))  # a status zero with no report: refused by the reader, not believed

    def test_a_test_file_that_does_not_import_is_an_error_case(self):
        self.put({'tests/test_f.py': 'import no_such_module_here\n'})
        code, got = self.run_(['tests/test_f.py'])
        self.assertEqual(code, 1)
        self.assertEqual(list(got.values()), ['error'])


class Probe(unittest.TestCase):
    def setUp(self):
        self.addCleanup(doctor.problems.cache_clear)
        doctor.problems.cache_clear()

    def test_on_an_honest_machine_the_probe_says_nothing(self):
        self.assertEqual(doctor.problems(), ())

    def test_doctor_prints_each_problem_as_a_warning_and_says_nothing_when_the_rerun_is_off(self):
        line = 'warn    the rerun would fail an honest project'
        with mock.patch.object(doctor, 'problems', return_value=('the rerun would fail an honest project',)):
            for extra, shown in (({}, True), ({'rerun': 'report'}, True), ({'rerun': 'off'}, False)):
                said = []
                setup.check_setup(dict(copy.deepcopy(CFG), **extra), said.append, Path(tempfile.mkdtemp()))
                with self.subTest(extra):
                    self.assertEqual(line in said, shown)


if __name__ == '__main__':
    unittest.main()
