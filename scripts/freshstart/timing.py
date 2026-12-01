"""freshstart.timing: how long a tool call may be, and how long the guard may take before it answers a refusal itself.
A model tool lets a call through when its hook is late (its own limit for a hook ends the wait, and that is no refusal),
so the guard never reaches that limit: a call too long to be judged in time is refused before any parsing, a timer
started at the guard's entry refuses the call by itself when the judging runs past `DEADLINE`, and the settings written
for each tool give the hook a limit of its own, longer than that (`TOOL_TIMEOUT`, and `codexhook.TIMEOUT`), so the guard
answers first. The timer is an alarm signal in the main thread (Linux, Mac), a watchdog thread where there is none."""

import os
import signal
import sys
import threading

DEADLINE = 20  # seconds the guard may take before it refuses
TOOL_TIMEOUT = 30  # seconds the tool is told to wait for it: longer than the guard's own
MOST = {'command': 20000, 'file_path': 4096, 'path': 4096, 'pattern': 4096, 'notebook_path': 4096}
LONG = 'this command is too long to be judged: put it in a script file of the task, or split it'
LATE = 'factory: blocked: the guard took too long to judge this call (%d seconds): it is refused\n'


def too_long(call):
    """True when the call's command, path or pattern is longer than the guard judges in time (the text of a file a tool
    writes is not parsed, so it has no limit here); the core refuses it with `LONG`."""
    inp = call.get('tool_input') if isinstance(call, dict) else None
    inp = inp if isinstance(inp, dict) else {}
    return any(isinstance(inp.get(k), str) and len(inp[k]) > n for k, n in MOST.items())


def start(seconds=None):
    """Start the timer; the function that stops it. When it runs out the guard writes its refusal and ends with the
    exit a refusal has (2)."""
    seconds = seconds or DEADLINE

    def late(*_):
        sys.stderr.write(LATE % seconds)
        sys.stderr.flush()
        os._exit(2)

    if hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGALRM, late)
        signal.setitimer(signal.ITIMER_REAL, seconds)
        return lambda: signal.setitimer(signal.ITIMER_REAL, 0)
    watch = threading.Timer(seconds, late)
    watch.daemon = True
    watch.start()
    return watch.cancel
