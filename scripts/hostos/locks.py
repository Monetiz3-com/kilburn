"""hostos.locks: the one exclusive lock on an open file: `fcntl.flock` on POSIX, `msvcrt.locking` on Windows (imported
here and nowhere else). It is held until the file is closed or the process ends, so a wait is only on a live process.
On Windows a lock is mandatory (the bytes it covers cannot be read), so the byte locked (`AT`) lies far beyond any
file's content and the pid a lock file holds can still be read."""

import os
import time

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
try:
    import msvcrt
except ImportError:  # a POSIX computer
    msvcrt = None

AVAILABLE = fcntl is not None or msvcrt is not None  # False on a computer with neither: the thread lock alone
AT = 1 << 30  # the byte a Windows lock covers


def lock(f, wait=True):
    """Take the exclusive lock of the open file `f` (an object with `fileno`, or a descriptor). With `wait` false a lock
    held elsewhere raises OSError at once; with it true the call waits. On Windows the file's position is left at the
    start (a POSIX lock does not touch it)."""
    fd = f if isinstance(f, int) else f.fileno()
    if fcntl is not None:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        return
    while True:
        os.lseek(fd, AT, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            if not wait:
                raise
            time.sleep(0.05)
        finally:
            os.lseek(fd, 0, os.SEEK_SET)
