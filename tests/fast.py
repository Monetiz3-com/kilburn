"""The fast set: every test that is not marked `slow` (see `_paths.slow`), including one whole walk and every attack
test, one fresh process per test module on all the computer's cores. Run it before every push: `python3 tests/fast.py`.
The full set (`python3 -m unittest discover -s tests -p 'test_*.py'`) runs before a landing and in every go-ahead round
and keeps every test. Arguments: `-v`, `-f` (stop at the first failure), `--serial` (one process, no isolation),
`--linked-tmp` (every temporary folder is reached through a link, as on a Mac), `--non-root` (the run is made as
a user that is not root, in a copy of the checkout it owns: the kit's users are not root, and what only root can do
hides a fault; where the run is already not root it says so and runs as it is), `--no-sockets` (every socket refused,
as in a reviewer's sandbox that forbids them: a test that needs one must be marked, and is skipped),
`--python NAME[,NAME...]` (the same run under each interpreter named, every child process included), `--all` (the
slow tests too: what `tests/full.py` runs first, then its leak pass).
Standard library only, and nothing newer than Python 3.9."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

TESTS = Path(__file__).resolve().parent
LAST = {}  # what the last `main` run found (tests run, seconds each file took, failures), for `tests/full.py`
SECONDS = {  # what the heaviest modules take on a core, so they start first (measured)
    'test_mergejob': 80,
    'test_wizard': 60,
    'test_adapters': 50,
    'test_end_to_end': 20,
    **{'test_end_to_end_removals_%d' % n: 150 for n in range(1, 7)},  # a sixth of the 66 whole walks each
}


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item


def is_slow(test):
    method = getattr(test, test._testMethodName, None)
    return bool(getattr(type(test), '__slow__', False) or getattr(method, '__slow__', False))


def discovered():
    found = unittest.defaultTestLoader.discover(str(TESTS), pattern='test_*.py', top_level_dir=str(TESTS))
    return list(flatten(found))


def module_of(test):
    return type(test).__module__


def run_module(name, argv):
    """In a fresh process: the fast tests of one module. Prints one JSON line: tests run, failing ids, the report."""
    import io

    tests = [  # this one
        t for t in flatten(unittest.defaultTestLoader.loadTestsFromName(name)) if '--all' in argv or not is_slow(t)
    ]
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2 if '-v' in argv else 1, failfast='-f' in argv).run(
        unittest.TestSuite(tests)
    )
    failed = [t.id() for t, _ in result.failures + result.errors]
    print(json.dumps({'ran': result.testsRun, 'failed': failed, 'report': stream.getvalue()}))
    return 0


def change_notes(root=None, cfg=None):
    """(closing line, refused): the change-note rule held by the gate, not by a reminder: a change adds notes and never
    edits one that is already on main (`factory fragments check`, against origin/main when that exists here)."""
    from kitkeeping import fragments

    from sfk.common import DEFAULTS, FactoryError, git, merge

    root = Path(root or TESTS.parent)
    if git(root, 'rev-parse', '--verify', '-q', 'origin/main', check=False).returncode != 0:
        return 'change notes: not checked (there is no origin/main here)', False
    try:
        bad = fragments.check(root, cfg or merge(DEFAULTS, {}), 'origin/main', 'HEAD')
    except FactoryError as e:
        bad = [str(e)]
    return 'change notes: %s' % ('REFUSED: ' + '; '.join(bad)[:300] if bad else 'ok, no landed note edited'), bool(bad)


def ceilings_line(main_text):
    """(closing line, refused): the size ceilings compared with main's CONTRIBUTING.md, or the words that say they could
    not be (`test_ceilings.not_checked`)."""
    from test_ceilings import not_checked

    said = not_checked(main_text)
    return ('ceilings: ' + said if said else 'ceilings: compared with main'), False


def signing_line(path=None):
    """(closing line, refused): the signing tests use the real `openssl` (a stand-in for the tool that makes and checks
    a signature would prove nothing), and are skipped, said, where it is not installed. `path` stands in for PATH."""
    if shutil.which('openssl', path=path):
        return 'signing: tested with openssl', False
    return 'signing: NOT TESTED: openssl is not installed, so the signing tests did not run', False


def kit_config(root=None):
    """The text of the kit's own repository configuration (the shared one, when this is a linked worktree), or None
    when this is not a git checkout: what a run must leave exactly as it found it."""
    root = root or TESTS.parent
    r = subprocess.run(
        ['git', '-C', str(root), 'rev-parse', '--git-common-dir'], capture_output=True, text=True, check=False
    )
    if r.returncode != 0:
        return None
    path = Path(root) / r.stdout.strip() / 'config'
    try:
        return path.read_text()
    except OSError:
        return None


def config_line(before, after):
    """(closing line, refused): the kit's repository configuration after the run against what it was before. A test
    or the product that writes into the repository it is run from (core.bare, a remote, a hook path) fails the run."""
    if before is None or after is None:
        return 'kit repository config: not checked (this is not a git checkout)', False
    if before == after:
        return 'kit repository config: unchanged', False
    gone = sorted(set(before.splitlines()) - set(after.splitlines()))
    new = sorted(set(after.splitlines()) - set(before.splitlines()))
    said = '; '.join(['-' + x.strip() for x in gone] + ['+' + x.strip() for x in new])[:300]
    return 'kit repository config: REFUSED: the run changed the repository it was run from (%s)' % said, True


def closing_line(ran, seconds, cores, failed, checks, label='the fast set'):
    """The last line of the fast set. A change-note check that could not run (no origin/main here) is not a failure
    for a person without the remote, but the last line says so in capitals, so that "ok" is never read as "checked"."""
    unchecked = [
        name
        for name, mark in (('change notes', 'change notes: not checked'), ('ceilings', 'ceilings: NOT checked'))
        if any(line.startswith(mark) for line, _ in checks)
    ]
    unsigned = any(line.startswith('signing: NOT TESTED') for line, _ in checks)
    return '%s: %d tests in %.0f seconds on %d cores, %s%s%s (Python %s)' % (
        label,
        ran,
        seconds,
        cores,
        'ok' if not failed else 'FAILED',
        ', %s NOT checked' % ' and '.join(unchecked) if unchecked else '',
        ', SIGNING NOT TESTED: no openssl' if unsigned else '',
        '.'.join(str(x) for x in sys.version_info[:3]),
    )


RUFF = 'ruff==0.16.9'  # the version the checks workflow pins (.github/workflows/ci.yml)


LINT_REQUIRED = 'FACTORY_LINT_REQUIRED'  # set by tests/push.py: an upload's checks never close with the lint unrun


def lint(root=None, elsewhere=False, required=None):
    """[(closing line, refused)] for ruff check and ruff format --check over the code and the tests. In an upload's
    checks (`required`, which tests/push.py sets) a run with no ruff is refused, so an upload never closes with its
    lint unrun; the non-root pass, whose lint the pass as root of the same upload runs (`elsewhere`), says so and goes
    on. Anywhere else (the checks workflow, whose own job runs the lint) it is said and not refused."""
    root = Path(root or TESTS.parent)
    required = os.environ.get(LINT_REQUIRED) == '1' if required is None else required
    if not shutil.which('ruff'):
        if elsewhere:
            return [('lint not run here: the pass as root runs it', False)]
        if required:
            return [('lint NOT run: ruff is not installed (pip install %s)' % RUFF, True)]
        return [('lint not run: ruff is not installed (the checks workflow runs it in its own job)', False)]
    folders = [d for d in ('scripts', 'tests', 'examples', 'cloud') if (root / d).is_dir()]
    out = []
    for name, argv in (('check', ['check']), ('format', ['format', '--check'])):
        r = subprocess.run(['ruff'] + argv + folders, cwd=str(root), capture_output=True, text=True)
        said = (r.stdout + r.stderr).strip().splitlines()
        out.append(
            (
                'lint %s: %s' % (name, 'ok' if r.returncode == 0 else 'REFUSED: ' + ' | '.join(said[:3])[:300]),
                r.returncode != 0,
            )
        )
    return out


def own_tmp(scratch, name):
    """The temporary folder of one test process: under the shared scratch folder (so what it leaves is still seen)
    but its own, so a test that looks in its temporary folder sees what it made and not what another process is
    making."""
    folder = os.path.join(scratch, name)
    os.makedirs(folder, exist_ok=True)
    os.chmod(folder, 0o755)  # a test that runs a command as another user lets it reach what it made here
    return folder


MEMORY_NEEDED = 2 * 1024**3  # a container's default /dev/shm can be 64 MB: the fast set needs a good deal more


def memory_folder(path='/dev/shm', room=os.statvfs):
    """The folder in memory for the scratch folders: `path` when it can be written and has room for them, else None
    (the normal temporary folder). `room` stands in for the free-space answer in a test."""
    try:
        free = room(path)
        return path if os.access(path, os.W_OK) and free.f_bavail * free.f_frsize >= MEMORY_NEEDED else None
    except OSError:
        return None


def outside_home(where=None, home=None):
    """The folder for the scratch folders when the temporary folder is inside the user's real home: `/tmp`, else None
    (the temporary folder as it is). A test's project made under the home would sit below the user's own tool settings
    there, which set-up counts as loaded from above and refuses, as it should for a real folder; the tests' projects
    are each in a home of their own, so the real home is only a folder above them, not the home set-up skips."""
    try:
        import pwd

        home = home or pwd.getpwuid(os.getuid()).pw_dir
    except (ImportError, KeyError):
        home = home or os.path.expanduser('~')
    where, home = os.path.realpath(where or tempfile.gettempdir()), os.path.realpath(home)
    inside = where == home or where.startswith(home.rstrip(os.sep) + os.sep)
    return '/tmp' if inside and os.path.isdir('/tmp') and os.access('/tmp', os.W_OK) else None


NOBODY = 65534


def as_nobody():
    """For a child process (`preexec_fn`): drop to a user that is not root."""
    os.setgroups([])
    os.setgid(NOBODY)
    os.setuid(NOBODY)


def non_root_copy(home):
    """A copy of the checkout, with its history, that the other user owns: a clone for the history, the working tree
    laid over it (what is not committed yet is tested too), and the caller's own git settings left out."""
    os.chmod(home, 0o755)  # the other user walks through it to reach the copy
    kit = Path(home) / 'kit'
    subprocess.run(['git', 'clone', '-q', '--no-hardlinks', str(TESTS.parent), str(kit)], check=True)
    shutil.copytree(TESTS.parent, kit, ignore=shutil.ignore_patterns('.git', '__pycache__'), dirs_exist_ok=True)
    refs = '+refs/remotes/origin/main:refs/remotes/origin/main'  # main, as the checkout knows it: the checks compare
    got = subprocess.run(
        ['git', '-C', str(kit), 'fetch', '-q', str(TESTS.parent), refs], capture_output=True, text=True
    )
    if got.returncode != 0:
        raise RuntimeError('this checkout has no origin/main: fetch main first: git fetch origin main')
    subprocess.run(['git', '-C', str(kit), 'remote', 'set-url', 'origin', str(kit)], check=True)  # no one else's folder
    for here, dirs, files in os.walk(home):
        for name in dirs + files:
            os.chown(os.path.join(here, name), NOBODY, NOBODY, follow_symlinks=False)
    os.chown(home, NOBODY, NOBODY)
    return kit


