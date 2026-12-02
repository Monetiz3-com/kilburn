"""Puts `scripts/` on the import path: the one place that does it. Every test file that imports kit code imports this
first (its name sorts before every other module, so the import sorter keeps it first), which makes a file run the same
alone as in the full run. `tests/test_imports_alone.py` imports every test file in a fresh process to keep it so."""

import atexit
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
for _name in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE'):  # git run from a hook or a worktree
    os.environ.pop(_name, None)  # a test's git works in the folder the test made, never in the one it was run from
SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from chatstart.family import CI_MARKERS  # noqa: E402  (the kit's own list, after the path that finds it)

for _name in CI_MARKERS:  # a hosted runner (GitHub's sets CI and GITHUB_ACTIONS) is a build server the kit refuses;
    os.environ.pop(_name, None)  # a test that means one sets the marker itself, as test_w22_fs_30_core does
# the folders of the kit's code: the core (`sfk`) and every package beside it, found, so a new package is read by every
# test that reads the code (the lints) without being listed again
CODE_FOLDERS = tuple(sorted(p.name for p in SCRIPTS.iterdir() if (p / '__init__.py').is_file()))

# Every temporary folder a test process makes is removed when the process ends: the per-process home, the stand-in `gh`,
# and every project fixture. They used to pile up by the thousand (a fast run left about three thousand), which filled
# a computer's disk. A folder the product makes itself is the product's to remove (and a test holds it to that).
_made = []
_mkdtemp = tempfile.mkdtemp


def _tracked_mkdtemp(*args, **kwargs):
    folder = _mkdtemp(*args, **kwargs)
    _made.append(folder)
    return folder


tempfile.mkdtemp = _tracked_mkdtemp
atexit.register(lambda: [shutil.rmtree(folder, ignore_errors=True) for folder in _made])

# A set-up that opens its pull request takes its own files out of the working copy; most tests read those files after
# the run, so they keep them. The tests of that behaviour (test_attacks_setup_ad.py) put REAL_CLEAN back.
from onboarding import wizard as _wizard  # noqa: E402

from sfk import halts as _halts  # noqa: E402
from sfk import release as _release  # noqa: E402

_real_claim = _halts.claim
_origin_address = _halts.origin_address


def _git(home, *args):
    return subprocess.run(['git', '-C', str(home), *args], capture_output=True, text=True)


def _claim_where_there_is_a_repository(cfg, root, ref=_halts.CLAIM):
    """A test's project folder with no git folder, or no remote, has nothing to claim on, and is given the claim;
    where there is a repository with a remote the claim is the real one (a runner that cannot claim does not run:
    tests/test_runner_claim.py)."""
    home = Path(str(root))
    reachable = (home / '.git').exists() and 'origin' in _git(home, 'remote').stdout.split()
    if reachable and _origin_address(home, cfg)[2]:  # the settings name a GitHub repository: no test reaches it
        return ''
    return _real_claim(cfg, root, ref) if reachable else ''


_halts.claim = _claim_where_there_is_a_repository


class WaitedForReal(BaseException):
    """Not an `Exception`: a pass that catches what a step throws would swallow it and a test would go on."""


def _no_real_wait(seconds):
    raise WaitedForReal('a test waited %s seconds for real: give it a clock (patch sfk.release.pause)' % seconds)


_release.pause = _no_real_wait  # a test of the wait puts its own clock here; no other test may wait for the release


import unittest as _unittest  # noqa: E402

_run_test = _unittest.TestCase.run


def _run_with_the_environment_kept(self, result=None):
    """Every test is run so that the process environment is the same after it as before it: a patch a test started and
    never stopped (the clock, the scan, the grade wrapper) is undone here, so no test can change what a later one reads.
    What a module's own set-up or tear-down does is outside this and is for `tests/full.py` to name."""
    before = dict(os.environ)
    try:
        return _run_test(self, result)
    finally:
        if dict(os.environ) != before:
            os.environ.clear()
            os.environ.update(before)
        mergejob = sys.modules.get('sfk.mergejob')  # what the job last heard of a wrapper is believed for 30 seconds: a
        if mergejob is not None:  # test that left a refusal there would decide the next test's grade, so it is cleared
            mergejob.WRAPPER_ASKED.clear()


_unittest.TestCase.run = _run_with_the_environment_kept

REAL_CLEAN = _wizard.clean_working_copy
_wizard.clean_working_copy = lambda journal, out: None


