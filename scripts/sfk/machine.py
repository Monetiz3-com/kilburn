"""`factory machine --loop`: one pass, a wait, one pass again, and an exit that says the machine is idle.

A pass is `mergejob.machine_once` (it holds the one lander lock, so passes never overlap, and it keeps all its state
on GitHub: a machine that was switched off in the middle of a pass starts again from what GitHub shows, grading
nothing twice). A pass is quiet when its result says it did not act: it wrote no status or
comment, landed nothing, opened no card and ran no release step. An error is never activity, and three passes in a row
that end in the same error stop the loop with that error. When passes have been quiet for `machine_idle_minutes` and
no card is still being built, checked or reviewed (a card that waits only for you does not count, nor does one
left without activity for twice the longest agent run), the loop returns 'idle', so whatever started the machine
can switch it off.
"""

import time

from . import flow, mergejob
from .common import FactoryError, SettingsRefused, now

SAME_ERROR_PASSES = 3  # this many passes in a row that end in the same error stop the loop with that error


def silent_limit(cfg):
    """Minutes a card may show no activity and still be at work: twice the longest an agent run or a wait at the gate is
    allowed (`agent_timeout_minutes`, `gate_deadline_minutes`). The runner comments on a card at the start and end of
    every attempt, so a live build is never silent that long."""
    return 2 * max(cfg.get('agent_timeout_minutes', 60), cfg.get('gate_deadline_minutes', 60))


def at_work(gh, cfg):
    """(the cards still being built, checked or reviewed, the cards left without activity): numbers of each. A card that
    waits only for you is neither. A card without activity for `silent_limit` minutes is left, a runner that stopped
    having left it. A named wait the factory itself times (a usage limit, a failure waited out) counts from the time it
    ends, so a wait silent for hours is not a card left. A time that cannot be read, or a read that fails, keeps a
    card at work: the machine is then kept, never stopped early."""
    if not hasattr(gh, 'issues'):
        return [], []  # nothing to ask (a loop driven without GitHub)
    live, left = [], []
    try:
        me = gh.login()
        for issue in gh.issues(cfg['label']):
            f = flow.facts(gh, cfg, issue, me)
            if flow.decide(f, cfg)['stage'] in ('human', 'done'):
                continue
            try:
                seen = [flow._time(issue['updated_at'])]
                if f['state'].get('wait_until'):
                    seen.append(flow._time(f['state']['wait_until']))
                quiet = (now() - max(seen)).total_seconds() / 60
            except (KeyError, TypeError, ValueError):
                quiet = 0  # no time, or none that can be read: at work
            (left if quiet > silent_limit(cfg) else live).append(issue['number'])
    except FactoryError:
        return [0], []
    return live, left


def open_work(gh, cfg):
    """True while a card of the factory is still being built, checked or reviewed (see `at_work`). A read that fails
    is not an empty project."""
    return bool(at_work(gh, cfg)[0])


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
        elif clock() - quiet_since >= idle_for and not (work := at_work(gh, cfg))[0]:
            said = 'machine: idle for %d minutes, exiting' % (idle_for // 60)
            if work[1]:
                said += '; cards left without activity for %d minutes: %s' % (
                    silent_limit(cfg),
                    ', '.join('#%d' % n for n in work[1]),
                )
            out(said)
            return 'idle'
        sleep(interval)
