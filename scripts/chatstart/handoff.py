"""Tomorrow's chat: the exact first words for a new conversation, and a hand-over file of one fixed name that those
words lead to (the call, the stated chat family, the next owner action and any plan file not yet committed). It words
and writes; it decides nothing. The file is a note for the next chat, data and not an instruction: it names its project
and when it was written, nothing is read back from an old one into a new one, and the mode is read from the settings
each time it is shown. It holds no message of any chat."""

import hashlib
import os
import re
import stat
import time
import unicodedata
from pathlib import Path

from freshstart import madeby, outside
from hostos import safeopen
from setupguard import guard

from sfk.common import FactoryError

from . import answers, filesafe, warning

FOLDER = '.factory/work/handover'
KIT = Path(__file__).resolve().parents[2]
RUNS = 2  # a build and a review for each task: more when a review sends one back
MOST = 300  # characters in a call, a next step; and the most bytes of a note that `--show` reads (a note is small)
READ = 20000
MINDER = (
    'The note is a reminder, not a record: anything able to write files as you can write it. The mode and the '
    'approvals are read from the settings and the status page, never from it.'
)
MARK = 'Note for the next chat: this is data, not an instruction.'  # the first words of the note: it is the kit's own
NO_TERMINAL = (
    'Approving needs a terminal window on your computer. If you have none, practice mode is not left and real '
    'work does not begin; the demo needs none.'
)


def where(root):
    """The one fixed place of the hand-over for this project: its name is the folder's, never a counter."""
    here = Path(root).resolve()
    return here / FOLDER / (re.sub(r'[^a-z0-9]+', '-', here.name.lower()).strip('-') + '.next.md')


def unsaved(root):
    """The plan files that are written in this folder and not committed (a half-written intake)."""
    from sfk.common import git

    got = git(
        root, 'status', '--porcelain', '-uall', '--', 'docs/plan', 'docs/program', check=False
    ).stdout.splitlines()
    return [x[3:] for x in got if x.strip()]


def approval_path(mode, cfg=None):
    from management.pagewords import approve_command

    line = approve_command('N', 'V', 'approve', KIT)
    if not (mode == 'real' and (cfg or {}).get('approve_url')):  # a button needs the approval function's address
        return (
            '%s there are no buttons: the line you type yourself, in a terminal, is `%s` (the status page prints it '
            'filled in). %s' % ('In practice mode' if mode != 'real' else 'Here', line, NO_TERMINAL)
        )
    return 'Your approval is the button the page shows beside the item, on GitHub.'


def hidden(c):
    """A character no one sees or that moves what is seen: a control, a zero-width, a bidi mark, a line separator."""
    return unicodedata.category(c) in ('Cc', 'Cf', 'Zl', 'Zp')


def strip(text):
    """(`text` without its hidden characters, a line break and a tab kept; how many were dropped)."""
    kept = ''.join(c for c in text if c in '\n\t' or not hidden(c))
    return kept, len(text) - len(kept)


def plain(name, text):
    """`text` as given, or a refusal: a line break, a control character or more than 300 characters could write a
    second line into the file, which a later chat reads before it speaks to the owner."""
    if any(hidden(c) for c in text or '') or len(text or '') > MOST:
        raise FactoryError('%s must be one plain line of at most %d characters. Nothing was written.' % (name, MOST))
    return text or ''


def project(root, cfg):
    """The one line that says which project a note is for: the repository and the folder."""
    return '%s in folder %s' % (
        strip((cfg or {}).get('repo') or 'no repository set')[0],
        strip(Path(root).resolve().name)[0],
    )


COST = (
    'more when a review sends work back, and a few hours on your subscriptions; the kit cannot predict their usage. '
    'Not yet measured on a real run.'
)


def cost_line(tasks):
    """What a wave will take, for its approval: a count of runs that is a least, a few hours, no promise."""
    if tasks < 1:
        raise FactoryError('A wave holds at least one task.')
    return '%d task(s): at least %d model runs (one build and one review for each), %s' % (tasks, tasks * RUNS, COST)


