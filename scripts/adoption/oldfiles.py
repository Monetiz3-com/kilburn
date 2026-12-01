"""Doctor's one line about the old instruction files the owner agreed to hide: they are hidden when a work area made as
an agent's is holds none of them. The refusal to start an agent over one is in the core (`sfk/agents.py`)."""

import tempfile
from pathlib import Path

from freshstart import hiding
from freshstart import words as FRESH_WORDS
from management import copyroom

from sfk import release, surfacerules
from sfk.common import git


def hidden_line(cfg, root):
    """Doctor's one line about the old instruction files the owner agreed to hide: '' when none are, "N old
    instruction files hidden from agents: verified" after a work area made as an agent's is holds none of them, else a
    problem naming those that are."""
    ref = 'refs/remotes/origin/' + cfg['main']
    if not (names := hiding.files(root, cfg, ref, git)):
        return ''
    bad = copyroom.held(root, ref, names, git)  # asked of git: no work area is checked out to prove it
    with tempfile.TemporaryDirectory() as tmp:
        read = hiding.reach(root, Path(tmp) / 'w', names)
    if bad or read:
        return 'PROBLEM ' + (hiding.PRESENT % ', '.join(bad[:3]) if bad else read)
    return '%d old instruction files hidden from agents: verified' % len(names)


def say(cfg, root, out):
    """Doctor's lines of a fresh start (old files not chosen about or hidden; a release not connected): the problems."""
    line = hidden_line(cfg, root) if root is not None else ''
    why = root is not None and surfacerules.stop(cfg, root, 'refs/remotes/origin/' + cfg['main'])  # as a start says it
    [out(x) for x in (line, why and 'PROBLEM ' + why) if x]  # the hidden files' line, then the start's own sentence
    release.release_unset(cfg, root) and out(FRESH_WORDS.release_unset(root))
    return line.startswith('PROBLEM ') + bool(why)