def searchable(folder):
    """Whether the other user can search this PATH folder: one it cannot (the caller's own, a stand-in made as root)
    makes a shell say "Permission denied" for a program that is simply not there."""
    return subprocess.run(['test', '-x', folder], preexec_fn=as_nobody).returncode == 0


def non_root(argv):
    """`--non-root`: the exit code of the same run made as a user that is not root, or None when this run already is."""
    if os.geteuid() != 0:
        print(
            '--non-root: this run is already a user that is not root: it is the check, and it runs as it is', flush=True
        )
        return None
    home = tempfile.mkdtemp(prefix='non-root-')
    try:
        kit = non_root_copy(home)
        env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}  # nothing the caller set reaches a test
        env.update(
            HOME=home, TMPDIR=home, PATH=os.pathsep.join(x for x in env['PATH'].split(os.pathsep) if searchable(x))
        )
        print('--non-root: the fast set as user %d, in a copy of the checkout it owns' % NOBODY, flush=True)
        args = [a for a in argv if a != '--non-root'] + ['--lint-in-root-pass']
        return subprocess.run(
            [sys.executable, str(kit / 'tests' / 'fast.py')] + args, cwd=str(kit), env=env, preexec_fn=as_nobody
        ).returncode
    finally:
        shutil.rmtree(home, ignore_errors=True)