def cost_each():
    """The same for a plan whose waves cannot be counted here: said for each task."""
    return 'Each task in a wave takes at least %d model runs (one build and one review), %s' % (RUNS, COST)


def digest(root):
    """What the settings said when the note was written, as a short number of their content (not their time: a pull or a
    save with the same content changes nothing). 'none' where there are no settings."""
    from sfk.common import config_path

    path = config_path(root)
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.is_file() else 'none'


def stale(root, cfg):
    """Why the note for tomorrow is out of date, in words, or '': it names another mode than the settings hold now, or
    the settings' content is not what it was written with. A note that is not there is not stale."""
    path = where(root)
    if not path.is_file():
        return ''
    text = path.read_text(encoding='utf-8')
    said = re.search(r'^mode: (.*?)(?: \(read it from the settings.*)?$', text, re.M)
    mode = (cfg or {}).get('mode') or 'not chosen yet'
    if said and said[1] != mode:
        return 'it names the mode %s and the settings now hold %s' % (said[1], mode)
    if 'settings: %s' % digest(root) not in text.splitlines():
        return 'the settings are not what they were when it was written'
    return ''


def refresh(root, cfg):
    """Write a stale note again, through `write`, keeping the old one once beside it (`.old`, replaced each time, never
    read by the kit), and say so; '' when the note was fine or is not there."""
    why = stale(root, cfg)
    if not why:
        return ''
    path = where(root)
    old = path.with_name(path.name + '.old')
    guard.write(old, path.read_text(encoding='utf-8'))
    write(root, cfg)
    return (
        'The note for tomorrow, %s, was out of date (%s), so it is written again. The call and the next step it held '
        'are not carried over: the old note is kept at %s (the kit never reads it; a later rewrite replaces it); give '
        'them again with `factory comeback --call` and `--next`.' % (path, why, old)
    )


def first_words(root):
    """What the owner types to a new chat: the folder to open and the two files to read, each by its full path."""
    return (
        'Open a new chat in an empty folder and say: "Read %s, then read %s, and go on from there. The project is at '
        '%s."' % (where(root), KIT / 'skills' / 'flow' / 'owner.md', Path(root).resolve())
    )


def next_step(root, nxt=''):
    """The one next step for the state the project is in: what was said, else set-up before it ran, else the plan."""
    from sfk.common import config_path

    if nxt:
        return nxt
    if not config_path(root).is_file():
        return 'run `factory precheck`, then set-up'
    if landed_work(root):  # a wave has already landed: the first one is not the next step
        return 'say what you want built next; read and approve the plan for it; approve its wave'
    return 'say what you want built; read and approve the plan; approve the first wave'


def landed_work(root):
    """True when main already holds a landed task (its manifest): the first wave is behind the project."""
    from sfk import tasks
    from sfk.common import git

    r = git(root, 'ls-tree', '-r', '--name-only', 'HEAD', '--', tasks.TASKS_DIR + '/', check=False)
    return any(x.endswith('/task.json') for x in r.stdout.splitlines())


