"""Per-agent resource budget and start limit.

Every agent is budgeted the same memory, CPU and disk (`agent_budget` in the config; the sandbox applies the same
numbers as hard limits). The number of agents that may run at once follows the work: the cards that wait, but
no fewer than `agents_least` and no more than `parallel`, and never more than the computer can hold: (memory free now -
reserve) / memory per agent, CPUs / CPUs per agent and free disk / disk per agent. A memory that cannot be read gives
the least: unsure means fewer. Beyond that: no new build while `build_pause_reviews` reviews wait (finishing comes
first), `review_reserve` slots that only reviewers may take while reviews wait, and a model family whose usage limit
was hit lately runs `agents_least` agents at a time until one of its runs works. An agent starts only on a
free slot; a card that finds none waits for the next tick and is never counted as failed.

Slots are files under `.factory/slots/` holding the owner's pid, so `factory status` (another process) can say what
runs and why the rest wait, and a slot whose process died is taken back."""

import json
import os
import re
import threading
import time
from pathlib import Path

from hostos import textio
from management import copyroom
from reporting import agentwords

from .agents import REVIEW_ROLES
from .common import alive, fmt, now, run

# per agent; 0 switches a resource off. host_* override what the machine reports (0: ask the machine).
DEFAULTS = {
    'memory_mb': 2048,
    'cpus': 1.0,
    'disk_mb': 4096,
    'reserve_memory_mb': 1024,  # kept for the runner, the store and the system
    'host_memory_mb': 0,
    'host_cpus': 0,
    'host_disk_mb': 0,
}


def limits(cfg):
    """The per-agent budget: the defaults with `agent_budget` from the config on top (numbers only)."""
    raw = cfg.get('agent_budget') or {}
    out = dict(DEFAULTS)
    for k, v in raw.items() if isinstance(raw, dict) else ():
        if k in DEFAULTS and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
            out[k] = v
    return out


def _memory_mb():
    """Memory this machine has free now, in MB: what is available to a new program, not what is installed (0 when it
    cannot be read)."""
    try:
        for line in Path('/proc/meminfo').read_text(encoding='utf-8').splitlines():
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError, IndexError):
        pass
    out = run(['vm_stat']).stdout  # macOS: free, inactive and speculative pages can all be given to a new program
    size = re.search(r'page size of (\d+) bytes', out)
    pages = sum(int(m) for m in re.findall(r'Pages (?:free|inactive|speculative):\s+(\d+)', out))
    return pages * int(size.group(1)) // (1024 * 1024) if size else 0


def host(cfg, root):
    """What this machine has: free memory (MB), CPUs and free disk (MB) under the project root."""
    b = limits(cfg)
    try:
        disk = copyroom.free_mb(copyroom.where_copies(root))  # the disk the kit's copies are on
    except OSError:
        disk = 0
    return {
        'memory_mb': b['host_memory_mb'] or _memory_mb(),
        'cpus': b['host_cpus'] or os.cpu_count() or 1,
        'disk_mb': b['host_disk_mb'] or disk,
        'area_mb': copyroom.area_mb(root, cfg),  # one agent's work area of this project, measured from git
    }


