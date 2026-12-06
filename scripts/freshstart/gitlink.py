"""freshstart.gitlink: the work area's link to the repository, as the kit made it, and what differs from it now.

A linked work area holds a `.git` file that names its folder inside the shared git folder (`gitdir: <shared>/
worktrees/<area>`), and that folder holds the two files that tie it back (`commondir`, `gitdir`). A program the guard
does not read can rewrite them, and a plain `git commit` would then move the owner's own branch. The launch takes a
record of the three texts into the guard's environment, where the agent cannot write; before any git command of an agent
is allowed the core compares the record with the files and refuses on any difference. This reads and words; the core
refuses.

What it covers: the link of a linked work area (a missing file, a folder, a link, other text) and the two files in its
folder, and of a clone with a `.git` folder of its own (a file or a link in its place). What it does not: a program the
agent writes that rewrites the link and runs git in one process and clears the variables of `pin` for its child."""

import json
from pathlib import Path

ADMIN = ('commondir', 'gitdir')  # the files in the work area's folder of the shared git folder that tie it back


def _text(path):
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError:
        return None


def record(work):
    """The record the launch keeps for `work` ('' when it is not a git work area yet)."""
    link = Path(work) / '.git'
    if link.is_dir() and not link.is_symlink():
        return json.dumps({'kind': 'dir'})
    text = _text(link)
    if text is None or link.is_symlink() or not text.startswith('gitdir: '):
        return ''
    admin = Path(text[len('gitdir: ') :].strip())
    return json.dumps({'kind': 'file', 'file': text, 'admin': {n: _text(admin / n) for n in ADMIN}})


def changes(held, work):
    """Facts, one `('gitlink', what)` for each way the link differs from the record `held` ('' = none held)."""
    if not held or not work or not Path(work).is_dir():  # (a path this process cannot see, as a box's, is not compared)
        return []
    want, link = json.loads(held), Path(work) / '.git'
    if want['kind'] == 'dir':
        return [] if link.is_dir() and not link.is_symlink() else [('gitlink', 'the .git folder was replaced')]
    if link.is_symlink() or not link.is_file():
        return [('gitlink', 'the .git file is missing, a link or a folder')]
    found = [('gitlink', 'the .git file was changed')] if _text(link) != want['file'] else []
    admin = Path(want['file'][len('gitdir: ') :].strip())
    return found + [
        ('gitlink', '%s of its folder was changed' % n) for n in ADMIN if _text(admin / n) != want['admin'][n]
    ]


DIR_RECORD = json.dumps({'kind': 'dir'})  # a box's clone: a git folder of its own, in the box


def pin(work):
    """The variables that tie every git an agent starts to its own work area: the folder of the work area in the shared
    git folder, the shared folder and the work tree. Git takes them before it looks at the `.git` file, so a program
    that rewrites the file and runs git in a child still reaches its own branch; {} where `.git` is no file."""
    text = _text(Path(work) / '.git')
    if text is None or not text.startswith('gitdir: '):
        return {}
    admin = Path(text[len('gitdir: ') :].strip())
    common = _text(admin / 'commondir')
    if common is None:
        return {}
    return {
        'GIT_DIR': str(admin),
        'GIT_COMMON_DIR': str((admin / common.strip()).resolve()),
        'GIT_WORK_TREE': str(work),
    }


def says(found):
    """The sentence of a refusal."""
    return (
        "the work area's link to the repository was changed (%s): it must stay as the kit made it, and the owner's own "
        'branch would move with the next commit' % found[0][1]
    )