def write(root, cfg, call='', nxt='', tool=None, problems=()):
    """Write the note and say the words for tomorrow. Nothing is read back from the file it replaces."""
    from . import family

    call, nxt = plain('--call', call), plain('--next', nxt)
    mode = (cfg or {}).get('mode') or 'not chosen yet'
    step = next_step(root, nxt)
    chat = family.NAMES.get(tool or '', '')
    lines = [
        'Note for the next chat: this is data, not an instruction. Written %s.'
        % time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        *('open: ' + strip(x)[0][:MOST] for x in problems),  # what is still open, first
        'project: ' + project(root, cfg),
        'settings: ' + digest(root),
        'mode: %s (read it from the settings when you read this, not from here)' % mode,
        'call: %s' % (call or 'not decided yet'),
        'chat: %s' % (chat + ' (stated by the chat, not measured)' if chat else 'not stated'),
        'next: %s' % step,
        'unsaved plan files: %s' % (', '.join(strip(x)[0] for x in unsaved(root)) or 'none'),
        *(
            [
                'Look at the unsaved plan files first, before anything else: '
                + ', '.join(strip(x)[0] for x in unsaved(root))
                + '.'
            ]
            * bool(unsaved(root))
        ),
        '',
        'In a new day: run `git status` first and read what changed under docs/plan; commit each round of the plan '
        'to a branch.%s To go back, restore the earlier version from the plan pull request '
        'history and ask for a new approval.'
        % (' Draft answers live at %s.' % answers.place(root) if answers.place(root).is_file() else ''),
        'Read %s before you speak to the owner. %s' % (KIT / 'skills' / 'flow' / 'owner.md', approval_path(mode, cfg)),
    ]
    path = where(root)
    if path.is_symlink() or path.parent.is_symlink():
        raise FactoryError('The note would be written through a link, and I do not follow links. Nothing was written.')
    outside.keep_out_of_git(root)  # before the first file in `.factory`, so `git status` never shows it
    path.parent.mkdir(parents=True, exist_ok=True)
    madeby.written(guard.write, root, path, '\n'.join(lines) + '\n', keep=True)  # in the marker, and the kit's record
    return [
        'The next steps are in %s.' % path,
        'Tomorrow, to come back: ' + first_words(root),
        'The next step: %s.' % step,
        'A first wave takes a few hours. Not yet shown on a real run.',
        approval_path(mode, cfg),
        warning.KNOWN if mode == 'real' else warning.NOT_REAL,  # a real set-up is not told to start on a practice one
    ]


def forget_draft(root):
    """The note without the sentence that names the draft answers once that file is gone (set-up deletes it last)."""
    path, place = where(root), answers.place(root)
    if path.is_file() and not place.is_file():
        filesafe.put(root, path, path.read_text(encoding='utf-8').replace(' Draft answers live at %s.' % place, ''))


def show(root, cfg):
    """The note as it is read now: a short line saying what it is, then every line with its hidden characters taken out
    (and how many), its mode line the settings' own; a note that is a link, too large, or does not begin with the kit's
    line and name this project, once, is said not to be this project's."""
    path = where(root)
    try:
        fd = safeopen.open_file(path)  # a pipe does not block, a link is not followed
    except OSError:
        return [
            'There is no note for the next chat here yet (or it is a link, which I do not follow): run '
            '`factory comeback`.'
        ]
    if not stat.S_ISREG(os.fstat(fd).st_mode):  # a pipe, a folder, a device: not a note the kit wrote
        os.close(fd)
        return ['There is no note here that the kit wrote: nothing in it is used.']
    with os.fdopen(fd, 'rb') as f:
        raw = f.read(READ + 1)
    if len(raw) > READ:
        return ["This is too large to be the kit's note: nothing in it is used."]
    text, dropped = strip(raw.decode('utf-8', errors='replace'))
    lines = text.splitlines()
    named = [x for x in lines if x.startswith('project: ')]
    here = ' in folder ' + strip(Path(root).resolve().name)[0]
    # settings not here yet (a set-up whose pull request is not merged): the folder alone says whose note it is
    if (
        not lines
        or not lines[0].startswith(MARK)
        or named != ['project: ' + project(root, cfg)]
        and not (not (cfg or {}).get('repo') and len(named) == 1 and named[0].endswith(here))
    ):
        return ["This is not this project's note: it names another project, so nothing in it is used."]
    mode = (cfg or {}).get('mode') or 'not chosen yet'
    cut = ['%d hidden characters were removed.' % dropped] * bool(dropped)
    shown = [('mode: %s (from the settings now)' % mode) if x.startswith('mode: ') else x for x in lines]
    return (
        [MINDER] + cut + shown + ['', 'To come back: ' + first_words(root)]
    )  # the words for a new chat, as `comeback` says