def linked(scratch):
    """A link to the scratch folder, made beside it: temporary folders made through it are reached through a link, as a
    Mac's /tmp and /var are (`--linked-tmp`)."""
    link = scratch + '-link'
    os.symlink(scratch, link)
    return link


def process_env(argv, name=None, scratch=None):
    """The environment of a test process: its own temporary folder (`scratch`), and with `--no-sockets` the folder whose
    `sitecustomize.py` refuses every socket (tests/no_sockets), which the processes it starts inherit."""
    env = dict(os.environ)
    if scratch:
        env['TMPDIR'] = own_tmp(scratch, name)
    if '--no-sockets' in argv:
        env['PYTHONPATH'] = os.pathsep.join(filter(None, [str(TESTS / 'no_sockets'), env.get('PYTHONPATH')]))
    return env


def in_a_process(name, argv, scratch=None):
    began = time.monotonic()
    r = subprocess.run(
        [sys.executable, str(TESTS / 'fast.py'), '--module', name] + [a for a in argv if a != '--serial'],
        capture_output=True,
        text=True,
        env=process_env(argv, name, scratch),
    )
    lines = [x for x in r.stdout.splitlines() if x.startswith('{')]
    try:
        got = json.loads(lines[-1])
    except (IndexError, ValueError):
        got = {'ran': 0, 'failed': ['%s (it did not run)' % name], 'report': (r.stdout + r.stderr)[-2000:]}
    return name, got, time.monotonic() - began


