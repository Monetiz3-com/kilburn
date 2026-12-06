"""hostos.shell: the shell that runs a project's commands, and a command line made for it: `/bin/sh` on POSIX; on
Windows the `sh.exe` of Git for Windows, found above the `git` on the path (not on it itself), else on the path, else
the bare name, and the run says "command not found" as for any missing program."""

import os
import shlex
import shutil
import subprocess
from pathlib import Path

from . import host

FOUND = {}  # the answer, kept for the process


def program():
    """The shell program: a path that exists where there is one to find."""
    if not host.is_windows():
        return '/bin/sh'
    if 'sh' not in FOUND:
        git = shutil.which('git')
        near = [p / 'usr' / 'bin' / 'sh.exe' for p in list(Path(git).resolve().parents)[:3]] if git else []
        FOUND['sh'] = next((str(p) for p in near if os.path.exists(p)), shutil.which('sh') or 'sh')
    return FOUND['sh']


def argv(command, inside=False):
    """The argv that runs the text `command` as one shell command line. `inside`: it runs in a container (behind a
    wrapper the owner set), where the shell is the container's own `sh`, never this computer's path."""
    return ['sh' if inside else program(), '-c', command]


def guarded(words):
    """The command line of a hook that must never fail open: a program that cannot start (exit 127 or 126) or any exit
    that is not the guard's own is exit 2, the refusal. A POSIX shell does it with `"$@" || exit 2`; on Windows it is
    the words alone until the piece that lets an agent start there adds `cmd /c`."""
    if host.is_windows():
        return quote(words)
    return quote([program(), '-c', '"$@" || exit 2', 'sh'] + [str(w) for w in words])


def quote(words):
    """The words as one command line that a shell (POSIX) or the Windows command interpreter reads back as the words."""
    return subprocess.list2cmdline([str(w) for w in words]) if host.is_windows() else shlex.join(str(w) for w in words)
