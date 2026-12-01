"""`factory machine --loop`: one pass, a wait, one pass again, and an exit that says the machine is idle.

A pass is `mergejob.machine_once` (it holds the one lander lock, so passes never overlap, and it keeps all its state
on GitHub: a machine that was switched off in the middle of a pass starts again from what GitHub shows, grading
nothing twice). A pass is quiet when its result says it did not act: it wrote no status or
comment, landed nothing, opened no card and ran no release step. An error is never activity, and three passes in a row
that end in the same error stop the loop with that error. When passes have been quiet for `machine_idle_minutes` the
loop returns 'idle', so whatever started the machine can switch it off.
"""

import time

from . import mergejob
from .common import FactoryError, SettingsRefused, now

SAME_ERROR_PASSES = 3  # this many passes in a row that end in the same error stop the loop with that error


def loop(gh, cfg, root, sleep=time.sleep, clock=lambda: now().timestamp(), out=print):
    interval = cfg.get('machine_interval_seconds', 60)
    idle_for = cfg.get('machine_idle_minutes', 15) * 60
    quiet_since, last_error, repeats = clock(), None, 0
    while True:
        try:
            result = mergejob.machine_once(gh, cfg, root, out=out)
        except SettingsRefused as e:  # refused settings: the page already says so; the next pass starts on its own
            out('machine: %s; waiting for the settings to be fixed' % e)
            quiet_since = clock()  # never "idle" while stopped: the machine is still wanted
            sleep(interval)
            continue
        error = result.errors[0] if result.errors else None
        repeats = repeats + 1 if error and error == last_error else (1 if error else 0)
        last_error = error
        if (
            repeats >= SAME_ERROR_PASSES
        ):  # a failure that never clears is not "busy": whoever started the machine sees it
            raise FactoryError('the machine stopped: %d passes in a row ended in %s' % (repeats, error))
        if result.acted:
            quiet_since = clock()  # an error is never activity
        elif clock() - quiet_since >= idle_for:
            out('machine: idle for %d minutes, exiting' % (idle_for // 60))
            return 'idle'
        sleep(interval)
