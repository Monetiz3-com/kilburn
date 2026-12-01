"""The cache: one record per file content (git's content id plus the language), so a file that did not change is never
read again. A small database file in the factory's own ignored folder; throw it away and the next build is slower."""

import fcntl
import os
import shutil
import sqlite3
import subprocess
import sys

from . import MapError, gitio

READER = '5'  # bumped whenever a reader changes what it records: every old record is then unused
PYTHON = '%d.%d' % sys.version_info[:2]  # the parser of another Python minor may accept other files: part of the key


def esc(name):
    """A file name as one safe token for a line of text: a new line, a tab, a backslash or bytes that are not text
    (kept as lone surrogates) are written as escapes, so any name git allows survives a round trip."""
    return name.encode('unicode_escape').decode('ascii')


def unesc(token):
    return token.encode('ascii').decode('unicode_escape')


def checkout(root):
    """The project's main checkout: for a linked worktree (the plan check and the queue run in those) the folder that
    holds the real `.git`, so every worktree shares one map and one cache instead of each building its own."""
    root = os.path.realpath(str(root))
    argv, env = gitio.command(root, 'rev-parse', '--git-common-dir')
    r = subprocess.run(argv, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
    common = os.path.realpath(os.path.join(root, r.stdout.strip())) if r.returncode == 0 and r.stdout.strip() else ''
    return os.path.dirname(common) if os.path.basename(common) == '.git' else root


STATE = '.factory/state'  # what is built from the code and can be built again


def folder(root):
    """`<main checkout>/.factory/state/map`, made if missing, and never a path that leaves the project (a link)."""
    base = checkout(root)
    path = os.path.join(base, STATE, 'map')
    if os.path.commonpath([base, os.path.realpath(path)]) != base:  # checked before anything is made
        raise MapError('the map folder leads out of the project through a link; nothing was written')
    argv, env = gitio.command(base, 'ls-files', '--', '.factory/state')
    tracked = subprocess.run(argv, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
    if tracked.stdout.strip():  # a project that commits its own cache would feed the map what it likes
        raise MapError('git tracks files in .factory/state of this project; the map will not read or write there')
    os.makedirs(path, exist_ok=True)
    mine = os.path.join(path, '.gitignore')
    if not os.path.exists(mine):  # the folder ignores itself: it never shows as a change in a project not set up
        with open(mine, 'w') as f:
            f.write('*\n')
    return path


class Cache:
    def __init__(self, where):
        self.path = os.path.join(where, 'cache.sqlite3')
        try:
            self.db = self._open()
        except sqlite3.DatabaseError:  # a damaged cache is only a cache
            for name in os.listdir(where):
                if name.startswith('cache.sqlite3'):
                    os.remove(os.path.join(where, name))
            self.db = self._open()

    def _open(self):
        db = sqlite3.connect(self.path, timeout=60)
        try:
            db.execute('PRAGMA synchronous=OFF')
            db.execute('CREATE TABLE IF NOT EXISTS r (k TEXT PRIMARY KEY, v TEXT)')
            db.execute('SELECT v FROM r LIMIT 1').fetchall()
        except sqlite3.DatabaseError:
            db.close()
            raise
        return db

    def get(self, key):
        row = self.db.execute('SELECT v FROM r WHERE k=?', (key,)).fetchone()
        return row[0] if row else None

    def put(self, pairs):
        self.db.executemany('INSERT OR REPLACE INTO r VALUES (?,?)', pairs)
        self.db.commit()

    def trim(self, live, prefix):
        """Forget the rows that start with `prefix` and that `live` does not name, once there are far more of them than
        live ones. Only that kind of row: a file's record is not forgotten because a commit's list is not in the set."""
        have = self.db.execute('SELECT COUNT(*) FROM r WHERE k >= ? AND k < ?', (prefix, prefix + '\uffff')).fetchone()[
            0
        ]
        if have > 3 * len(live) + 1000:
            keys = [
                k for (k,) in self.db.execute('SELECT k FROM r WHERE k >= ? AND k < ?', (prefix, prefix + '\uffff'))
            ]
            self.db.executemany('DELETE FROM r WHERE k=?', [(k,) for k in keys if k not in live])
            self.db.commit()

    def close(self):
        self.db.close()


def prune_builds(where, keep_name, keep=3):
    """Keep this build and the newest others, at most `keep` in all."""
    dirs = [d for d in os.listdir(where) if os.path.isdir(os.path.join(where, d)) and len(d) == 12]
    dirs.sort(key=lambda d: (os.path.getmtime(os.path.join(where, d)), d), reverse=True)
    for d in [x for x in dirs if x != keep_name][keep - 1 :]:
        shutil.rmtree(os.path.join(where, d), ignore_errors=True)


def hold(tmp):
    """Mark a build folder as live: a lock on a file beside it that the operating system drops when the build ends, by
    any means (a kill included). Returns what to keep open until then."""
    f = open(tmp + '.lock', 'w')
    fcntl.flock(f, fcntl.LOCK_EX)
    return f


def prune_stale(where):
    """Remove the `.tmp-*` build folders no live build holds: a build killed by SIGKILL or a time limit leaves one."""
    for d in os.listdir(where):
        path = os.path.join(where, d)
        if not d.startswith('.tmp-') or d.endswith('.lock') or not os.path.isdir(path):
            continue
        try:
            with open(path + '.lock', 'w') as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)  # held by a live build: this fails
                shutil.rmtree(path, ignore_errors=True)
                os.remove(path + '.lock')
        except OSError:
            continue