MODEL_TOOLS = ('claude', 'codex')  # the commands of the model tools


def _no_sign_in():
    """No test may depend on a GitHub sign-in or the network: `gh` is a stand-in that is never signed in, first on the
    path, for every test (tests that need a `gh` answer bring their own)."""
    folder = tempfile.mkdtemp(prefix='nogh-')
    stand_in = Path(folder) / 'gh'
    stand_in.write_text('#!/bin/sh\necho "gh: not signed in (the tests never use a sign-in)" >&2\nexit 1\n')
    stand_in.chmod(stand_in.stat().st_mode | stat.S_IXUSR)
    for tool in MODEL_TOOLS:  # a model tool never starts in a test: the real one could spend the owner's subscription
        never = Path(folder) / tool
        never.write_text(
            '#!/bin/sh\necho "%s: a test started the real model tool (tests use a stand-in)" >&2\nexit 97\n' % tool
        )
        never.chmod(never.stat().st_mode | stat.S_IXUSR)
    npm = (
        Path(folder) / 'npm'
    )  # `npm test` runs the project's own test script without starting node (which leaves a cache)
    npm.write_text(
        '#!/usr/bin/env python3\nimport json, subprocess, sys\n'
        'if sys.argv[1:] in (["install"], ["ci"]):\n    sys.exit(print("up to date, audited 1 package in 1s"))\n'
        'if sys.argv[1:] != ["test"]:\n    sys.exit("npm: only `npm test` and `npm install` exist in a test")\n'
        'script = json.load(open("package.json")).get("scripts", {}).get("test")\n'
        'sys.exit(subprocess.call(script, shell=True) if script else 1)\n'
    )
    npm.chmod(npm.stat().st_mode | stat.S_IXUSR)
    # pytest is a tool the machine may or may not have: a verdict never depends on it. `pytest` and `python3 -m pytest`
    # are the stand-in of tests/standin_pytest.py; any other `python3` is the python running the tests, so a process
    # started with `--python python3.9` runs its children on 3.9 too
    here = Path(__file__).resolve().parent / 'standin_pytest.py'
    run = '"%s" "%s"' % (sys.executable, here)
    wrapper = '\n'.join(
        [
            '#!%s' % sys.executable,
            'import os, sys',
            'args, i = sys.argv[1:], 0',
            'while i < len(args) and args[i].startswith("-") and not args[i].startswith(("-m", "-c")):',
            '    i += 2 if args[i] in ("-X", "-W") else 1  # the options that come before the module, and their values',
            'name = ""',
            'if i < len(args) and args[i] == "-m" and i + 1 < len(args):',
            '    name, rest = args[i + 1], args[i + 2 :]',
            'elif i < len(args) and args[i].startswith("-m"):  # -mpytest',
            '    name, rest = args[i][2:], args[i + 1 :]',
            'if name == "pytest":',
            '    os.execv(%r, [%r, %r] + rest)' % (sys.executable, sys.executable, str(here)),
            'os.execv(%r, [%r] + args)' % (sys.executable, sys.executable),
            '',
        ]
    )
    for name in ('python3', 'python', 'python3.%d' % sys.version_info[1]):  # every name the fixtures might use
        py = Path(folder) / name
        py.write_text(wrapper)
        py.chmod(py.stat().st_mode | stat.S_IXUSR)
    sbt = Path(folder) / 'sbt'  # no JVM in a test: sbt is the stand-in of tests/standin_sbt.py (recorded output)
    sbt.write_text(
        '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, Path(__file__).resolve().parent / 'standin_sbt.py')
    )
    sbt.chmod(sbt.stat().st_mode | stat.S_IXUSR)
    for name in ('pytest', 'py.test'):
        cmd = Path(folder) / name
        cmd.write_text('#!/bin/sh\nexec %s "$@"\n' % run)
        cmd.chmod(cmd.stat().st_mode | stat.S_IXUSR)
    os.environ['PATH'] = folder + os.pathsep + os.environ.get('PATH', '')


_no_sign_in()

REAL_HOME = os.environ.get('HOME', '')