def under_python(argv, script='fast.py'):
    """`--python NAME[,NAME...]`: the same run under each interpreter named (a name or a path), one after the other,
    with a folder first on the PATH in which `python3` and `python` are that interpreter, so every process the kit or
    a test starts gets it too. Every one runs; the answer is the first that failed, and a missing one is a failure."""
    i = argv.index('--python')
    wants, rest = (argv[i + 1] if i + 1 < len(argv) else '').split(','), argv[:i] + argv[i + 2 :]
    worst = 0
    for want in wants:
        exe = shutil.which(want) or (want if want and os.access(want, os.X_OK) else '')
        if not exe:
            print('no such Python: %r (install one, for example `uv python install 3.9`)' % want)
            worst = worst or 2
            continue
        folder = tempfile.mkdtemp(prefix='python-')
        for name in ('python3', 'python'):
            os.symlink(exe, os.path.join(folder, name))
        env = dict(os.environ, PATH=folder + os.pathsep + os.environ.get('PATH', ''))
        try:
            code = subprocess.run([exe, str(TESTS / script)] + rest, env=env).returncode
            worst = worst or code
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    return worst


HELP = """python3 tests/fast.py [--all | --only FILE,FILE | --python PYTHON | --non-root]
The fast set: every test except the slow ones, then the closing checks (lint, change notes, ceilings).
  --all      the full set, as tests/full.py runs it
  --only     some files of the fast set, with every closing check
  --python   the same set under another Python, for example the oldest supported one
It takes about twelve to eighteen minutes on four cores."""


