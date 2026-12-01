"""The workflows on main that run on a timer and that nothing shows harmless: what set-up puts on the administrator's
list and what the cut-over waits on. A timed workflow is shown harmless by its own file: it grants no write (a
`permissions:` block of its own at the top, and the words write, secrets and token nowhere in the file). A
name is never a reason: a timer that calls a script can merge as well as one that merges itself."""

import re
from pathlib import Path

from sfk import tasks
from sfk.common import git

FOLDER = '.github/workflows/'
TIMED = re.compile(r'(?<![\w.-])schedule(?![\w-])')  # the word, in any form of the key (a comment holds too)
TOKEN = re.compile(r'secrets|token', re.I)  # a secret reaches a step in more forms than a list can name


def harmless(text, read=None):
    """True only when the file is SHOWN unable to write (`freshstart/timed.py` holds the rule): a timed job that cannot
    be shown harmless is held, never taken as harmless for want of a word."""
    from freshstart import timed  # at the call: that package reads this one

    return timed.shown(text, read)


def unproven(root, ref, checked=()):
    """[(file name, its entry)] for each workflow on `ref` (main) that runs on a timer and is not shown harmless. The
    entry, `name:blob id`, is what the administrator writes in `timers_checked` after looking at that very file: a name
    alone is forever, and a file that has changed since is held again. A workflow not on `ref` is nothing."""
    listed = git(root, 'ls-tree', '-z', ref, '--', FOLDER, check=False).stdout.split('\0')
    found = {Path(x.split('\t')[1]).name: x.split()[2] for x in listed if '\t' in x and x.endswith(('.yml', '.yaml'))}
    texts = {
        n: tasks.show(root, ref, FOLDER + n) or '' for n in sorted(found) if '%s:%s' % (n, found[n]) not in checked
    }
    read = lambda p: tasks.show(root, ref, p)  # noqa: E731
    return [(n, '%s:%s' % (n, found[n])) for n, t in texts.items() if TIMED.search(t) and not harmless(t, read)]


def on_main(root, cfg):
    """`unproven` on main, less what `cfg` lists as checked."""
    return unproven(root, 'refs/remotes/origin/' + (cfg.get('main') or 'main'), cfg.get('timers_checked') or ())


def timer_stopped(gh, cfg, root):
    """(done, why) for the cut-over: done when each timed workflow on main is gone, shows no write, or is listed in
    `timers_checked` as it stands on main now."""
    left = on_main(root, cfg)
    if not left:
        return True, ''
    return False, (
        'main still has workflows on a timer that nothing shows harmless (%s): remove each, or its schedule, from '
        'main, or, once you have checked that it does not merge or push, list it in `timers_checked` as %s'
        % (', '.join(n for n, _ in left), ', '.join(e for _, e in left))
    )