def _own_home():
    """Every test process has its own empty home folder, so no test reads or writes the real one: what the computer
    holds (the tools' skills, a sign-in, a git configuration) never decides a result. A test that needs installed
    skills installs them into this folder itself."""
    os.environ['HOME'] = tempfile.mkdtemp(prefix='home-')
    for name in ('CODEX_HOME', 'XDG_CONFIG_HOME', 'GIT_CONFIG_GLOBAL'):
        os.environ.pop(name, None)
    (Path(os.environ['HOME']) / '.gitconfig').write_text(
        '[user]\n\tname = tester\n\temail = tester' + '@' + 'tests.invalid\n'
    )


_own_home()


def _no_typing():
    """No test may wait for a person: when the tests run in a terminal, standard input (and every child's) is closed
    to an empty file, as it already is in any run that is not started by hand. A test that needs a terminal or a typed
    answer brings its own (a stand-in `isatty`, an `ask` or an answers file)."""
    try:
        if not os.isatty(0):
            return
    except OSError:
        return
    empty = os.open(os.devnull, os.O_RDONLY)
    os.dup2(empty, 0)
    os.close(empty)


_no_typing()


def _no_network():
    """Closes the network to what honours the proxy variables (git, urllib, curl): each points at a closed local port,
    so a connection to any outside host, a made-up one included, is refused at once and the test fails loudly; only
    this computer is exempt. A direct socket, or an opener built with no proxy, is not held by this."""
    closed = 'http://127.0.0.1:9'
    for name in ('http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY'):
        os.environ[name] = closed
    os.environ['no_proxy'] = os.environ['NO_PROXY'] = '127.0.0.1,localhost'


_no_network()

# The grade wrapper most tests set is `["env"]`: it runs the command as it is and changes nothing, and the stand-in of
# tests/standin_wrapper.py gives a command its own python and environment but no container of its own, so a real mount
# probe of either would read this computer's own mounts (which, on a machine that is itself a container, are many).
# For those two the probe says "narrow" without running. Every other wrapper is probed for real (tests/test_probe.py,
# tests/test_w22_probe_in_the_pass.py and tests/test_w22_probe_shapes.py bring their own).
from sfk import mergejob as _mergejob  # noqa: E402

_real_probe = _mergejob.wrapper_probe


def _probe_but_not_the_no_op_wrapper(wrapper):
    no_container = list(wrapper) == ['env'] or any(str(w).endswith('standin_wrapper.py') for w in wrapper)
    return '' if no_container else _real_probe(wrapper)


_mergejob.wrapper_probe = _probe_but_not_the_no_op_wrapper

# The chat-start check asks whether github.com answers: a test never needs the network (or a sandbox that cuts it), so
# in the tests' own process it answers yes; a test of the command in a process of its own uses `precheck_online`.
from chatstart import precheck as _precheck  # noqa: E402

_precheck.reach = lambda: True


def slow(obj):
    """Marks a test class or method as part of the full set only: `python3 tests/fast.py` leaves it out, and the
    full run (`python3 -m unittest discover -s tests -p 'test_*.py'`) keeps it. The walk's removal cases and the
    slowest real-repository tests carry it; no attack test may (`tests/test_suite_split.py` fails if one does)."""
    obj.__slow__ = True
    return obj


def _warnings_are_errors():
    """A Python warning raised from the kit's own code or tests fails the test (the standard library's own do not), so a
    later Python that turns a deprecation into an error finds nothing new. A test that returns a value is ours too.
    A resource left open (a socket, a file) is a ResourceWarning that only shows when the object is collected: it is
    noted, and the run fails at its end with where it was, in the full set as in the fast set."""
    import gc
    import unittest
    import warnings

    ours = r'(?:%s|factory|hooks|approve_handler|fast|push|walk\w*|fake|helpers|repo_helpers)' % '|'.join(CODE_FOLDERS)
    warnings.filterwarnings('error', module=r'(?:%s|test_\w+|_paths)(?:\..*)?$' % ours)
    warnings.filterwarnings('error', message='It is deprecated to return a value')  # unittest says it of our test
    warnings.simplefilter('always', ResourceWarning)
    left_open, shown = [], warnings.showwarning

    def record(message, category, filename, lineno, file=None, line=None):
        if issubclass(category, ResourceWarning):
            left_open.append('%s:%s %s' % (filename, lineno, message))
        else:
            shown(message, category, filename, lineno, file, line)

    warnings.showwarning = record
    stop = unittest.TestResult.stopTestRun

    def stop_test_run(self):
        stop(self)
        gc.collect()  # what is left open is warned of when it is collected
        if left_open:
            note = unittest.TestCase('run')
            note.id = lambda: 'a resource was left open'
            self.failures.append((note, 'a test or the product left a resource open:\n  ' + '\n  '.join(left_open)))
            left_open.clear()

    unittest.TestResult.stopTestRun = stop_test_run


