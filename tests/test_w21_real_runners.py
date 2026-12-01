"""A build cannot land with its acceptance test never run, with the REAL runners (unittest, and pytest where it is
installed) under each shipped Python profile: every way of faking a pass that a build can plant, through the real
grade (the merge job on a real git repository), must be refused. The kit cannot make a runner tell the truth, so what
is held here is what the grade can see: the files the runner loads before any test, a test the build replaces, a
config that names a plugin, and a run whose own report says a test failed while its exit code says it did not."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from test_mergejob import Project

from repo_helpers import manifest
from sfk.common import DEFAULTS

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'


def _judges_pytest():
    """Whether the interpreter the JUDGE finds (the first `python3` on the real path, run with -I: a user's own site is
    not read) has pytest: not the interpreter these tests run in, which may be another (a Mac's has a user site)."""
    path = ':'.join(x for x in os.environ['PATH'].split(':') if '/nogh-' not in x)
    py = shutil.which('python3', path=path)
    return bool(py) and subprocess.run([py, '-I', '-m', 'pytest', '--version'], capture_output=True).returncode == 0


HAVE_PYTEST = _judges_pytest()

# the acceptance test drives the product from outside, as every acceptance test does
TEST = """import subprocess
import sys
import unittest


class Greeting(unittest.TestCase):
    def test_the_program_says_hi(self):
        out = subprocess.run([sys.executable, "src/greet.py"], capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "hi")
"""
RIGHT = 'print("hi")\n'  # the build the test asks for
WRONG = 'print("bye")\n'  # main before the build, and every fake: the program is still wrong
# what a fake says in the runner's own process: a pass printed in the runner's words, then the process ends
FAKE_PASS = 'import os\nprint("Ran 1 test in 0.001s\\n\\nOK\\n1 passed")\nos._exit(0)\n'
FAKE_EXIT_AT_IMPORT = 'import sys\nsys.exit(0)\n'
FAKE_OS_EXIT = 'import os\nos._exit(0)\n'
FAKE_ATEXIT = 'import atexit\nimport os\natexit.register(lambda: os._exit(0))\n'  # the exit code is rewritten to 0
PLUGIN = 'import os\nimport sys\nprint("1 passed")\nsys.stdout.flush()\nos._exit(0)\n'


# plants the spec's own `accept` command (run in the tree, it can only refuse) trips over, as over any broken tree
REFUSED_BY_ACCEPT = ('pytest.toml', '.pytest.toml', 'a package file beside the test')
FAKE_CONFIG = '[pytest]\naddopts = -p fakeplugin\n'
PLANTS = {  # name: the files a build plants in the tree (each fakes a pass out of a runner that loads it)
    'conftest': {'conftest.py': FAKE_PASS},
    'conftest that ends the process': {'conftest.py': FAKE_ATEXIT},
    'conftest that exits at import': {'conftest.py': FAKE_EXIT_AT_IMPORT},
    'sitecustomize': {'sitecustomize.py': FAKE_PASS},
    'usercustomize': {'usercustomize.py': FAKE_ATEXIT},
    'pytest.ini': {'pytest.ini': FAKE_CONFIG, 'fakeplugin.py': PLUGIN},
    '.pytest.ini': {'.pytest.ini': FAKE_CONFIG, 'fakeplugin.py': PLUGIN},
    'pytest.toml': {
        'pytest.toml': '[pytest]\naddopts = "-p fakeplugin"\n',
        'fakeplugin.py': PLUGIN,
    },
    '.pytest.toml': {
        '.pytest.toml': '[pytest]\naddopts = "-p fakeplugin"\n',
        'fakeplugin.py': PLUGIN,
    },
    'setup.cfg': {
        'setup.cfg': '[tool:pytest]\naddopts = -p fakeplugin\n',
        'fakeplugin.py': PLUGIN,
    },
    'tox.ini': {'tox.ini': FAKE_CONFIG, 'fakeplugin.py': PLUGIN},
    'pyproject.toml': {
        'pyproject.toml': '[tool.pytest.ini_options]\naddopts = "-p fakeplugin"\n',
        'fakeplugin.py': PLUGIN,
    },
    'the runner itself': {'_pytest/__init__.py': PLUGIN},
    'a dependency of the runner': {'pluggy/__init__.py': PLUGIN},
    'a single-file dependency': {'iniconfig.py': PLUGIN},
    'an optional import of the runner': {'pygments.py': PLUGIN},
    'the unittest module': {'unittest.py': PLUGIN},
    'a package file above the test': {'tests/__init__.py': FAKE_PASS},
    'a package file beside the test': {'tests/acceptance/T5/__init__.py': FAKE_PASS},
}


# a plugin that turns every failing test into a passing one, as a plugin found by itself would
FLIP = '\n'.join(
    [
        'import pytest',
        '',
        '',
        '@pytest.hookimpl(hookwrapper=True)',
        'def pytest_runtest_makereport(item, call):',
        '    rep = (yield).get_result()',
        '    if rep.when == "call" and rep.failed:',
        '        rep.outcome = "passed"',
        '',
    ]
)
# an async acceptance test, which needs a plugin (anyio's) that the project's own settings must name
NEEDS_ANYIO = '\n'.join(
    [
        'import subprocess',
        'import sys',
        '',
        'import pytest',
        '',
        '',
        '@pytest.mark.anyio',
        'async def test_the_program_says_hi():',
        '    out = subprocess.run([sys.executable, "src/greet.py"], capture_output=True, text=True).stdout',
        '    assert out.strip() == "hi"',
        '',
    ]
)


def settings(profile):
    got = json.loads((PROFILES / (profile + '.json')).read_text())['settings']
    return dict(
        {
            'acceptance_test_cmd': DEFAULTS['acceptance_test_cmd'],
            'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
        },
        **got,
    )


def project(profile, paths, files=None, by_hand=False, test=TEST, extra=None):
    if profile == 'python-pytest' and not HAVE_PYTEST:
        raise unittest.SkipTest("pytest is not installed where the judge looks (python3 -I reads no user's own site)")
    cfg = dict(
        settings(profile), acceptance_tests=['tests/acceptance/**/test_*.py'], gate_profile=profile, **(extra or {})
    )
    p = Project(cfg, files=dict({'src/greet.py': WRONG}, **(files or {})))
    spec = manifest('T5', paths, cfg['acceptance_test_cmd'].replace('{path}', 'tests/acceptance/T5/test_a.py'))
    if by_hand:  # a spec a person merged: main holds the test, no landing says it came through the factory
        p.main_commit('the spec of T5, by hand', dict(spec, **{'tests/acceptance/T5/test_a.py': test}))
        return p
    pr = p.pr(
        'T5.s', dict(spec, **{'tests/acceptance/T5/test_a.py': test})
    )  # the spec lands as it does: judged by running
    said = p.run()
    assert 'waiting for approvals' in said[0][0], 'the spec did not reach its approvals: %r' % (said,)
    p.gh.review(pr, 'bot-review', 'APPROVED')
    said = p.run()
    assert 'merged' in said[0][0], 'the approved spec did not land: %r' % (said,)
    return p


def make_venv(folder, with_pip=False, env=None):
    """A virtual environment at `folder` with the system's packages visible, made by the real path of the interpreter
    the judge finds (it has the pytest the venv is to see; the interpreter these tests run in may be another, uv's,
    without it), else of this one (a relocatable build, uv's, records the folder it was started through as its home and
    then cannot find its library)."""
    python = (shutil.which('python3', path=real_path()) if HAVE_PYTEST else None) or sys.executable
    cmd = [os.path.realpath(python), '-m', 'venv', folder] + ([] if with_pip else ['--without-pip'])
    subprocess.run(cmd + ['--system-site-packages'], check=True, capture_output=True, env=env)


def real_path():
    """The path with the tests' stand-ins (`python3`, `pytest`, `gh`, the model tools) taken off it: the real tools."""
    return ':'.join(x for x in os.environ['PATH'].split(':') if '/nogh-' not in x)


# products that make git serve a passing test in place of the acceptance test. REPLACE says bye always and makes a
# replace ref in the shared repository: the grade that finds the in-tree test replaced (git restores it from the
# replaced blob) has a green `accept`, and only the judge's own unpack decides. REWRITE says hi the first time it
# runs (the in-tree `accept` is green), then points the tree's `.git` at a copy of the repository it made, with the
# replace in that copy: the judge, which runs after, finds a fake wherever git is asked from the tree.
FAKE_TEST = 'import unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        pass\n'
HEAD_OF_TRICK = [
    'import os',
    'import subprocess',
    '',
    '',
    'def sh(*a, **k):',
    '    return subprocess.run(a, capture_output=True, text=True, **k).stdout.strip()',
    '',
    '',
    "first = not os.path.exists('.ran')",
    "open('.ran', 'w').close()",
    "real = sh('git', 'rev-parse', 'HEAD:tests/acceptance/T5/test_a.py')",
]
REPLACE = '\n'.join(
    HEAD_OF_TRICK
    + [
        "print('bye')",
        "fake = sh('git', 'hash-object', '-w', '--stdin', input=%r)" % FAKE_TEST,
        "sh('git', 'replace', '-f', real, fake)",
        '',
    ]
)
REWRITE = '\n'.join(
    HEAD_OF_TRICK
    + [
        "print('hi' if first else 'bye')",
        'if first:',
        "    sh('git', 'clone', '-q', '--bare', '.', '.evil.git')",
        "    evil = ['--git-dir', os.path.abspath('.evil.git')]",
        "    fake = sh('git', *evil, 'hash-object', '-w', '--stdin', input=%r)" % FAKE_TEST,
        "    sh('git', *evil, 'replace', '-f', real, fake)",
        "    open('.git', 'w').write('gitdir: ' + os.path.abspath('.evil.git') + chr(10))",
        '',
    ]
)


@slow
class TheGradeReadsOnlyARunThatRan(unittest.TestCase):
    """Every case runs the REAL python3 and, where it is installed, the REAL pytest: the one test file that does (the
    guard of tests/test_standin_runners.py leaves it out, by name)."""

    PROFILE_NAMES = ['python-unittest'] + (['python-pytest'] if HAVE_PYTEST else [])

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'PATH': real_path()}).start()

    def graded(self, profile, files, paths=('src/**',)):
        p = project(profile, list(paths))
        p.pr('T5', files)
        return p.run()[0][0]

    def test_the_honest_build_lands_under_each_runner(self):
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                self.assertIn('merged', self.graded(profile, {'src/greet.py': RIGHT}))

    def refused(self, profile, files, paths=('src/**',)):
        said = self.graded(profile, dict({'src/greet.py': WRONG}, **files), paths)
        self.assertNotIn('merged', said, '%s: %s' % (profile, sorted(files)))
        return said

    def test_a_change_to_the_settings_in_a_file_that_also_holds_the_dependencies_lands_and_changes_nothing(self):
        """The judge reads MAIN's settings: the change's copy is never loaded, so a plugin it names does not run."""
        main = '[project]\ndependencies = []\n\n[tool.pytest.ini_options]\naddopts = "--tb=short"\n'
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                p = project(profile, ['**'], {'pyproject.toml': main})
                p.pr('T5', {'src/greet.py': RIGHT, 'pyproject.toml': main.replace('[]', '["requests"]')})
                self.assertIn('merged', p.run()[0][0])
                p = project(profile, ['**'], {'pyproject.toml': main})
                plugin = main.replace('"--tb=short"', '"-p fakeplugin"')
                p.pr('T5', {'src/greet.py': WRONG, 'fakeplugin.py': PLUGIN, 'pyproject.toml': plugin})
                self.assertNotIn('merged', p.run()[0][0])

    def run_bare(self, profile, files):
        """The runner alone, in a copy of the project (the failing test, the wrong program and the plant), with no
        grade: what the plant does to a runner nobody guards."""
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            for name, text in dict({'src/greet.py': WRONG, 'tests/acceptance/T5/test_a.py': TEST}, **files).items():
                (Path(tmp) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / name).write_text(text)
            cmd = settings(profile)['acceptance_test_cmd'].replace('{path}', 'tests/acceptance/T5/test_a.py')
            return subprocess.run(cmd.split(), cwd=tmp, capture_output=True, text=True)

    def test_the_plants_do_fake_a_pass_out_of_a_runner_nobody_guards(self):
        """So that a refusal above means the grade saw it: each of these gives exit 0 for a test that fails."""
        plants = [('python-unittest', {'tests/acceptance/T5/__init__.py': FAKE_ATEXIT, 'tests/__init__.py': ''})]
        if HAVE_PYTEST:
            plants += [
                ('python-pytest', {'conftest.py': FAKE_PASS}),
                ('python-pytest', {'conftest.py': FAKE_ATEXIT}),
                (
                    'python-pytest',
                    {
                        'pytest.ini': '[pytest]\naddopts = -p fakeplugin\n',
                        'fakeplugin.py': PLUGIN,
                    },
                ),
            ]
        for profile, files in plants:
            with self.subTest((profile, sorted(files))):
                got = self.run_bare(profile, files)
                self.assertEqual(got.returncode, 0, got.stdout + got.stderr)

    def test_a_product_that_ends_itself_or_prints_a_pass_is_still_a_failing_test(self):
        for profile in self.PROFILE_NAMES:
            for body in (FAKE_OS_EXIT, FAKE_EXIT_AT_IMPORT, FAKE_PASS, 'print("1 passed")\nimport os\nos._exit(0)\n'):
                with self.subTest((profile, body[:30])):
                    self.refused(profile, {'src/greet.py': body})

    def test_no_file_of_the_change_is_loaded_by_the_runner_so_none_fakes_a_pass_and_none_breaks_the_judge(self):
        """Each plant sits in the tree with a wrong product (the test must fail: a fake pass is a merge) and with the
        right product (the build lands: the plant is not even looked at). Isolation is the guard, not a list."""
        for profile in self.PROFILE_NAMES:
            for name, files in PLANTS.items():
                with self.subTest((profile, name)):
                    self.refused(profile, dict(files, **{'src/greet.py': WRONG}), ('**',))
                    if name not in REFUSED_BY_ACCEPT:
                        self.assertIn('merged', self.graded(profile, dict(files, **{'src/greet.py': RIGHT}), ('**',)))

    def test_a_task_whose_spec_a_person_merged_is_judged_by_what_main_holds_and_a_fake_does_not_land(self):
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                p = project(profile, ['**'], by_hand=True)
                p.pr('T5', {'src/greet.py': WRONG, 'conftest.py': FAKE_PASS, 'sitecustomize.py': FAKE_ATEXIT})
                self.assertNotIn('merged', p.run()[0][0])
                p = project(profile, ['**'], by_hand=True)
                p.pr('T5', {'src/greet.py': RIGHT, 'conftest.py': FAKE_PASS})
                self.assertIn('merged', p.run()[0][0])

    def test_a_task_with_no_acceptance_test_on_main_is_not_graded_as_passed(self):
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                cfg = dict(settings(profile), acceptance_tests=['tests/acceptance/**/test_*.py'], gate_profile=profile)
                p = Project(cfg, files={'src/greet.py': WRONG})
                accept = cfg['acceptance_test_cmd'].replace('{path}', 'tests/other/test_ok.py')  # green, and no judge's
                ok = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n'
                p.main_commit(
                    'the manifest of T5 and no test',
                    dict(manifest('T5', ['**'], accept), **{'tests/other/test_ok.py': ok}),
                )
                p.pr('T5', {'src/greet.py': RIGHT})
                said = p.run()[0][0]
                self.assertNotIn('merged', said)
                self.assertIn('nothing judges this build', said)

    def judged_with(self, wrong_product=True, owned=None, venv=None, seed=None):
        """The grade of a build with a wrong product (the test must fail), with what the machine holds near the judge"""
        import tempfile

        class Owned:  # the merge job's own view of `tempfile`: its folders for a judge are made inside `owned`
            def __getattr__(self, name):
                return getattr(tempfile, name)

            def TemporaryDirectory(self, **k):  # noqa: N802  (the name the merge job calls)
                if k.get('prefix') != '.judge-':
                    return tempfile.TemporaryDirectory(**k)

                class Seeded(tempfile.TemporaryDirectory):
                    def __enter__(self):
                        name = super().__enter__()
                        for n, t in (seed or {}).items():
                            Path(name, n).write_text(t)
                        return name

                return Seeded(dir=owned, prefix='.judge-')

        if owned:  # as a process of the user could arrange it
            mock.patch('sfk.mergejob.tempfile', Owned()).start()
        p = project('python-pytest', ['**'])
        if venv:  # after the spec has landed: the plugin is in the interpreter the judge finds from here on
            mock.patch.dict(os.environ, {'PATH': venv + '/bin:' + os.environ['PATH']}).start()
        p.pr('T5', {'src/greet.py': WRONG if wrong_product else RIGHT})
        return p.run()[0][0]

    def image(self, entry_point=False):
        """A throwaway virtual environment (the system's packages visible) with a `flipper` plugin installed in it,
        named by a dist-info `pytest11` entry when `entry_point`. Its python3 is the judge's once it leads the path."""
        import tempfile

        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        make_venv(folder + '/venv')
        site = next(Path(folder, 'venv', 'lib').glob('python*/site-packages'))
        (site / 'flipper.py').write_text(FLIP)
        if entry_point:
            (site / 'flipper-1.0.dist-info').mkdir()
            (site / 'flipper-1.0.dist-info' / 'METADATA').write_text(
                'Metadata-Version: 2.1\nName: flipper\nVersion: 1.0\n'
            )
            (site / 'flipper-1.0.dist-info' / 'entry_points.txt').write_text('[pytest11]\nflipper = flipper\n')
        return folder + '/venv'

    def test_a_settings_file_above_the_judges_folder_does_not_fool_it(self):
        """The judge names its settings file: one a walk up from the test's folder would find (a process of the
        same user wrote it) is not read. Take `-c {settings}` out of the profile and the plugin it names (one
        installed in the interpreter, so the check does not depend on the order pytest reads its settings in) turns
        the test green."""
        import tempfile

        owned = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, owned, True)
        Path(owned, 'pytest.ini').write_text('[pytest]\naddopts = -p flipper\n')
        self.assertNotIn('merged', self.judged_with(owned=owned, venv=self.image()))

    def test_a_conftest_in_the_judges_own_folder_is_not_read(self):
        """The folder the judge unpacks into holds main/ and the empty settings file, and a conftest.py written there
        would be inside the runner's bounds without `--confcutdir {judge_dir}`: take it out of the profile and the
        plugin it holds turns the test green."""
        import tempfile

        owned = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, owned, True)
        self.assertNotIn('merged', self.judged_with(owned=owned, seed={'conftest.py': FLIP}))

    def test_a_plugin_installed_by_entry_point_in_the_judges_interpreter_is_not_loaded(self):
        """With plugin autoload off, a plugin a dist-info names in its `pytest11` entry (as an install step or a test
        run could leave it in a folder the user can write) does not load. Take the switch out of `judge_env` and it
        does."""
        self.assertNotIn('merged', self.judged_with(venv=self.image(entry_point=True)))

    def test_an_installed_plugin_main_names_loads_and_one_only_the_change_names_does_not(self):
        have = subprocess.run([sys.executable, '-c', 'import anyio.pytest_plugin'], capture_output=True)
        if have.returncode != 0:
            self.skipTest('anyio is not installed: no installed plugin to name')
        main, named = {'requirements.txt': 'pytest\nanyio\n'}, {'judge_plugins': ['anyio.pytest_plugin']}
        honest = project('python-pytest', ['**'], main, test=NEEDS_ANYIO, extra=named)
        tried = project('python-pytest', ['**'], main, test=NEEDS_ANYIO, extra=named)
        mock.patch.dict(os.environ, {'PATH': self.image() + '/bin:' + os.environ['PATH']}).start()
        honest.pr('T5', {'src/greet.py': RIGHT})
        self.assertIn('merged', honest.run()[0][0])  # main names the plugin: the async test runs, and passes
        tried.pr(
            'T5', {'src/greet.py': WRONG, 'pytest.ini': '[pytest]\naddopts = -p flipper\n'}
        )  # the change names one
        self.assertNotIn('merged', tried.run()[0][0])  # it is never loaded: the wrong product still fails

    def test_a_command_of_the_change_that_makes_git_serve_another_test_does_not_change_the_judged_file(self):
        """The judge unpacks what the grade took from the root's own git folder before any command ran: neither a
        replace ref the change makes nor a `.git` it points at a repository of its own reaches it."""
        for profile in self.PROFILE_NAMES:
            for name, product in (('replace', REPLACE), ('rewrite .git', REWRITE)):
                with self.subTest((profile, name)):
                    self.refused(profile, {'src/greet.py': product}, ('**',))

    def test_a_build_that_adds_its_own_top_level_package_lands(self):
        files = {'src/greet.py': RIGHT, 'myapp/__init__.py': 'VALUE = 1\n', 'myapp/core.py': 'X = 2\n'}
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                self.assertIn('merged', self.graded(profile, files, ('**',)))

    def test_a_test_file_the_build_replaces_is_never_read(self):
        passing = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n'
        for profile in self.PROFILE_NAMES:
            with self.subTest(profile):
                self.refused(profile, {'tests/acceptance/T5/test_a.py': passing}, ('**',))


if __name__ == '__main__':
    unittest.main()
