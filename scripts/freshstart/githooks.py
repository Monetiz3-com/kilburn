"""The project's own git hooks, listed in plain words and offered as checks; the owner's yes decides."""

import os
import re
import shlex
from pathlib import Path

SAYS = (
    "These stop a commit on your computer; the kit's agents commit with the kit's own hook, so they do not run for "
    'them:'
)


def find(root):
    """[path relative to the project] of each hook file git runs, in the folders `older.hook_dirs` names (the common git
    folder's hooks, a hooks path read from the configuration files, `.githooks`, `.husky`): not a sample, and `live`."""
    from . import older

    top = Path(root).resolve()
    files = [
        p
        for d in older.hook_dirs(top)
        if d.is_dir()
        for p in sorted(d.iterdir())
        if not p.name.endswith('.sample') and older.live(p)
    ]
    return [os.path.relpath(str(p), str(top)) for p in dict.fromkeys(files)]


OUTSIDE = (
    'Your own git settings name a hooks folder outside this project (core.hooksPath); this listing does not read it, '
    'so hooks that run from there are not listed (files it includes are read one level deep).'
)


def odd(name):
    """True for a name with a control character: such a name is listed escaped and never offered as a command."""
    return any(ord(c) < 32 or ord(c) == 127 for c in name)


def named_outside():
    """True when the owner's own git settings (read as files: the kit's git ignores them) name a hooks folder."""
    home = Path.home()
    where = [home / '.gitconfig', Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config') / 'git' / 'config']
    for f in where + [Path('/etc/gitconfig')]:
        try:
            text = f.read_text(errors='replace', encoding='utf-8')
            if re.search(r'(?im)^\s*hookspath\s*=', text):
                return True
            for inc in re.findall(r'(?im)^\s*path\s*=\s*(\S.*?)\s*$', text):  # one level of included files
                if re.search(
                    r'(?im)^\s*hookspath\s*=',
                    (f.parent / Path(inc).expanduser()).read_text(errors='replace', encoding='utf-8'),
                ):
                    return True
        except OSError:
            continue
    return False


def lines(found, root=''):
    """The listing, or [] when the project has none; one more sentence when git settings outside the project may name
    a hooks folder this does not read, and one for a name that is not offered."""
    out = [SAYS] + ['  %s' % ascii(x)[1:-1] for x in found] if found else []
    if any(odd(x) for x in found):
        out.append('A name above holds a control character: it is not offered as a check.')
    if root and named_outside():
        out.append(OUTSIDE)
    return out


def commands(found):
    """The hooks as check commands, each name quoted for the shell, each run with no arguments."""
    return ['sh %s' % shlex.quote(x) for x in found if not odd(x)]
