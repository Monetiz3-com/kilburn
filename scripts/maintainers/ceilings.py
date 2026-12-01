"""`factory ceilings`: the size ceilings as they must read after a release, for the kit's maintainers. It counts each
counted folder (the core, and every package beside it) at a commit, read from git's objects and never from the working
copy, rounds each count up to the next hundred (never above the ceiling that stands) and prints the decision lines of
CONTRIBUTING.md rule 5 as they must then read: one line for each, with no history of raises. `--write` puts that
block in CONTRIBUTING.md and names the commit the release commit follows in docs/program/FREEZE; `--check` fails when
the block is not what the command prints. A folder that holds more than its ceiling is named and nothing is written."""

import re
import subprocess
import textwrap
from pathlib import Path

from sfk.common import FactoryError, safe_git

DECISION = re.compile(r'^[ \t]*- (\w+): Ceiling (?:decided|raised): ([\d,]+) lines', re.M)
FREEZE = 'docs/program/FREEZE'
LINE = (
    '- {name}: Ceiling decided: {number:,} lines, by the maintainers, in the release that carried this work, '
    'because it held {held:,} when the work landed: the next hundred above.'
)


def _git(root, *args, data=None):
    argv, env = safe_git(['git', '-C', str(root)] + list(args))
    r = subprocess.run(argv, input=data, capture_output=True, check=False, env=env)
    if r.returncode:
        raise FactoryError('git %s failed: %s' % (args[0], r.stderr.decode(errors='replace').strip()[:200]))
    return r.stdout


def counts(root, ref='HEAD'):
    """{folder: lines} at `ref`: 'core' is scripts/factory.py and scripts/sfk/, every other folder under scripts/ that
    has an __init__.py is a package, every .py file counted line by line (a file in a sub-folder too)."""
    files = {}
    for row in _git(root, 'ls-tree', '-r', ref, '--', 'scripts').decode().splitlines():
        meta, _, path = row.partition('\t')
        if path.endswith('.py'):
            files[path] = meta.split()[2]
    packages = {p.split('/')[1] for p in files if p.count('/') == 2 and p.endswith('/__init__.py')}
    blobs = _git(root, 'cat-file', '--batch', data=''.join(sha + '\n' for sha in files.values()).encode())
    lines, at = {}, 0
    for path in files:
        head, _, _ = blobs[at:].partition(b'\n')
        size = int(head.split()[2])
        start = at + len(head) + 1
        lines[path] = len(blobs[start : start + size].decode(errors='replace').splitlines())
        at = start + size + 1
    out = {}
    for path, n in lines.items():
        top = path.split('/')[1]
        name = 'core' if path == 'scripts/factory.py' or top == 'sfk' else top if top in packages else None
        if name:
            out[name] = out.get(name, 0) + n
    return out


def up(n):
    """The next hundred (a count that is already a hundred stays as it is)."""
    return -(-n // 100) * 100


def stands(text):
    """{folder: the ceiling that stands} in a CONTRIBUTING.md: the last line stated for each (a raise follows)."""
    return {name: int(n.replace(',', '')) for name, n in DECISION.findall(text or '')}


def block(held, standing):
    """The decision lines as they must read, in the order core first and then by name: each number is the count
    rounded up, and never above the ceiling that stands."""
    out = []
    for name in sorted(held, key=lambda x: (x != 'core', x)):
        number = min(up(held[name]), standing.get(name, up(held[name])))
        line = LINE.format(name=name, number=number, held=held[name])
        out.append(textwrap.fill(line, width=120, initial_indent='   ', subsequent_indent='     '))
    return '\n'.join(out) + '\n'


def span(text):
    """(start, end) of the decision block in CONTRIBUTING.md: from the first decision line to the next rule."""
    first = DECISION.search(text)
    after = re.search(r'^\d+\. ', text[first.end() :], re.M) if first else None
    if not first or not after:
        raise FactoryError('CONTRIBUTING.md has no block of decision lines to replace')
    return first.start(), first.end() + after.start()


def run(root, ref='HEAD', write=False, check=False, out=print):
    """Prints the block for `ref` (or writes it, or checks it); returns 1 when something is wrong, else 0."""
    root = Path(root)
    path = root / 'CONTRIBUTING.md'
    text = path.read_text() if path.is_file() else ''
    held = counts(root, ref)
    over = sorted(n for n, m in held.items() if n in stands(text) and m > stands(text)[n])
    if over:
        out('NOT written: %s hold more than their ceiling: %s' % (len(over), ', '.join(over)))
        return 1
    wanted = block(held, stands(text))
    if not (write or check):
        out(wanted.rstrip('\n'))
        return 0
    start, end = span(text)
    if check:
        out('ceilings: %s' % ('the block is what the command prints' if text[start:end] == wanted else 'DIFFERS'))
        return 0 if text[start:end] == wanted else 1
    if _git(root, 'status', '--porcelain', '--', 'scripts').strip():
        out('NOT written: the code under scripts/ has changes that are not committed, and the count is of the commit')
        return 1
    path.write_text(text[:start] + wanted + text[end:])
    (root / FREEZE).parent.mkdir(parents=True, exist_ok=True)
    (root / FREEZE).write_text(_git(root, 'rev-parse', ref).decode().strip() + '\n')
    out('written: CONTRIBUTING.md and %s; commit both' % FREEZE)
    return 0
