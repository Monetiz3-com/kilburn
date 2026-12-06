"""Run the project's own formatter over a file the factory writes, so the project's checks do not turn red on it. It
helps write; it decides nothing."""

import json
import shlex
import time
from pathlib import Path

from chatstart import filesafe

from sfk.common import run, shell_argv


def format_files(root, cmd, paths):
    """Run the project's formatter over `paths` (absolute); '' when it ran clean or none is set, else why it did not."""
    if not cmd or not paths:
        return ''
    if isinstance(cmd, list):  # written as words: a word that is `{files}` becomes the files, else they come last
        names = [str(p) for p in paths]
        words = [x for w in cmd for x in (names if w == '{files}' else [str(w).replace('{files}', ' '.join(names))])]
        argv = shell_argv(words if any('{files}' in str(w) for w in cmd) else words + names)
    else:
        files = ' '.join(shlex.quote(str(p)) for p in paths)
        argv = shell_argv(cmd.replace('{files}', files) if '{files}' in cmd else '%s %s' % (cmd, files))
    r = run(argv, cwd=str(root), timeout=300)
    return '' if r.returncode == 0 else ((r.stderr or r.stdout).strip().splitlines() or ['it failed'])[-1][:200]


TOLD = {}  # (what, file) -> when it was last said
HOUR = 3600  # a formatter that keeps failing on a file is said again after this many seconds, not at every write


def clock():
    """The time now, in seconds: the one place this module reads it (a test puts its own here)."""
    return time.time()


def say_once(out, what, path):
    """Say `what` about `path` through `out` (print when none) the first time, and not again within the hour: a run of a
    command (set-up, the demo) hears it once, a runner that stays up for days hears it again each hour while the
    formatter keeps failing."""
    key, now = (what, str(path)), clock()
    if key not in TOLD or now - TOLD[key] >= HOUR:
        TOLD[key] = now
        (out or print)(what % Path(path).name)


PY = ('.py', '.pyi')
FORMATS = {  # the formatters the kit knows, and the kinds of file each is for: a Python formatter never sees JSON
    'ruff': PY,
    'black': PY,
    'isort': PY,
    'biome': ('.js', '.jsx', '.ts', '.tsx', '.json', '.jsonc', '.css'),
}


def formatter_is_for(cmd, path):
    """False when `cmd` is a formatter the kit knows and `path` is not a kind of file it is for. A command the kit does
    not know is given every kind (what it leaves unreadable is put back by `format_file`)."""
    words = cmd if isinstance(cmd, list) else str(cmd).split()
    kinds = next((FORMATS[Path(str(w)).name] for w in words[:3] if Path(str(w)).name in FORMATS), None)
    return kinds is None or Path(path).suffix in kinds


def format_file(root, cmd, path, text=None, keep=True, out=None):
    """The one place a file the factory wrote goes through the project's formatter (`format_cmd`), so the project's own
    checks do not turn red on it. With `text` the file is written first; the formatted text is returned; with
    `keep=False` the file is put back as it was. A formatter that fails on the file never stops the kit: the file
    stays as written, and one line says so (the project's own format check, if it minds, says so in the gate). A
    formatter is given only the kinds of file it is for, and a JSON file that no longer reads after it is put back."""
    path = Path(path)
    filesafe.check(root, path)  # a link, or a file with a second name, is not written nor given to the formatter
    old = path.read_text(encoding='utf-8') if path.is_file() else None
    text is None or filesafe.put(root, path, text)
    before = text if text is not None else old
    try:
        if not formatter_is_for(cmd, path):
            return path.read_text(encoding='utf-8')
        if format_files(root, cmd, [path]):
            say_once(out, 'the formatter did not handle %s; it was written as it is', path)
        if path.suffix == '.json' and before:
            try:
                json.loads(path.read_text(encoding='utf-8'))
            except ValueError:  # a formatter that leaves JSON unreadable is not used on it: it is put back as written
                filesafe.put(root, path, before)
                say_once(out, 'the formatter was not used on %s: it left the file unreadable', path)
        return path.read_text(encoding='utf-8')
    finally:
        keep or (path.unlink(missing_ok=True) if old is None else filesafe.put(root, path, old))
