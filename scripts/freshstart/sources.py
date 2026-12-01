"""freshstart.sources: the words of a command that name a place it READS from, other than a plain `cat` of a file: the
folder git is told to work in (`-C`, `--git-dir`, `--work-tree`), what `git clone` and `git archive --remote` copy
from, what `rsync` and `cp` copy, what `source` and `.` run, and what `readlink` follows. The guard (`sfk.hook`) judges
each word it returns as a read, the way it judges any other.

What it covers: those words, written as the command is. What it does not: a place named through a substitution, a
variable or a config file, a remote address (a path on another computer is the deny list's), and a program that reads
a place it was not told on its command line."""

import re

REMOTE = re.compile(r'^(?:[\w.-]+@)?[\w.-]+:(?!/)|://')  # `host:path` and `scheme://`: not a place on this computer
GIT_PLACE = ('-C', '--git-dir', '--work-tree')
TO_LAST = ('rsync', 'cp', 'scp')  # each word but the last is a source


def read_targets(name, args):
    """The words of `args` that name a place the command `name` reads from."""
    pos = [a for a in args if not a.startswith('-')]
    out = []
    if name == 'git':
        for i, a in enumerate(args):
            if a in GIT_PLACE and i + 1 < len(args):
                out.append(args[i + 1])
            elif a.startswith(('--git-dir=', '--work-tree=', '--remote=')):
                out.append(a.split('=', 1)[1])
        verbs = [i for i, a in enumerate(args) if a in ('clone', 'fetch', 'pull')]
        out += [a for a in args[verbs[0] + 1 :] if not a.startswith('-')][:1] if verbs else []
    elif name in TO_LAST:
        out = pos[:-1]
    elif name in ('source', '.', 'readlink', 'realpath'):
        out = pos[:1] if name in ('source', '.') else pos
    return [w for w in out if w and not REMOTE.search(w)]
