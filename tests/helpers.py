import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ID = {
    'GIT_AUTHOR_NAME': 'Kit Test',
    'GIT_AUTHOR_EMAIL': 'kit@users.noreply.github.com',
    'GIT_COMMITTER_NAME': 'Kit Test',
    'GIT_COMMITTER_EMAIL': 'kit@users.noreply.github.com',
}


SOCKETS_CAUSE = 'sockets are not allowed here'
_sockets = []


def sockets_allowed():
    """Whether this process may make and bind a socket (a sandbox can forbid it). Asked once, cheaply: a unix socket
    bound in a folder of its own, and a TCP one on the loopback."""
    if not _sockets:
        import socket

        ok = True
        try:
            with tempfile.TemporaryDirectory() as folder:
                with contextlib.closing(socket.socket(socket.AF_UNIX)) as s:
                    bind_unix(s, os.path.join(folder, 's'))
            with contextlib.closing(socket.socket()) as s:
                s.bind(('127.0.0.1', 0))
        except (OSError, PermissionError):
            ok = False
        _sockets.append(ok)
    return _sockets[0]


def needs_sockets(item):
    """A decorator for a test (or a class) that opens or binds a socket: skipped, with the cause, where none may be."""
    return unittest.skipUnless(sockets_allowed(), SOCKETS_CAUSE)(item)


def bind_unix(sock, path):
    """Bind a unix socket at `path` by its short name from inside its folder: the limit on a socket's path (104 on a
    Mac, 108 on Linux) counts what is given to bind, and a temporary folder under a long path would pass it."""
    path = os.path.abspath(str(path))
    here = os.getcwd()
    os.chdir(os.path.dirname(path))
    try:
        sock.bind(os.path.basename(path))
    finally:
        os.chdir(here)


def precheck_online(*args):
    """The argv of `factory precheck` with the answer of the network given as yes: a test of the command never needs the
    network, or a sandbox that cuts it, to say what it says."""
    scripts = Path(__file__).resolve().parent.parent / 'scripts'
    code = (
        'import sys; sys.path.insert(0, %r); from chatstart import precheck; precheck.reach = lambda: True; '
        'import factory; sys.exit(factory.main(["precheck"] + sys.argv[1:]))' % str(scripts)
    )
    return [sys.executable, '-B', '-c', code, *args]


