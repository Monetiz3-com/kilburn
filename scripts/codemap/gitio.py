"""Everything the map reads comes from git's own objects, never from the working tree: the file list and each file's
size and content id from one `git ls-tree`, the content of many files from ONE `git cat-file --batch` process. Nothing
from the project is run; git is the only program started, with no terminal and no prompt."""

import subprocess

from sfk import setupstops
from sfk.common import safe_git

from . import MapError

MAIN = 'main'  # the project's main branch: set once by the command line from the kit's settings
ENV = dict(safe_git(['git'])[1], GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', LC_ALL='C')


def command(root, *args):
    """(argv, env) of one git of the map reader: the kit's one way to start git (`sfk.common.safe_git`)."""
    return safe_git(['git', '-C', str(root)] + list(args), ENV)


def start(root, *args, **kw):
    argv, env = command(root, *args)
    return subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, **kw)


def run(root, *args):
    argv, env = command(root, *args)
    r = subprocess.run(argv, capture_output=True, env=env, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise MapError('git %s failed: %s' % (args[0], r.stderr.decode(errors='replace').strip()[:200]))
    return r.stdout.decode('utf-8', 'replace')


def resolve(root, rev=None):
    """(the full commit, the name that gave it): `rev` if given, else origin/main, else main, else HEAD."""
    for name in [rev] if rev else ['refs/remotes/origin/' + MAIN, 'refs/heads/' + MAIN, 'HEAD']:
        argv, env = command(root, 'rev-parse', '--verify', '-q', name + '^{commit}')
        r = subprocess.run(argv, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        if r.returncode == 0 and len(r.stdout.strip()) == 40:
            return r.stdout.strip(), name
    if said := setupstops.not_a_project(root):
        raise MapError(said)
    raise MapError(
        'there is no commit to read%s (is this a git repository with a first commit?)' % (' for ' + rev if rev else '')
    )


def commit_of(root, rev=None):
    """The full commit for `rev`; without one: origin/main, else main, else HEAD. Never a name that is not a commit."""
    return resolve(root, rev)[0]


def which(name, rev=None):
    """In plain words, why the commit that `name` gave is the one mapped (`rev`: the one the person named, if any)."""
    if rev:
        return 'the commit you named'
    if name == 'HEAD':
        return 'the commit this copy has checked out (it has no %s)' % MAIN
    if name.startswith('refs/remotes/'):
        return 'the head of %s as this copy last fetched it' % MAIN
    return 'the head of the local branch %s (this copy has no fetched %s)' % (MAIN, MAIN)


def tree(root, commit):
    """Yield (mode, kind, blob, size, path) for every entry of the commit, streamed, never held whole."""
    with start(root, 'ls-tree', '-r', '-l', '-z', '--full-tree', commit) as p:
        rest = b''
        while True:
            chunk = p.stdout.read(1 << 20)
            rest += chunk
            *whole, rest = rest.split(b'\0')
            for item in whole:
                head, _, path = item.partition(b'\t')
                mode, kind, blob, size = head.split()
                yield (
                    mode.decode(),
                    kind.decode(),
                    blob.decode(),
                    (int(size) if size != b'-' else 0),
                    path.decode('utf-8', 'surrogateescape'),
                )
            if not chunk:
                break
        if p.wait() != 0:
            raise MapError('git could not list the files of commit %s' % commit[:12])


class Blobs:
    """One `git cat-file --batch` process for many objects: ask for one id, read its answer, ask the next."""

    def __init__(self, root):
        argv, env = command(root, 'cat-file', '--batch')
        self.p = subprocess.Popen(
            argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env
        )

    def read(self, blob):
        self.p.stdin.write(blob.encode() + b'\n')
        self.p.stdin.flush()
        head = self.p.stdout.readline().split()
        if len(head) != 3:
            return None  # missing object
        data = self.p.stdout.read(int(head[2]))
        self.p.stdout.read(1)
        return data

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.p.kill()
        self.p.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
