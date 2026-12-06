"""freshstart.sparse: which files of a very large project an agent's work area holds, as the lines of its sparse list.

The plan checker reads only the plan's files. Another agent works in the whole project unless it would not fit
(`agent_area` "auto") or the owner chose "sparse"; its part is the files at the root, those in the folders above each
declared path (the build and test configuration), the paths, the plan, and for a review the files the change touches. A
task that needs everything says `full_area`. Nothing here writes a file; `hiding.make` does, after the disk is asked."""

import posixpath
import re
import shlex
import shutil
import sys
from pathlib import Path

from hostos import textio

from . import hiding

ALWAYS = ('/README.md', '/docs/plan/', '/docs/program/', '/docs/tasks/', '/tests/acceptance/')
SAID = (
    "This project is large, so an agent works in a part of it: the task's own paths, the files at the root and in the "
    'folders above them, and the plan. (`agent_area` "full" in the settings, or `full_area` in a task, gives the whole '
    'project; about %d MB are free.)'
)


def regex(line):
    """The expression for one include line: `*` and `?` as a work-area list reads them, `\\x` as the letter x, a folder
    (a trailing `/`) or a name by itself with all it holds."""
    word = r'\\(.)|(\*)|(\?)|(.)'
    out = re.sub(
        word,
        lambda m: re.escape(m[1]) if m[1] else '[^/]*' if m[2] else '[^/]' if m[3] else re.escape(m[4]),
        line.lstrip('/'),
        flags=re.S,
    )
    return re.compile('^' + out.rstrip('/') + '(/.*)?$')


def covered(lines, names):
    """The names of `names` that the include `lines` hold."""
    rules = [regex(x) for x in lines]
    return [n for n in names if any(r.match(n) for r in rules)]


def lines_for(names, paths, changed=(), skip=lambda n: False):
    """The include lines for a task's declared `paths` over the project's tracked `names`, or None when a path has no
    folder of its own to name (`**`, `*.py`: it is the whole project). A hidden file (`skip`) is never named: a line of
    its own would win over the hidden folder's. The files in the folders above a changed file come with it too."""
    inside, found = {''}, set(ALWAYS)
    for p in paths:
        segs = p.strip('/').split('/')
        lead = [s for s in segs[: next((i for i, s in enumerate(segs) if re.search(r'[*?\[]', s)), len(segs))]]
        if not lead:
            return None
        whole = '/'.join(lead)
        folder = len(lead) < len(segs) or any(n.startswith(whole + '/') for n in names)
        if not skip(whole) and not skip(whole + '/'):
            found.add(hiding.pattern(whole + '/' * folder)[1:])
        inside.update('/'.join(lead[:i]) for i in range(len(lead)))  # the folders above: their own files
    for n in changed:
        inside.update(posixpath.dirname(n).rsplit('/', i)[0] for i in range(posixpath.dirname(n).count('/') + 1))
    found.update(hiding.pattern(n)[1:] for n in [*names, *changed] if posixpath.dirname(n) in inside and not skip(n))
    found.update(hiding.pattern(n)[1:] for n in changed if not skip(n))
    return sorted(found)


def hidden_of(root, cfg, git):
    """A test for what the owner hid (a file, or a folder with all it holds), on main."""
    gone = hiding.files(root, cfg, 'refs/remotes/origin/' + cfg['main'], git)
    whole = tuple(getattr(gone, 'whole', ()))
    return lambda n: n in gone or n.startswith(whole)


def area(root, cfg, ref, git, role, paths, where, full=False, changed=(), say=None):
    """The include lines of an agent's work area, or None for the whole project (the list is then the usual `/*`).
    The plan checker always gets the plan's files alone."""
    from management import copyroom

    if role == 'plan_checker':
        from sfk import queue

        return queue.plan_files(cfg)
    mode = cfg.get('agent_area') or 'auto'
    if full or mode == 'full' or not paths:
        return None
    block = copyroom.block_of(where)
    if mode == 'auto' and not copyroom.too_big(root, cfg, ref, block, where):
        return None
    names = list(copyroom.sizes_of(root, ref, block))
    lines = lines_for(names, paths, changed, hidden_of(root, cfg, git))
    if lines is not None:
        free = shutil.disk_usage(str(copyroom.nearest(where))).free // 2**20
        (say or (lambda x: print(x, file=sys.stderr)))(SAID % free)
    return lines


NOTE = '.factory/area/note.txt'
PART = (
    "This work area is a part of the project, because the project is very large: your task's own paths, the files at "
    'the root and in the folders above them, and the plan. A file the project has that is not here is on main, not '
    'lost. If the task needs more of it, say so in your answer: its manifest takes `full_area`.'
)


def note(path, include):
    """Writes the line a part area carries (an ignored file of its own `.factory`), or removes it for the whole."""
    f = Path(path) / NOTE
    if include is None:
        f.unlink(missing_ok=True)
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(
        f,
        PART
        + (
            "\nThis one is the plan checker's: the plan's files alone."
            if '/docs/plan/' in include and '/README.md' in include and len(include) < 7
            else ''
        )
        + '\n',
    )
    textio.write_text(
        (f.parent / '.gitignore'), '*\n'
    )  # ignores itself and the note: no git setting of the project is touched


def missing(call, worktree):
    """The line of a part area when a call reads or runs a path the project tracks that this area does not hold ('' for
    any other call, and for an area that is the whole project)."""
    from sfk.common import run

    note_file = Path(worktree or '/nowhere') / NOTE
    tool = (call.get('tool_input') or {}) if isinstance(call, dict) else {}
    if not note_file.is_file():
        return ''
    words = [tool.get('file_path') or tool.get('path') or ''] + (
        shlex.split(tool.get('command'))[:40] if isinstance(tool.get('command'), str) else []
    )
    for w in words:
        target = Path(w) if w.startswith('/') else Path(worktree) / w
        if '/' in w or '.' in w:
            try:
                rel = target.resolve().relative_to(Path(worktree).resolve())
            except ValueError:
                continue
            if (
                not target.exists()
                and run(['git', '-C', str(worktree), 'ls-files', '--error-unmatch', '--', str(rel)]).returncode == 0
            ):
                return 'this file is on main but not in this work area (%s): %s' % (
                    rel,
                    note_file.read_text(encoding='utf-8').strip(),
                )
    return ''
