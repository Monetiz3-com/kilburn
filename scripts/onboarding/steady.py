"""A line of progress on stderr for a step that takes long: after `after` seconds, then every `every`, naming the step
as it is now; a quick step says nothing, and no line comes after the step has ended. The line goes to stderr, so what a
chat reads from stdout is unchanged."""

import contextlib
import sys
import threading
import time


class Step:
    """The step now going: its text (`now` changes it without restarting the clock) and when it began."""

    def __init__(self, command, text):
        self.command, self.text, self.began = command, text, time.monotonic()
        self.over, self.lock = threading.Event(), threading.Lock()

    def now(self, text):
        self.text = text

    def say(self, late):
        with self.lock:  # nothing is said once the step is over
            if not self.over.is_set():
                more = ' (%d seconds)' % (time.monotonic() - self.began) if late else ''
                print('%s: %s%s' % (self.command, self.text, more), file=sys.stderr, flush=True)


@contextlib.contextmanager
def working(command, text, root, after=3.0, every=10.0):
    """Says what `command` is doing when it has taken `after` seconds, and every `every` after; nothing with no root."""
    step = Step(command, text)

    def beat():
        late = False
        while not step.over.wait(every if late else after):
            step.say(late)
            late = True

    if root is not None:
        threading.Thread(target=beat, daemon=True).start()
    try:
        yield step
    finally:
        with step.lock:
            step.over.set()