_warnings_are_errors()


# The owner's forward commands ask for a terminal, the typed name and the owner's mark. A test not about those
def _owner_checks_off():
    # three runs with them off: this is the only place that turns them off, and production code never reads it.
    # `real_owner_checks()` puts the real ones back for the tests that are about them.
    from contextlib import contextmanager

    from sfk import approvals, common

    real = (common.owner_asks, approvals.mark_problem, approvals.seal, approvals.trusted)
    common.owner_asks = lambda what, name: None
    approvals.mark_problem = lambda rec, cfg, store_dir: ''
    approvals.seal = lambda store, rec: rec
    approvals.trusted = lambda root, cfg: cfg  # the key and the store as the test's own settings name them

    @contextmanager
    def real_owner_checks(from_main=False):
        """The real checks; the key and the store stay the test's own settings unless `from_main`."""
        old = (common.owner_asks, approvals.mark_problem, approvals.seal, approvals.trusted)
        common.owner_asks, approvals.mark_problem, approvals.seal = real[:3]
        approvals.trusted = real[3] if from_main else old[3]
        try:
            yield
        finally:
            common.owner_asks, approvals.mark_problem, approvals.seal, approvals.trusted = old

    return real_owner_checks


real_owner_checks = _owner_checks_off()


def _no_cloud_tools_here():
    """The machine the tests run on may have cloud command line tools installed: a run's start must not depend on that.
    The tests that mean a tool on the path say so (`freshstart.hookless.TOOLS`)."""
    from freshstart import hookless

    hookless.TOOLS = []


_no_cloud_tools_here()


STATED_MEMORY_MB = 64 * 1024  # what every test's machine has free, unless a test states otherwise


def _memory_as_stated():
    """The free memory a run reads is stated, not measured: a busy machine (GitHub's macOS runner has 7 GB, and the
    fast set fills it) left less than one agent's 2 GB and its reserve, so no agent started and a hundred tests failed
    for want of memory they never meant to test. The tests of the reading itself use the real one, `real_memory_mb`;
    a test of a small machine states it in `agent_budget`, which comes first."""
    from sfk import budget

    real = budget._memory_mb
    budget._memory_mb = lambda: STATED_MEMORY_MB
    return real


real_memory_mb = _memory_as_stated()


def _real_names_check():
    """The question about the words that look like names is the real one in every test: it was once replaced by a
    function that asked nothing, and neither a 772-second check nor the thousand names of a real plan showed in a
    test."""
    from sfk import answers

    return answers.unanswered


real_unanswered = _real_names_check()


def _remote_not_asked():
    """The typed yes that `origin` is the project's address is not asked in a test not about it: a scripted set-up would
    meet one more question. The tests about it put the real question back with `real_same_repository`."""
    from contextlib import contextmanager

    from freshstart import chatside

    real = chatside.same_repository
    chatside.same_repository = lambda a, root, repo: None

    @contextmanager
    def real_same_repository():
        old = chatside.same_repository
        chatside.same_repository = real
        try:
            yield
        finally:
            chatside.same_repository = old

    return real_same_repository


real_same_repository = _remote_not_asked()


def _fixtures_that_are_no_repositories():
    """A start looks at the names in main's tree and stops when it cannot (`surfacerules.uncovered`). A test's folder
    that says for itself it is no repository, and so has no tree, is not stopped; a real repository is looked at, and
    the tests about the gate put the real look back with `surfacerules.uncovered.real`."""
    import subprocess

    from sfk import surfacerules

    real = surfacerules.uncovered

    def lenient(cfg, root, ref):
        bare = subprocess.run(['git', '-C', str(root), 'rev-parse', '--git-dir'], capture_output=True).returncode
        return ([], True) if bare else real(cfg, root, ref)

    lenient.real = real
    surfacerules.uncovered = lenient


_fixtures_that_are_no_repositories()


def set_id(root, ident):
    """Make `ident` the runner id of this folder, as the kit writes it (a test that plays another computer)."""
    from pathlib import Path

    from reporting import haltside

    p = Path(root) / haltside.RUNNER_ID
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('%s %s\n' % (ident, haltside._place(root)))