def sh(*cmd, cwd=None):
    """Run a command and return its output. A failure says what the command printed on stderr: without it a git
    command that fails under load (a lock, a ref) shows as a bare exit status and leaves nothing to diagnose."""
    env = dict(os.environ, **ID)
    r = subprocess.run(list(cmd), cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise subprocess.CalledProcessError(r.returncode, list(cmd), r.stdout, r.stderr) from RuntimeError(
            '%s failed (exit %d): %s' % (' '.join(cmd[:4]), r.returncode, (r.stderr or r.stdout).strip()[-400:])
        )
    return r.stdout.strip()


def need_openssl():
    """The signing tests use the real `openssl`: a stand-in for the tool that makes and checks a signature would prove
    nothing. Where it is not installed they are skipped, said, and the fast set's last line says so in capitals."""
    if not shutil.which('openssl'):
        raise unittest.SkipTest('openssl is not installed: the signing tests did not run')


@contextlib.contextmanager
def missing_python_module(module='pytest'):
    """A `python3` that has not got `module`, first on the path, the way a computer without it answers (the
    interpreter's own line, recorded in runner_outputs.MISSING_RUNNER): the stand-in of every test process is behind
    it."""
    folder = tempfile.mkdtemp(prefix='nomodule-')
    py = Path(folder) / 'python3'
    py.write_text(
        '#!/bin/sh\nif [ "$1" = "-m" ] && [ "$2" = "%s" ]; then echo "%s/python3: No module named %s" >&2; exit 1; fi\n'
        'exec "%s" "$@"\n' % (module, folder, module, sys.executable)
    )
    py.chmod(0o755)
    old = os.environ['PATH']
    os.environ['PATH'] = folder + os.pathsep + old
    try:
        yield
    finally:
        os.environ['PATH'] = old
        shutil.rmtree(folder, ignore_errors=True)


_TEMPLATE = []  # the one project every call starts from, made once per process


def _template():
    if not _TEMPLATE:
        tmp = Path(tempfile.mkdtemp())
        origin, root = tmp / 'origin.git', tmp / 'project'
        sh('git', 'init', '-q', '--bare', '-b', 'main', str(origin))
        sh('git', 'init', '-q', '-b', 'main', str(root))
        sh('git', '-C', str(root), 'remote', 'add', 'origin', str(origin))
        for repo in (origin, root):  # no maintenance in the background: a newer git starts it detached after a push,
            sh('git', '-C', str(repo), 'config', 'maintenance.auto', 'false')  # and its lock file, made and removed
            sh('git', '-C', str(repo), 'config', 'gc.auto', '0')  # while the template is copied, failed the copy
        (root / 'app.py').write_text('x = 1\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'start')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        _TEMPLATE.append(tmp)
    return _TEMPLATE[0]


ORIGINS = []


def repo_with_origin():
    """A project with one commit on main, pushed to a local bare origin: a copy of one made earlier, pointed at its own
    origin, which costs a copy and one command instead of seven."""
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(_template() / 'origin.git', tmp / 'origin.git', symlinks=True)
    shutil.copytree(_template() / 'project', tmp / 'project', symlinks=True)
    sh('git', '-C', str(tmp / 'project'), 'remote', 'set-url', 'origin', str(tmp / 'origin.git'))
    ORIGINS.append(str(tmp / 'origin.git'))  # the fake GitHub says what the newest origin holds
    return tmp, tmp / 'project'


def confirmed(root):
    """The owner's yes to the address of `origin`, where the owner's key exists (as set-up's yes writes it)."""
    from freshstart import older

    from sfk import approvals

    store = older.default_store(root)
    if approvals.key_file(store).is_file():
        older.confirm(root, store)


def trusted(root, body):
    """A settings body as set-up writes it, stamped, and published as the origin's default branch holds it: the one way
    a settings file counts as the kit's own on a fresh clone. The body is returned."""
    from freshstart import older

    body = older.sign(root, dict(body))
    path = Path(root) / '.factory' / 'config.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(body))
    if 'origin' not in sh('git', '-C', str(root), 'remote').split():
        bare = Path(tempfile.mkdtemp()) / 'origin.git'
        sh('git', 'init', '-q', '--bare', '-b', 'main', str(bare))
        sh('git', '-C', str(root), 'remote', 'add', 'origin', str(bare))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-qm', 'settings')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'HEAD:main')
    sh('git', '-C', str(root), 'fetch', '-q', 'origin')
    confirmed(root)
    return body


def fake_bin(tmp, name, script):
    b = Path(tmp) / 'bin'
    b.mkdir(exist_ok=True)
    p = b / name
    p.write_text('#!/bin/sh\n' + script)
    p.chmod(0o755)
    return str(b)


def pass_limit(fn, limit, what):
    """`fn` (a loop's sleep, or anything called once per pass) that fails the test with a message after `limit` calls,
    so a loop that stopped ending fails the suite instead of hanging it."""
    count = [0]

    def limited(*a, **k):
        count[0] += 1
        if count[0] > limit:
            raise AssertionError('%s: more than %d passes and it has not stopped' % (what, limit))
        return fn(*a, **k)

    return limited


@contextlib.contextmanager
def backstop(seconds, what):
    """A hang is a failure, a speed is not: the block fails with a message after `seconds` of wall clock, a bound so
    wide (tens of seconds, where the right answer takes hundredths and the wrong one minutes) that no load on the
    machine can reach it. Main thread only."""
    import signal

    def stop(*_):
        raise AssertionError('%s: not done after %d seconds' % (what, seconds))

    before = signal.signal(signal.SIGALRM, stop)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)


def calls_made(fn, *args):
    """How many calls, Python and C, `fn(*args)` makes: a count of work that no other process can change, as it changes
    a wall clock, and the process's own CPU time too (shared cores slow that as well). Sees what Python loops do, not
    what one C call (a regular expression) does inside."""
    count = [0]

    def profile(frame, event, arg):
        count[0] += event in ('call', 'c_call')

    sys.setprofile(profile)
    try:
        fn(*args)
    finally:
        sys.setprofile(None)
    return count[0]


# `setsid sleep 30` for a shell line, in a form a Mac has too (it has no `setsid` command): starts the command in a
# session of its own, so it leaves the process group of whatever started it
SETSID = "%s -c 'import os, sys; os.setsid(); os.execvp(sys.argv[1], sys.argv[1:])'" % shlex.quote(sys.executable)


JVM_TOOLS = ('java', 'javac', 'mvn', 'gradle', 'sbt', 'kotlinc', 'scala')  # every one of them needs a Java that runs


def works(name, path=None):
    """True when the program is installed and runs. `java` and `javac` on a Mac are always there (a stub that says no
    Java is installed and exits 1 until one is), so a JVM program is installed only when `java -version` succeeds
    (asked for at most 20 seconds, with the same `path`): presence alone is not "installed"."""
    import shutil

    found = shutil.which(name, path=path)
    if found and name in JVM_TOOLS:
        java = shutil.which('java', path=path)
        try:
            env = dict(os.environ, PATH=path) if path else None
            return (
                bool(java)
                and subprocess.run([java, '-version'], capture_output=True, timeout=20, env=env).returncode == 0
            )
        except (OSError, subprocess.SubprocessError):
            return False
    return bool(found)


def shown_on_page(root, item, version, values=('approve',)):
    """Write the page's own list so it shows `item` waiting at `version`: what `approve-local` checks against."""
    import json

    page = Path(root) / '.factory' / 'page.json'
    page.parent.mkdir(parents=True, exist_ok=True)
    rows = json.loads(page.read_text()).get('waiting', []) if page.is_file() else []
    page.write_text(json.dumps({'waiting': rows + [{'item': item, 'version': version, 'values': list(values)}]}))


def no_fetch(case):
    """For a test whose project has an origin that is only a name (no network, no refs): what deploys is read from the
    checkout, as a project with no origin is."""
    from unittest import mock

    from freshstart import signscan

    patch = mock.patch.object(signscan, 'tree', lambda root, new=False: ('', []))
    patch.start()
    case.addCleanup(patch.stop)


def not_a_mac(case):
    """For a test of what doctor or the page says where a tool's sign-in is a file: on a Mac it is in the Keychain, and
    the kit says other words there (`precheck.keychain_says`, which has tests of its own), so the platform is set."""
    from unittest import mock

    patch = mock.patch.object(sys, 'platform', 'linux')
    patch.start()
    case.addCleanup(patch.stop)


def dictated_first_line(text):
    """The first line of a review a prompt dictates (`-f body="<line>\\n<why>"`), exactly as the prompt gives it."""
    return re.search(r'-f event=APPROVE -f body="(.*?)\\n<why>"', text).group(1)


def folds_case():
    """True where the temporary folder's disk keeps one of two names that differ only by letter case (a Mac's or a
    Windows disk by default): a test that must write both names cannot run there, and says so instead of failing."""
    folder = Path(tempfile.mkdtemp())
    try:
        (folder / 'Aa').write_text('')
        return (folder / 'aA').exists()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


FOLDS_CASE = 'this disk keeps one of two names that differ only by letter case, and the test must write both'


def posix_only(reason):
    """Skip a test on Windows, saying why (a skip for a Windows reason is never by name: it carries this mark, so the
    Windows run counts it and shows it)."""
    return unittest.skipIf(sys.platform == 'win32', 'posix only: ' + reason)


def windows_only(reason):
    """Skip a test anywhere but Windows (it runs a real Windows call), saying why."""
    return unittest.skipIf(sys.platform != 'win32', 'windows only: ' + reason)