def main(argv):
    if '--help' in argv or '-h' in argv:
        print(HELP)
        return 0
    if '--non-root' in argv and (code := non_root(argv)) is not None:
        return code
    if '--python' in argv:
        return under_python(argv)
    if '--module' in argv:
        return run_module(argv[argv.index('--module') + 1], argv)
    tests = discovered()
    kept = tests if '--all' in argv else [t for t in tests if not is_slow(t)]
    if (
        '--only' in argv
    ):  # some files of the fast set (`--only test_a,test_b`), with every closing check: the push's second look
        named = set(argv[argv.index('--only') + 1].split(','))
        missing = sorted(n for n in named if not (TESTS / (n + '.py')).is_file())  # a path, a `.py`, a typo
        if missing:  # an error that names it, never "0 tests ... ok"
            print(
                '--only names %s: no such test file in tests/; give module names such as test_a,test_b, '
                'with no folder and no .py' % ', '.join(missing)
            )
            return 2
        kept = [t for t in kept if module_of(t) in named]
        if not kept:  # the push's second look can name only slow files: the closing checks still run
            print('--only: every file named is in the slow set, so no test runs here, only the closing checks')
    config_before = kit_config()
    counts = {}
    for t in kept:
        counts[module_of(t)] = counts.get(module_of(t), 0) + 1
    cores = os.cpu_count() or 1
    print(
        ('full set: %d tests, %d cores' % (len(kept), cores))
        if '--all' in argv
        else 'fast set: %d tests, %d left for the full set, %d cores' % (len(kept), len(tests) - len(kept), cores),
        flush=True,
    )
    if '--serial' in argv:
        result = unittest.TextTestRunner(verbosity=2 if '-v' in argv else 1).run(unittest.TestSuite(kept))
        return 0 if result.wasSuccessful() else 1
    order = sorted(counts, key=lambda n: -(SECONDS.get(n) or counts[n] * 0.3))  # the heaviest first
    began, ran, failed, took = time.monotonic(), 0, [], {}
    memory = memory_folder()  # folders in memory where the computer has them and room for them
    if memory is None and outside_home():
        memory = outside_home()
        print('the temporary folder is inside your home folder: the tests make their projects under /tmp', flush=True)
    scratch = tempfile.mkdtemp(
        prefix='fast-tmp-', dir=memory
    )  # every process makes its temporary folders here: none may stay
    os.chmod(scratch, 0o755)
    workers = max(1, min(cores + 2, 8))  # a test mostly waits for git, so more processes than cores
    with ThreadPoolExecutor(max_workers=workers) as pool:
        through = linked(scratch) if '--linked-tmp' in argv else scratch
        for name, got, seconds in pool.map(lambda n: in_a_process(n, argv, through), order):
            ran += got['ran']
            took[name] = seconds
            if got['failed']:
                failed += [(i, name) for i in got['failed']]
                print('--- %s failed (%.0fs) ---\n%s' % (name, seconds, got['report']))
    print('work: %.0f seconds of process time over %d files' % (sum(took.values()), len(took)))
    print('slowest files: ' + ', '.join('%s %.0fs' % (n, s) for n, s in sorted(took.items(), key=lambda x: -x[1])[:10]))
    left = sorted('%s/%s' % (d, f) for d in os.listdir(scratch) for f in os.listdir(os.path.join(scratch, d)))
    shutil.rmtree(scratch, ignore_errors=True)
    if through != scratch:
        os.unlink(through)
    print('temporary folders left behind: %d%s' % (len(left), (' (%s ...)' % ', '.join(left[:3])) if left else ''))
    failed += [('a test or the product left a temporary folder behind: %s' % x, 'tmp') for x in left[:1]]
    from test_ceilings import main_contributing

    checks = [
        change_notes(),
        ceilings_line(main_contributing()),
        signing_line(),
        config_line(config_before, kit_config()),
    ]
    checks += lint(elsewhere='--lint-in-root-pass' in argv)
    for line, refused in checks:
        print(line)
        failed += [(line, 'gate')] if refused else []
    if failed:
        print('failing tests (test, file):')
        for test, name in failed:
            print('  %s  [%s]' % (test, name))
    LAST.update(ran=ran, took=took, failed=failed, seconds=time.monotonic() - began, checks=checks)
    print(
        closing_line(
            ran,
            time.monotonic() - began,
            cores,
            failed,
            checks,
            ('the full set' if '--all' in argv else 'the fast set')
            + (' with every socket refused' if '--no-sockets' in argv else ''),
        )
    )
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
