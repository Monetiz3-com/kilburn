"""What beside the core reads or says for a halt and for one runner per project: the sentences the owner reads, and the
id of this clone's runner. Whether a mark is believed and whether a runner may start are decided in `sfk/halts.py`."""

import hashlib
import os
import socket
import uuid
from pathlib import Path

try:
    import fcntl
except ImportError:  # a computer with no file locks: the replace is still whole
    fcntl = None

from sfk import words
from sfk.common import FactoryError, SettingsRefused

RUNNER_ID = '.factory/runner-id'


def _place(root):
    """Where this runner's folder is: its real path and the number of its git folder (not the name of the computer or
    the device: both change with a rename or a container, though the folder is the same)."""
    here = Path(root)
    try:
        st = os.stat(here / '.git')
    except OSError:
        st = os.stat(here)
    return hashlib.sha256(('%s\n%s' % (os.path.realpath(root), st.st_ino)).encode()).hexdigest()[:12]


def _ids(root):
    """(the id, the place it was made for or '', the ids this folder held before) from `.factory/runner-id`: the first
    line is `<id> <place>`, the rest are earlier ids. A file of an earlier kit holds the id alone."""
    p = Path(root) / RUNNER_ID
    if p.is_dir():
        raise FactoryError("%s is a folder, not the file that holds this folder's runner id: remove it" % p)
    try:
        lines = [x.strip() for x in p.read_text().splitlines() if x.strip()]
    except OSError:
        return '', '', []
    ident, _, place = lines[0].partition(' ') if lines else ('', '', '')
    return ident, place, lines[1:]


def earlier_ids(root):
    """The ids this folder held before the one it has: the folder moved, was copied, or kept an id of an earlier kit."""
    return _ids(root)[2]


def clone_id(root):
    """This clone's own runner id, kept in `.factory/runner-id` with the place it was made for. An id kept for another
    place (the folder was copied or moved) and an id of an earlier kit (no place on it) are each replaced once by an
    id of its own, and the old one is kept as an earlier id of this folder (the stop that names it says so). The file is
    made under a lock, so two first reads of one folder never end with two ids."""
    here = _place(root)
    ident, place, _ = _ids(root)
    if ident and place == here:
        return ident
    p = Path(root) / RUNNER_ID
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(str(p) + '.lock', 'a') as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)
        ident, place, before = _ids(root)  # another first read may have made it while this one waited
        if ident and place == here:
            return ident
        new = uuid.uuid4().hex[:12]
        text = '\n'.join([new + ' ' + here] + list(dict.fromkeys(([ident] if ident else []) + before)))
        tmp = '%s.%s' % (p, new)
        Path(tmp).write_text(text + '\n')
        os.replace(tmp, p)
        return new


def computer():
    """The name of this computer as the owner reads it in a refusal."""
    return socket.gethostname().split('.')[0]


def runner_holds(host, stamp, free, earlier=False):
    """Why this runner starts nothing: another one holds the project, and when its hold frees itself (a time). With
    `earlier`, the holder is this very folder under an id it had before (it moved, was copied or was upgraded)."""
    who = (
        "This folder's own earlier runner, whose id was replaced when the folder moved, was copied or was upgraded, "
        'holds this project (last seen %s)' % words.ago(stamp)
        if earlier
        else 'Another runner, or this one before its local state was lost, holds this project (%s, last seen %s)'
        % (host or 'a computer', words.ago(stamp))
    )
    return words.say(
        who,
        'Two runners would work the same cards twice, so this one starts nothing',
        'If it is gone, this one starts by itself from %s on; or take over now from your own terminal with '
        '`factory takeover`' % free.astimezone().strftime('%H:%M on %d %b'),
    )


def unreadable(why):
    """Why nothing starts: GitHub's marks of the halts and of the runner cannot be read."""
    return words.say(
        'The factory cannot read its halts or its runner mark on GitHub (%s)' % why,
        'It starts nothing until it can, so no halt is ever missed',
        'Undo the settings change that broke them; it goes on by itself once they can be read'
        if isinstance(why, SettingsRefused)
        else 'Check the token and the page issue; it goes on by itself once GitHub answers',
    )
