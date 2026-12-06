"""What a runner that died leaves behind: an agent still running in its own process group, or a container. Every agent
is written down (one small file under `.factory/agents/`, with the runner's pid) when it starts and struck out when it
ends; the next runner, before its first tick, ends what the files of a gone runner still show. A process group is
signalled only when its leader is still the very process that was written down (the same start time); otherwise its
number may belong to something else by now, and the entry is dropped without a signal."""

import json
import os
import re
import time
from pathlib import Path

from hostos import procs, textio

from .common import FactoryError, alive, run

DIR = [None]  # set by the runner's loop; with none, nothing is written down
GRACE = 5  # seconds an agent gets to end after each signal


def _path(kind, ident):
    return DIR[0] / ('%s-%s.json' % (kind, re.sub(r'[^A-Za-z0-9_.-]', '_', str(ident))))


def start_mark(pid):
    """When process `pid` started, as the computer says it ('' when it is not there or cannot be told): the same
    number later is a different process when this differs."""
    if (windows := procs.started(pid)) is not None:  # Windows says it by its own call
        return windows
    try:
        fields = Path('/proc/%d/stat' % pid).read_text(encoding='utf-8').rpartition(')')[2].split()
        return fields[19]  # field 22: the start, in ticks since the computer started
    except (OSError, IndexError):
        if Path('/proc').is_dir():
            return ''  # not running
        return run(['ps', '-o', 'lstart=', '-p', str(pid)]).stdout.strip()  # macOS


def record(kind, ident, **more):
    if DIR[0] is not None:
        try:
            DIR[0].mkdir(parents=True, exist_ok=True)
            entry = dict(more, kind=kind, id=ident, runner=os.getpid(), at=time.time())
            if kind == 'group':
                entry['start'] = start_mark(int(ident))  # the same number later may be another process
            textio.write_text(_path(kind, ident), json.dumps(entry))  # UTF-8 with `\n`, on every computer
        except OSError:
            pass  # not being able to write it down never stops an agent


def forget(kind, ident):
    if DIR[0] is not None:
        _path(kind, ident).unlink(missing_ok=True)


def end_all(root):
    """End every agent and container a runner that is gone left behind; returns how many it ended. An agent that is
    still there afterwards stops the runner (a card must never get a new run beside an old one)."""
    from .adapters import stop_proc  # adapters imports this module

    folder = Path(root) / '.factory' / 'agents'
    ended, stuck = 0, []
    for p in sorted(folder.glob('*.json')) if folder.is_dir() else []:
        try:
            e = json.loads(p.read_text(encoding='utf-8'))
            kind, ident, writer = e['kind'], e['id'], int(e['runner'])
        except (OSError, ValueError, KeyError, TypeError):
            p.unlink(missing_ok=True)
            continue
        if writer == os.getpid() or alive(writer):
            continue  # a runner that is still there owns it
        if kind == 'group' and e.get('start') and start_mark(int(ident)) == e['start'] and alive(ident, True):
            stranger = type('Stranger', (), {'pid': ident, 'poll': lambda s: 0, 'wait': lambda s, timeout=0: 0})()
            stop_proc(stranger, GRACE)  # as for an agent of this runner: ended with its whole group
            ended += 1
            if alive(ident, True):
                stuck.append('process group %s' % ident)
                continue
        elif kind == 'container' and e.get('runtime'):
            ended += run([e['runtime'], 'rm', '-f', str(ident)], timeout=60).returncode == 0
        p.unlink(missing_ok=True)
    if stuck:
        raise FactoryError(
            'an agent left by an earlier run could not be ended (%s): end it, then start again' % ', '.join(stuck)
        )
    return ended
