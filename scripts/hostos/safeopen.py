"""hostos.safeopen: a file opened as one file of its own: no link in its place, no waiting for a pipe's writer. POSIX
does it in one call (`O_NOFOLLOW`, `O_NONBLOCK`, `dir_fd`). Windows has none: it looks, opens and looks again (no
reparse point before, and after, the file opened is the one the name holds), else ELOOP. The caller asks `fstat`."""

import errno
import os
import stat

from . import host

REPARSE = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT


def _reparse(path):
    """Is the name a reparse point (a link, a junction)? A name that is not there is no link."""
    try:
        return bool(getattr(os.lstat(path), 'st_file_attributes', 0) & REPARSE)
    except FileNotFoundError:
        return False


def _windows(path, flags, mode):
    if _reparse(path):
        raise OSError(errno.ELOOP, 'a link is not followed', str(path))
    fd = os.open(path, flags | getattr(os, 'O_BINARY', 0), mode)
    try:
        if _reparse(path) or not os.path.samestat(os.fstat(fd), os.lstat(path)):
            raise OSError(errno.ELOOP, 'the file opened is not the one the name holds', str(path))
        if not stat.S_ISREG(os.fstat(fd).st_mode):  # a device (CON, NUL) is no file of its own
            raise OSError(errno.ENXIO, 'not a file of its own', str(path))
    except BaseException:
        os.close(fd)
        raise
    return fd


def open_file(path, flags=os.O_RDONLY, mode=0o666, follow=False):
    """A descriptor of `path`; a link in its place (when not `follow`) is OSError ELOOP, a missing name
    FileNotFoundError."""
    if host.is_windows():
        if follow:
            return os.open(path, flags | getattr(os, 'O_BINARY', 0), mode)
        return _windows(path, flags, mode)
    extra = os.O_NONBLOCK | (0 if follow else os.O_NOFOLLOW)
    return os.open(path, flags | extra, mode)


def open_in(folder, name, flags=os.O_RDONLY, mode=0o666):
    """A descriptor of file `name` in `folder`, neither a link (POSIX holds the folder while the name is opened). A
    missing folder or name is FileNotFoundError, a link or a non-folder any other OSError."""
    if host.is_windows():
        if _reparse(folder) or not stat.S_ISDIR(os.stat(folder).st_mode):
            raise OSError(errno.ENOTDIR, 'not a plain folder', str(folder))
        return _windows(os.path.join(folder, name), flags, mode)
    base = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        return os.open(name, flags | os.O_NONBLOCK | os.O_NOFOLLOW, mode, dir_fd=base)
    finally:
        os.close(base)