def capacity(cfg, h, waiting=None, asked=None):
    """(slots, per-resource caps, why): how many agents may run at once on a machine holding `h`, with `waiting` cards
    to work on (None: not asked, as `status` does with no runner) and `asked`, the pace the owner chose (`pace`)."""
    b = limits(cfg)
    least = max(1, int(cfg.get('agents_least') or 1))
    caps = {'parallel': asked or max(1, int(cfg.get('parallel') or 1))}
    if waiting is not None:
        caps['work'] = max(least, waiting)
    if b['memory_mb']:  # a memory that cannot be read gives the least: unsure means fewer
        caps['memory'] = (
            max(0, int((h['memory_mb'] - b['reserve_memory_mb']) // b['memory_mb'])) if h['memory_mb'] else least
        )
    if b['cpus']:
        caps['cpus'] = max(0, int(h['cpus'] // b['cpus']))
    if b['disk_mb']:
        caps['disk'] = max(0, int(h['disk_mb'] // b['disk_mb']))
    n = min(caps.values())
    detail = {
        'parallel': 'parallel %d' % caps['parallel'],
        'work': 'cards waiting %d (the least is %d)' % (waiting or 0, least),
        'memory': 'memory for %s (%d MB less %d MB reserve, %d MB each)'
        % (caps.get('memory'), h['memory_mb'], b['reserve_memory_mb'], b['memory_mb'])
        if h['memory_mb']
        else 'memory not readable, so the least',
        'cpus': 'CPUs for %s (%s CPUs, %s each)' % (caps.get('cpus'), h['cpus'], b['cpus']),
        'disk': 'disk for %s (%d MB free, %d MB each)' % (caps.get('disk'), h['disk_mb'], b['disk_mb']),
    }
    binding = [k for k in ('memory', 'cpus', 'disk', 'work', 'parallel') if caps.get(k) == n]
    why = '%d slot%s: %s' % (n, '' if n == 1 else 's', '; '.join(detail[k] for k in binding))
    if binding[0] != 'parallel':
        why += ' (parallel is %d)' % caps['parallel']
    if h.get('area_mb', 0) > b['disk_mb']:  # a box would be stopped at once
        why += '; one work area is about %d MB, above disk_mb (%d MB)' % (h['area_mb'], b['disk_mb'])
    return n, caps, why


STALE_SECONDS = 60  # a slot file that cannot be read for this long was left by a crash mid-write


def _read(p):
    try:
        d = json.loads(Path(p).read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


class Slot:
    def __init__(self, budget, path):
        self.budget, self.path = budget, path

    def release(self):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass


def own_group():
    """Make the runner lead its own process group (its agents inherit it), so a slot is freed exactly when the
    runner and every agent it started are gone. A shell with job control already does this; a supervisor or a
    non-interactive shell may not, and its other processes would keep the slots alive."""
    try:
        if os.getpgrp() != os.getpid():
            os.setpgid(0, 0)
    except OSError:
        pass  # a session leader already leads its group


SLOTS = '.factory/slots'  # the folder a running agent's slot is a file in


class Budget:
    """Agent slots for one project root. `acquire` never waits: it returns a Slot or None, and `why()` says why.
    Capacity is read again at every tick (`new_tick`), counting the disk the running agents already hold."""

    def __init__(self, cfg, root, h=None):
        self.cfg, self.root, self.fixed = cfg, Path(root), h
        self.dir = self.root / SLOTS
        self._lock = threading.Lock()
        self.facts, self.refused = {}, {}  # this tick's facts from GitHub; why a card was turned away
        self._measure()

    def _measure(self):
        h = dict(self.fixed or host(self.cfg, self.root))
        if not self.fixed:  # free disk already excludes what running agents wrote: give their budget back
            h['disk_mb'] += len(running(self.dir)) * limits(self.cfg)['disk_mb']
        self.h = h  # free memory is never given back: an agent that uses less than its budget would be counted twice
        self.n, self.caps, self.reason = capacity(self.cfg, h, self.facts.get('waiting'), self.facts.get('pace'))
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            _write_json(self.dir / 'capacity.json', {'slots': self.n, 'why': self.reason})
        except OSError:
            pass

    def _write_waiting(self, change):
        """The waiting list is for `status` only: failing to write it never holds or loses a slot."""
        try:
            p = self.dir / 'waiting.json'
            w = _read(p)
            change(w)
            _write_json(p, w)
        except OSError:
            pass

    def _take(self, p, card, role, side=''):
        """Create slot file `p` whole or not at all: written aside, then hard-linked into place (atomic, and it
        fails when the slot is taken)."""
        rec = {'pid': os.getpid(), 'pgid': os.getpgrp(), 'card': card, 'role': role, 'side': side, 'since': fmt(now())}
        tmp = self.dir / ('.slot.%d.%d' % (os.getpid(), threading.get_ident()))
        textio.write_text(tmp, json.dumps(rec))
        try:
            os.link(str(tmp), str(p))
            return True
        except FileExistsError:
            return False
        finally:
            tmp.unlink()

    def _stale(self, p):
        s = _read(p)
        if isinstance(s.get('pgid'), int):
            return not alive(s['pgid'], True)
        try:
            return time.time() - p.stat().st_mtime > STALE_SECONDS  # unreadable: a crash mid-write long ago
        except FileNotFoundError:
            return True

    def least(self):
        return max(1, int(self.cfg.get('agents_least') or 1))

    def _refuse(self, card, role, side):
        """Why a new run of `role` on model family `side` may not start now ('' when it may): the rules that are not
        about the count of agents, each read from this tick's facts."""
        live = [r for r in running(self.dir)]
        builder = role not in REVIEW_ROLES
        if role == 'builder' and self.facts.get('reviews', 0) >= int(self.cfg['build_pause_reviews']):
            return 'finishing first: %d reviews wait, and no new build starts until fewer do' % self.facts['reviews']
        if side in self.facts.get('probing', ()) and sum(r.get('side') == side for r in live) >= self.least():
            return 'the %s side hit its usage limit lately, so it runs %d at a time' % (side, self.least())
        reserved = min(int(self.cfg['review_reserve']), max(0, self.n - 1), self.facts.get('reviews', 0))  # none idle
        if reserved and builder and sum(r.get('role') not in REVIEW_ROLES for r in live) >= self.n - reserved:
            return '%d slot%s kept for reviews' % (reserved, '' if reserved == 1 else 's')
        return ''

    def acquire(self, card, role, side=''):
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            files = list(self.dir.glob('[0-9]*.json'))
            if why := self._refuse(card, role, side):
                self.refused[card] = why
                self._write_waiting(lambda w: w.__setitem__(str(card), {'role': role, 'since': fmt(now()), 'why': why}))
                return None
            self.refused.pop(card, None)
            for i in range(self.n + len(files)):
                # every slot not yet stale counts, also ones above a capacity that shrank since they were taken
                if sum(not self._stale(f) for f in self.dir.glob('[0-9]*.json')) >= self.n:
                    break
                p = self.dir / ('%d.json' % i)
                for _ in range(2):
                    if self._take(p, card, role, side):
                        self._write_waiting(lambda w: w.pop(str(card), None))
                        return Slot(self, p)
                    if not self._stale(p):
                        break
                    try:
                        p.unlink()  # its runner and every agent it started are gone: take the slot back
                    except FileNotFoundError:
                        pass
            self._write_waiting(
                lambda w: w.__setitem__(str(card), {'role': role, 'since': fmt(now()), 'why': self.why()})
            )
            return None

    def sentence(self):
        """What the owner reads about this tick's number of agents (the runner states it; the page shows it)."""
        return agentwords.sentence(self.cfg, self.h, self.facts)

    def new_tick(self, facts=None):
        """Measure the machine again, take this tick's facts from GitHub (`waiting` cards, `reviews` waiting, the
        `probing` model families) and forget the last tick's waiting cards."""
        with self._lock:
            self.facts, self.refused = dict(facts or {}), {}
            self._measure()
            self._write_waiting(lambda w: w.clear())

    def running(self):
        return running(self.dir)

    def why(self, card=None):
        return self.refused.get(card) or 'no free agent slot (%d running of %s)' % (len(self.running()), self.reason)


def _write_json(p, obj):
    tmp = p.parent / ('.%s.%d.%d' % (p.name, os.getpid(), threading.get_ident()))
    textio.write_text(tmp, json.dumps(obj, sort_keys=True))
    os.replace(str(tmp), str(p))


def running(d):
    out = []
    for p in sorted(Path(d).glob('[0-9]*.json')):
        s = _read(p)
        if isinstance(s.get('pgid'), int) and alive(s['pgid'], True):
            out.append(s)
    return out
