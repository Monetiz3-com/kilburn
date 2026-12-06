"""What the kit wrote down of what it did, in the clone's own git folder (never tracked, never copied): the files it
wrote (as a digest of their bytes), the lines it added to the clone's own `info/exclude`, and its outward acts (a
branch's protection). `fresh uninstall` removes a file only when its bytes are exactly what is written here, or
exactly what the kit would write now."""

import hashlib
import json
from pathlib import Path

from hostos import textio

from sfk.common import run

MADE = 'kit-made.json'


def made_file(root):
    r = run(['git', 'rev-parse', '--git-path', MADE], cwd=str(root))
    return Path(root) / r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def made_record(root):
    """What the kit wrote down ({} when nothing, or a file that is not that)."""
    path = made_file(root)
    return made_record_at(path) if path else {}


def made_record_at(path):
    """The record in this file ({} when it is not there or not a record)."""
    try:
        got = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def note_made(root, key, value):
    """The kit's own record that it did `key` (`protect --apply` says it set a branch's protection, and when)."""
    if root and (path := made_file(root)):
        from setupguard import guard  # at the call: a set-up's run takes this record back when it is refused

        text = json.dumps(dict(made_record(root), **{key: value}))
        if guard.NOW and guard.NOW[-1].what == 'set-up':
            guard.write(path, text, yes=True)
        else:
            textio.write_text(path, text)


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def note_files(root, written):
    """Record the digest of each file the kit wrote: `written` is [(path, the bytes or text it wrote)]."""
    if not root:
        return
    got = dict(made_record(root).get('files') or {})
    for path, text in written:
        got[str(Path(path).resolve().relative_to(Path(root).resolve()))] = digest(text)
    note_made(root, 'files', got)


def written(write, root, path, text, **kw):
    """`write(path, text)`, and the digest of what was written in the kit's record."""
    write(path, text, **kw)
    note_files(root, [(path, text)])


def excluded(write, root, path, line):
    """Append `line` to the file at `path` through `write`, and record that the kit added it."""
    write(path, (Path(path).read_text(encoding='utf-8') if Path(path).exists() else '') + line + '\n')
    note_exclude(root, [line])


def note_exclude(root, lines):
    """Record the lines the kit added to the clone's own `info/exclude` (only those that were not there)."""
    if root and lines:
        note_made(root, 'exclude', sorted(set(made_record(root).get('exclude') or []) | set(lines)))
