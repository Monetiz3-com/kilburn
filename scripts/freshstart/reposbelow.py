"""Whether repositories stand below a folder, a few levels down: bounded in depth, in folders and in time. Reaching a
bound before the look is finished is an answer of its own (None: not looked through), never a "no"."""

import os
import time

SKIP = {'node_modules', 'venv', 'dist', 'build', 'target', 'vendor', '__pycache__', 'site-packages'}
LEVELS, FOLDERS, SECONDS = 4, 5000, 2.0


def holds(root, skip=()):
    """True when a repository (a `.git` entry) stands within LEVELS folders under `root` (not in a dependency, build or
    hidden folder, nor in `skip`); False when the look finished and found none; None when it stopped at FOLDERS folders
    or SECONDS seconds, or could not read a folder, before it was finished. Files are not counted: a repository is a
    folder (or a `.git` file, which each folder's own listing shows)."""
    seen, end, base = 0, time.monotonic() + SECONDS, str(root).count(os.sep)
    unread = []
    for here, dirs, files in os.walk(root, onerror=unread.append):
        seen += 1
        if here != str(root) and '.git' in dirs + files:
            return True
        if seen > FOLDERS or time.monotonic() > end or unread:
            return None
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith('.') and d not in skip)  # in one order
        if here.count(os.sep) - base >= LEVELS:
            dirs[:] = []
    return False
