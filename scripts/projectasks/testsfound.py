"""What set-up reads of a project's tests beyond its root build file: the test tools of a workspace's members, the
package manager a lock file shows, and the tests the kit found that no gate runs (said in one sentence, never in
silence). It reads and words; what a gate runs is decided in the core."""

import json
import re
from itertools import islice
from pathlib import Path

from readers import buildtools

from sfk.common import run

MEMBERS = 2000  # the most entries one workspace pattern is read for, and the most members read
LOCKS = (('pnpm-lock.yaml', 'pnpm'), ('yarn.lock', 'yarn'), ('bun.lockb', 'bun'), ('bun.lock', 'bun'))
PYTHON_TEST = re.compile(r'(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$')
SAID = (
    'I found %d Python test file%s under %d folder%s (%s) and no command that runs %s: no gate covers %s until a '
    'command is named (set-up asks for it, and an engineer knows it).'
)


def folders(folder, patterns):
    """The folders under `folder` that workspace `patterns` name, as paths from it. A pattern that is absolute, climbs
    out with `..`, is empty or that a glob refuses is passed over, and at most MEMBERS entries of one pattern are looked
    at (a `**` on a large tree is cut there); a link that leads out of the folder is not followed."""
    here, out = Path(folder).resolve(), set()
    for pattern in patterns:
        if not pattern.strip('/') or pattern.startswith('/') or '..' in pattern.split('/'):
            continue
        try:
            for p in islice(Path(folder).glob(pattern.rstrip('/')), MEMBERS):
                if p.is_dir() and p.resolve().is_relative_to(here):
                    out.add(p.relative_to(folder).as_posix())
        except (ValueError, NotImplementedError, OSError):
            continue
    return out


def member_tools(folder):
    """The dependencies and test commands named in the package.json of each member of the workspace in `folder`, as
    one text: a workspace's root often names no test tool of its own."""
    out = []
    for member in sorted(buildtools.module_dirs(folder))[:MEMBERS]:
        try:
            pkg = json.loads((Path(folder) / member / 'package.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        for key in ('dependencies', 'devDependencies'):
            out += list(pkg.get(key) or []) if isinstance(pkg, dict) and isinstance(pkg.get(key), dict) else []
        out.append(str((pkg.get('scripts') or {}).get('test', '')) if isinstance(pkg, dict) else '')
    return ' '.join(out)


def of(folder):
    """The program that runs the project's scripts: the one its package file names (`packageManager`), else the one
    whose lock file is there, else npm."""
    try:
        named = str(
            json.loads((Path(folder) / 'package.json').read_text(encoding='utf-8')).get('packageManager') or ''
        ).split('@')[0]
    except (OSError, ValueError, AttributeError, RecursionError, MemoryError):
        named = ''
    return (
        named if named in {m for _, m in LOCKS} else next((m for k, m in LOCKS if (Path(folder) / k).is_file()), 'npm')
    )


def manager(folder, tool):
    """(the name, the test command) of an npm build: the package manager the lock file in `folder` shows (pnpm, yarn,
    else npm); any other build keeps its own."""
    if tool[0] != 'npm':
        return tool[0], tool[1]
    return of(folder), of(folder) + (' run test' if of(folder) == 'bun' else ' test')  # `bun test` is bun's own runner


def runs_python(gate):
    return 'python' in (gate.get('profile') or '') or bool(re.search(r'pytest|unittest|python', gate.get('cmd') or ''))


def unrun(root, gates):
    """The sentence for the Python test files in the project that no gate running Python covers, or ''."""
    listing = run(['git', '-C', str(root), 'ls-files', '-z']).stdout.split('\0')
    heads = [p.removesuffix('**').rstrip('/') for g in gates if runs_python(g) for p in g['paths']]
    left = [f for f in listing if PYTHON_TEST.search(f) and not any(h == '' or f.startswith(h + '/') for h in heads)]
    folders = sorted({f.split('/')[0] if '/' in f else '.' for f in left})
    if not left:
        return ''
    many = lambda n: '' if n == 1 else 's'  # noqa: E731
    shown = ', '.join(folders[:5]) + (' and %d more' % (len(folders) - 5) if len(folders) > 5 else '')
    it = 'it' if len(left) == 1 else 'them'
    return SAID % (len(left), many(len(left)), len(folders), many(len(folders)), shown, it, it)


def said(root, gates):
    """The sentences set-up says of what it found: the tests no gate runs, and the lock files."""
    return [x for x in (unrun(root, gates), *locks_said(root, gates)) if x]


def locks_said(root, gates):
    """One sentence for each gate whose folder holds lock files of two package managers (the first of `LOCKS` is used)
    and for each that holds a bun lock file (its test command is `bun run test`; its set-up command is not read)."""
    out = []
    for g in gates:
        where = g['paths'][0].removesuffix('**').rstrip('/') if g.get('paths') else ''
        d = Path(root) / where
        seen = list(dict.fromkeys(m for lock, m in LOCKS if (d / lock).is_file()))
        if len(seen) > 1:
            out.append(
                'I found lock files of two package managers (%s) in %s: I use %s: ask an engineer if that is wrong.'
                % (' and '.join(seen), 'the folder %s' % where if where else "the project's top folder", seen[0])
            )
        elif seen == ['bun']:
            out.append(
                'The %s gate uses bun (its lock file): the test command is `bun run test`, and its set-up command was '
                'not read from the lock file: ask an engineer to check it.' % g['name']
            )
    return out
