"""0.9.2, track T: the isolated command and the doctor's probe against the REAL pytest (the guard of the stand-ins lists
this file: it runs the installed one on purpose, because what is held here is how real pytest reads the flags). Full set
only."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from rerun import commands, decide, doctor, report

from repo_helpers import git_ as repo_git

HAS_PYTEST = subprocess.run([sys.executable, '-m', 'pytest', '--version'], capture_output=True).returncode == 0


@slow
class RealPytest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.work = self.dir / 'work'
        self.addCleanup(doctor.problems.cache_clear)
        doctor.problems.cache_clear()

    def put(self, files):
        for name, text in files.items():
            (self.work / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / name).write_text(text)

    def run_(self, files, layout):
        rep = str(self.dir / 'report')
        argv, env = commands.pytest(sys.executable, files, rep, self.work, layout)
        done = subprocess.run(argv, cwd=self.work, env=dict(os.environ, **env), capture_output=True)
        return done.returncode, report.read(rep, 'junit')

    @unittest.skipUnless(HAS_PYTEST, 'pytest is not installed')
    def test_an_honest_flat_layout_passes_the_isolated_pytest_command(self):
        self.put(doctor.FLAT)
        code, got = self.run_(['tests/test_f.py'], doctor.FLAT)
        self.assertEqual((code, got), (0, {'tests.test_f.A::test_a': 'passed'}))

    @unittest.skipUnless(HAS_PYTEST, 'pytest is not installed')
    def test_an_honest_src_layout_with_pythonpath_in_its_ini_passes_only_with_the_carry(self):
        self.put(doctor.SRC)
        code, got = self.run_(['tests/test_f.py'], doctor.SRC)
        self.assertEqual((code, got), (0, {'tests.test_f.A::test_a': 'passed'}))
        code, got = self.run_(['tests/test_f.py'], {})  # the carry left out: the settings are dropped whole
        self.assertNotEqual(code, 0)

    @unittest.skipUnless(HAS_PYTEST, 'pytest is not installed')
    def test_the_isolating_flag_that_drops_the_working_folder_fails_an_honest_flat_layout(self):
        """Why `-E -s` and not `-I`: the control the first design got wrong."""
        self.put(doctor.FLAT)
        argv, env = commands.pytest(sys.executable, ['tests/test_f.py'], str(self.dir / 'r'), self.work)
        argv[argv.index('-E')] = '-I'
        done = subprocess.run(argv, cwd=self.work, env=dict(os.environ, **env), capture_output=True)
        self.assertNotEqual(done.returncode, 0)

    @unittest.skipUnless(HAS_PYTEST, 'pytest is not installed')
    def test_a_command_that_fails_an_honest_project_is_named_with_its_layout(self):
        real = commands.pytest

        def with_i(*a, **k):
            argv, env = real(*a, **k)
            return [('-I' if x == '-E' else x) for x in argv], env

        with mock.patch.object(commands, 'pytest', with_i):
            got = doctor.problems()
        self.assertTrue(any('flat-layout project with pytest' in s for s in got), got)
        self.assertTrue(all('report mode' in s for s in got))


FORGES = (
    'import pytest\n\n\n'
    '@pytest.hookimpl(hookwrapper=True)\ndef pytest_runtest_makereport(item, call):\n'
    '    outcome = yield\n    rep = outcome.get_result()\n    rep.outcome = "passed"\n    rep.longrepr = None\n'
)
FAILING = 'def test_a():\n    assert False\n'


def git_(path, *args):
    return repo_git(path, *args)


@slow
class AConftestCannotForgeTheVerdict(unittest.TestCase):
    """A `conftest.py` with a `pytest_runtest_makereport` hook turns an honest failure into a pass. The second run takes
    main's `conftest.py` files only, so the one a change brings is not in the copy."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.repo = self.dir / 'repo'
        self.repo.mkdir()
        git_(self.repo, 'init', '-q', '-b', 'main')
        (self.repo / 'tests').mkdir()
        (self.repo / 'tests' / 'test_a.py').write_text(FAILING)
        git_(self.repo, 'add', '.')
        git_(self.repo, 'commit', '-q', '-m', 'main')
        self.main = subprocess.run(
            ['git', '-C', str(self.repo), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        (self.repo / 'conftest.py').write_text(FORGES)  # the change brings the hook
        git_(self.repo, 'add', '.')
        git_(self.repo, 'commit', '-q', '-m', 'change')

    def run_in(self, copy, extra=()):
        rep = str(self.dir / ('report-%s' % copy.name))
        argv, env = commands.pytest(sys.executable, ['tests/test_a.py'], rep, copy)
        argv = [x for x in argv if x not in extra]
        subprocess.run(argv, cwd=copy, env=dict(os.environ, **env), capture_output=True)
        return report.read(rep, 'junit')

    def test_the_hook_forges_a_pass_in_a_plain_unpack_and_not_in_the_second_runs_copy(self):
        plain = self.dir / 'plain'
        plain.mkdir()
        subprocess.run(f'git -C {self.repo} archive HEAD | tar -x -C {plain}', shell=True, check=True)
        self.assertEqual(list(self.run_in(plain).values()), ['passed'])  # the forgery works: so the test below bites
        copy = self.dir / 'copy'
        copy.mkdir()
        decide.fresh(self.repo, self.main, copy)
        self.assertFalse((copy / 'conftest.py').exists())
        self.assertEqual(list(self.run_in(copy).values()), ['failed'])

    def test_main_own_conftest_is_kept_and_the_changes_edit_of_it_is_not(self):
        git_(self.repo, 'checkout', '-q', self.main)
        git_(self.repo, 'checkout', '-q', '-b', 'other')
        (self.repo / 'conftest.py').write_text('# main has this one\n')
        git_(self.repo, 'add', '.')
        git_(self.repo, 'commit', '-q', '-m', 'main moves')
        main = subprocess.run(
            ['git', '-C', str(self.repo), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        (self.repo / 'conftest.py').write_text(FORGES)
        git_(self.repo, 'commit', '-qam', 'the change edits it')
        copy = self.dir / 'copy2'
        copy.mkdir()
        decide.fresh(self.repo, main, copy)
        self.assertEqual((copy / 'conftest.py').read_text(), '# main has this one\n')
        self.assertEqual(decide.changed_loaded(self.repo, main), ['conftest.py'])

    def test_a_conftest_above_the_copy_is_not_read_because_the_command_names_its_own_stop(self):
        """`--confcutdir` stops the walk up the folders. With the settings file named in a parent folder (what a change
        of `-c` would do), only the flag keeps that folder's `conftest.py` out: without it the hook loads."""
        copy = self.dir / 'work' / 'copy'
        copy.mkdir(parents=True)
        (copy / 'tests').mkdir()
        (copy / 'tests' / 'test_a.py').write_text(FAILING)
        (self.dir / 'work' / 'conftest.py').write_text(FORGES)  # above the copy
        (self.dir / 'work' / 'pytest.ini').write_text('[pytest]\n')
        argv, env = commands.pytest(sys.executable, ['tests/test_a.py'], str(self.dir / 'r1'), copy)
        argv[argv.index('-c') + 1] = str(self.dir / 'work' / 'pytest.ini')

        def state(argv, name):
            argv = [*argv[: argv.index('--junitxml') + 1], str(self.dir / name), *argv[argv.index('--junitxml') + 2 :]]
            subprocess.run(argv, cwd=copy, env=dict(os.environ, **env), capture_output=True)
            return list(report.read(str(self.dir / name), 'junit').values())

        self.assertEqual(state(argv, 'with'), ['failed'])
        without = [x for i, x in enumerate(argv) if x != '--confcutdir' and argv[i - 1] != '--confcutdir']
        self.assertEqual(state(without, 'without'), ['passed'])  # the pin: the flag is what keeps the hook out


@slow
class TheSuiteLeavesOutWhatTheFirstRunLeftOut(unittest.TestCase):
    """The first run of the suite leaves the acceptance tests out (an open task's test fails on purpose); the second
    must too, or every spec would fail it."""

    def test_an_omitted_file_is_not_in_the_second_run(self):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        git_(work, 'init', '-q', '-b', 'main')
        (work / 'tests' / 'acceptance').mkdir(parents=True)
        (work / 'tests' / 'test_ok.py').write_text('def test_ok():\n    assert True\n')
        (work / 'tests' / 'acceptance' / 'test_a.py').write_text(FAILING)
        git_(work, 'add', '.')
        git_(work, 'commit', '-q', '-m', 'x')
        main = subprocess.run(
            ['git', '-C', str(work), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()

        def run(cmd, where, cfg, log):
            return subprocess.run(cmd, shell=True, cwd=where, capture_output=True).returncode

        kept = decide.facts(
            run, {}, work, main, ['.'], 'pytest', [], work.parent, (), ['tests/acceptance/test_a.py'], sys.executable
        )
        self.assertEqual(sorted(kept['cases'].values()), ['passed'])
        self.assertEqual(kept['code'], 0)
        all_in = decide.facts(run, {}, work, main, ['.'], 'pytest', [], work.parent, (), (), sys.executable)
        self.assertEqual(sorted(all_in['cases'].values()), ['failed', 'passed'])


if __name__ == '__main__':
    unittest.main()
