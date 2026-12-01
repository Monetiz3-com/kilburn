"""A line of progress while one long step runs, so a command on a large project is never silent: `ticking` says what is
going on at most every `every` seconds (the first line only once the step has taken that long), from a thread of its
own, and says nothing when the step is quick. `HERE` is where the machine pass set its own `out` and the change being
worked on; nothing is said when it is unset."""

import os
import threading
import time
from contextlib import contextmanager

HERE = {'say': None, 'n': ''}  # the pass's `out` and the number of the change being graded
EVERY = 10  # seconds between two lines of one step


def files_in(path):
    """How many files are in a folder tree now (a copy being made: the count rises)."""
    return sum(len(names) for _, _, names in os.walk(path))


@contextmanager
def ticking(what, work=None, total=None, every=None):
    """`what` is a sentence with `{change}` for the change's name; `work` a folder whose files are counted and said as
    "X of Y files" when `total` is known. A line every `every` seconds until the block ends."""
    say, step = HERE['say'], every or EVERY
    if say is None:
        yield
        return
    stop, start = threading.Event(), time.monotonic()

    def run():
        while not stop.wait(step):
            seconds = round(time.monotonic() - start)
            try:
                files = ': %d of %d files' % (files_in(work), total) if work is not None and total else ''
            except OSError:  # a folder that is being made or removed: the count is left out this once
                files = ''
            say(
                '%s%s (%d s)'
                % (what.format(change='change #%s' % HERE['n'] if HERE['n'] else 'a change'), files, seconds)
            )

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(1)
