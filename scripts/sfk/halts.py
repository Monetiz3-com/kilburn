"""A halt lives on GitHub, never only in a file. The team halt (a safety block) and the landing halt (main was not what
was checked) are marks on the page issue, written by the factory's own accounts; `.factory/halt` and
`.factory/merge-halt` are a cache every local reader (the agents' hook, the merge job) keeps using. Before anything
starts or lands, `sync` makes the two agree: a mark with no file writes the file back, a file with no mark writes the
mark (fail closed, even when the file may be an old copy). An owner's lift is a second mark naming the halt it lifts. A
page issue that cannot be read means nothing starts."""

import contextlib
import hashlib
import itertools
import json
import os
import re
import threading
import time
from datetime import timedelta

from hostos import procs, textio
from management import claimwatch, claimwords, controls
from reporting import haltside

from . import hook, lost, page
from . import marks as kept
from .common import (
    FactoryError,
    HaltedBefore,
    fmt,
    git,
    halt_file,
    landing_stop,
    lift_merge_halt,
    makers,
    merge_halt_file,
    merge_halted,
    now,
    origin_address,
    push_to,
)

RAISED, LIFTED = '<!-- factory-halt ', '<!-- factory-halt-lifted '
RUNNER = '<!-- factory-heartbeat-runner '  # the mark reporting/heartbeat.py keeps for the runner
BEATEN = set()  # the folders this process has written its own runner mark for: it knows it was running
OPEN = set()  # the folders whose runner hold is open (the loop's): a pass inside it frees nothing
FILES = {'team': halt_file, 'lander': merge_halt_file}
CLAIM = 'refs/factory/runner'  # the runner's claim on the project: a ref only a push can create or move, one at a time
LANDER = 'refs/factory/lander'  # the merge job's claim, the same way: two computers do not land at once
WATCH = {}  # folder -> (the tip of the claim, when this process first saw it by its monotonic clock)
SEEN = itertools.count()  # the number of a read: each read of the claim has a local ref of its own
CLAIMED = {}  # folder -> the commit this process last wrote on the claim (a process that holds it, and what it holds)
GEN = {}  # folder -> the generation of the claim this process holds: it writes only while GitHub still names it
CHECKED = {}  # folder -> the wall-clock time the claim was last read for a write
FENCE_SECONDS = 20  # a write reads the claim again when the last read is older than this, or lies in the future


def marks(gh, cfg, root):
    """(page issue, {name: (id, why)} of the halts in force), or None when no page issue is set (the files alone decide
    then). A halt is in force until a mark lifts its id; only the factory's own accounts are believed. Raises
    FactoryError when the page issue cannot be read."""
    try:
        n = page.page_issue(root, cfg)
    except FactoryError as e:
        if isinstance(e, page.SettingsRefused):  # settings that cannot be read are not "no page issue": nothing starts
            raise
        return None
    raised, lifted = {}, set()
    for c in gh.comments(n):  # oldest first
        body = c.get('body') or ''
        for prefix in (RAISED, LIFTED):
            if body.startswith(prefix) and ((c.get('user') or {}).get('login') or '').lower() in makers(cfg):
                try:
                    d = json.loads(body[len(prefix) :].split(' -->')[0])
                except ValueError:
                    continue
                if prefix == LIFTED:
                    lifted.add(d.get('id'))
                elif d.get('name') in FILES:
                    raised[d['name']] = (d.get('id'), d.get('why') or '')
    return n, {k: v for k, v in raised.items() if v[0] not in lifted}


def ident(name, path):
    """A halt's id: a hash of its name, what its file says and when it was written, so a repeat halt is a new halt."""
    try:
        text = path.read_text(errors='replace', encoding='utf-8').strip()
    except OSError:
        text = ''
    return hashlib.sha256(('%s|%s|%s' % (name, text, path.lstat().st_mtime_ns)).encode()).hexdigest()[:12]


OWNER = '<!-- factory-owner-halt '  # the mark of the owner's halt press that was applied: a press is applied once
WHY = 'the owner halted the factory'


def owner_halt(gh, cfg, root, at):
    """The owner's own halt (the control record of time `at`): both halts are raised once, files first (`sync` marks
    them), and the press is marked applied on GitHub, so a lift of either halt is not undone by the same press."""
    mine = {gh.login().lower()}
    if kept.find(gh, cfg, root, OWNER, mine)[2].get('at') != at:
        for name, path in FILES.items():
            path(root).parent.mkdir(parents=True, exist_ok=True)
            textio.write_text(
                path(root), json.dumps({'reason': WHY, 'role': 'owner'}) if name == 'team' else WHY + '\n'
            )
        kept.write(gh, cfg, root, OWNER, {'at': at}, "The owner's halt.", mine)


def sync(gh, cfg, root):
    """Before any start or landing: the files and the marks agree. Returns the names of the halts in force."""
    if at := controls.halt_at(cfg, root):  # the owner's halt: raised here, so the runner and the machine both meet it
        owner_halt(gh, cfg, root, at)
    got = marks(gh, cfg, root)
    out = []
    for name, path in FILES.items():
        p, on = path(root), got and got[1].get(name)
        if on and not os.path.lexists(p):  # a wiped or fresh clone: the halt stands
            p.parent.mkdir(parents=True, exist_ok=True)
            textio.write_text(p, json.dumps({'reason': on[1], 'role': 'github'}) if name == 'team' else on[1] + '\n')
        elif got and not on and os.path.lexists(p):  # a halt only a file knows: GitHub is told
            why = merge_halted(root) if name == 'lander' else hook.halted({'halt_file': str(p)}) or ''
            gh.comment(
                got[0],
                '%s%s -->\nThe %s halt, as it stands on the computer.'
                % (RAISED, json.dumps({'name': name, 'id': ident(name, p), 'why': why[:300]}), name),
            )
        out += [name] * bool(on or os.path.lexists(p))
    return out


def checked(gh, cfg, root):
    """Just before a write that lands or releases something: the halts as GitHub has them (one read: a halt pressed on
    the page, or raised from another computer, is a record or a mark and reaches the file only here), then the file.
    Raises HaltedBefore when one stands, or when GitHub cannot be read."""
    try:
        sync(gh, cfg, root)
    except FactoryError as e:
        raise HaltedBefore('the halts on GitHub cannot be read (%s)' % e) from None
    if why := landing_stop(root):
        raise HaltedBefore(why)


def agents_held(cfg, root):
    """Plain words for why no model run of any kind starts now (the runner's own pass and the machine's), else '': the
    owner paused the whole team, or a halt stands."""
    held = controls.in_force(cfg, root).get('team') == 'pause' and controls.said('team')
    return (
        held
        or (merge_halted(root) and 'the landing halt stands')
        or hook.halted({'halt_file': str(halt_file(root))})
        or ''
    )


def lift(gh, cfg, root, name):
    """An owner's lift: the file goes first (a crash between the two leaves the halt standing), then the mark. False
    when GitHub could not be read: the file is gone but the mark stands, and the halt comes back at the next tick."""
    lift_merge_halt(root) if name == 'lander' else FILES[name](root).unlink(missing_ok=True)
    try:
        got = marks(gh, cfg, root) if gh else None
        if got and got[1].get(name):
            gh.comment(
                got[0],
                '%s%s -->\nLifted by the owner at %s.' % (LIFTED, json.dumps({'id': got[1][name][0]}), fmt(now())),
            )
    except FactoryError:
        return False
    return True


def runner_stale(cfg):
    """Seconds after which a runner's mark no longer holds the project: the longest a tick may run (an agent's time
    limit) and two intervals of the runner. The runner refreshes its mark before each agent starts."""
    return 60 * int(cfg.get('agent_timeout_minutes', 30)) + 2 * int(cfg.get('runner_interval_seconds', 300))


def runner_mark(gh, cfg, root):
    """(comment, state) of this account's runner mark on the page issue; ({}, {}) when it has none yet, and (None, None)
    with no page issue to keep it on (then no runner is held to one per project)."""
    got = marks(gh, cfg, root)  # the one rule for the page issue: unreadable settings raise, none recorded is None
    if got is None:
        return None, None
    for c in gh.comments(got[0]):
        if (c.get('body') or '').startswith(RUNNER) and (
            (c.get('user') or {}).get('login') or ''
        ).lower() == gh.login().lower():
            return c, kept.find(gh, cfg, root, RUNNER, {gh.login().lower()})[2]
    return {}, {}


def other_runner(gh, cfg, root):
    """Plain words when another runner holds this project and this one must start nothing, else ''. Another runner
    holds it while its mark is fresher than runner_stale (an agent's time limit and two intervals), by GitHub's own
    time on the comment, not the writer's clock. A runner that was running and finds another's id (or the owner's
    takeover) has been taken over. A runner that stopped cleanly left its mark free."""
    from .flow import _time

    c, state = runner_mark(gh, cfg, root)
    if state is None:
        return ''
    theirs, running = state.get('id') or '', str(root) in BEATEN
    if not theirs or theirs == haltside.clone_id(root) or (theirs == 'taken-over' and not running):
        return ''
    stamp = c.get('updated_at') or c.get('created_at') or ''
    if not running and (not stamp or (now() - _time(stamp)).total_seconds() >= runner_stale(cfg)):
        return ''
    free = _time(stamp) + timedelta(seconds=runner_stale(cfg)) if stamp else now()
    return haltside.runner_holds(state.get('host'), stamp, free)


TAKEN = '<!-- factory-takeover '  # the mark of the owner's takeover press that was applied: the press is applied once


def press_takeover(gh, cfg, root, at):
    """The owner's takeover by a press (the record of time `at`), applied once whatever runner reads it first: the
    runner mark is freed and this press is marked as applied on GitHub, so no other runner applies it again."""
    mine = {gh.login().lower()}
    if kept.find(gh, cfg, root, TAKEN, mine)[2].get('at') != at:
        take_over(gh, cfg, root)
        kept.write(gh, cfg, root, TAKEN, {'at': at}, "Taken over by the owner's press.", mine)


def take_over(gh, cfg, root):
    """The owner's takeover: the runner mark is freed, the running runner finds it taken at its next tick."""
    kept.write(gh, cfg, root, RUNNER, {'id': 'taken-over', 'at': ''}, 'Taken over by the owner.', {gh.login().lower()})
    with contextlib.suppress(Exception):
        release_claim(root, cfg, 'taken-over')  # the claim too, when there is one


@contextlib.contextmanager
def holding(gh, cfg, root):
    """While a runner runs: on a clean stop its mark is freed, so the next start is not refused. Inside a hold already
    taken (the loop's, around each pass) nothing is freed until that one ends."""
    if str(root) in OPEN:
        yield
        return
    OPEN.add(str(root))
    try:
        yield
    finally:
        OPEN.discard(str(root))
        BEATEN.discard(str(root))
        with contextlib.suppress(Exception):  # a stop is never held up, or turned into an error, by this
            release_claim(root, cfg)
            state = runner_mark(gh, cfg, root)[1]
            if state.get('id') == haltside.clone_id(root):
                kept.write(gh, cfg, root, RUNNER, dict(state, id=''), 'Stopped.', {gh.login().lower()})


def of(root, ref=CLAIM):
    """The key one claim is kept under in this process: the folder, and the ref when it is not the runner's."""
    return str(root) + ('' if ref == CLAIM else '@' + ref)


def alive(pid):
    """Whether a process of this number runs on this computer."""
    return 0 < pid < 1 << 31 and procs.alive(pid)  # one that is another user's is there; a number no process has is not


def sweep(root):
    """The reads' own refs that a killed process left behind (a read removes its own): those of a process that no longer
    runs here."""
    got = git(root, 'for-each-ref', '--format=%(refname)', 'refs/factory/', check=False).stdout.split()
    for name in got:
        m = re.fullmatch(r'refs/factory/seen-(\d+)-\d+-\d+', name)
        if m and not alive(int(m.group(1))):
            git(root, 'update-ref', '-d', name, check=False)


def seen(root, cfg, ref=CLAIM):
    """(commit, what it says) of the claim as GitHub holds it now, ('', {}) with none. It is read at the address the
    push goes to, never at one a git setting of the project names."""
    mine = 'refs/factory/seen-%d-%d-%d' % (os.getpid(), threading.get_ident(), next(SEEN))  # no other read shares it
    address = origin_address(root, cfg)[1]
    sweep(root)
    try:
        git(root, 'fetch', '-q', address, '+%s:%s' % (ref, mine), check=False)  # by address: no tracking branch moves
        sha = git(root, 'rev-parse', '-q', '--verify', mine, check=False).stdout.strip()
    finally:
        git(root, 'update-ref', '-d', mine, check=False)
    try:
        return sha, json.loads(git(root, 'log', '-1', '--format=%B', sha).stdout) if sha else {}
    except (FactoryError, ValueError):
        return sha, {}


def write_claim(root, cfg, parent, ident, gen=1, ref=CLAIM):
    """Push a new value of the claim: with no `parent` a first one (git refuses it where the ref exists, since it is
    not a descendant), else a child of `parent` (git refuses it unless `parent` is still the tip). Never a force. The
    commit holds the empty tree, so nothing of the project goes up with it. Returns (the commit, the push)."""
    empty = git(root, 'hash-object', '-t', 'tree', '-w', '/dev/null').stdout.strip()
    who = ['-c', 'user.name=factory', '-c', 'user.email=noreply@invalid']
    say = claimwords.message(ident, fmt(now()), gen)
    tip = git(root, *who, 'commit-tree', empty, '-m', say, *(['-p', parent] if parent else [])).stdout.strip()
    return tip, push_to(root, cfg, tip, ref, record=False)


def silent(root, tip, ref=CLAIM):
    """Seconds this tip of the claim has stood unchanged as this computer has watched it (0 when first seen): the
    longer of this process's own watch (a monotonic clock) and the time since the file in the git folder first saw the
    tip, which a runner started afresh each pass reads. The time written in a claim is only for words: any clock may be
    wrong, and anyone who can push the ref can date it as they like."""
    old = WATCH.get(of(root, ref))
    if not old or old[0] != tip:
        old = WATCH[of(root, ref)] = (tip, time.monotonic())
    folder = git(root, 'rev-parse', '--absolute-git-dir').stdout.strip()
    wall = time.time() - claimwatch.first_seen(claimwatch.where(folder), tip, time.time())
    return max(time.monotonic() - old[1], wall)


def claim(cfg, root, ref=CLAIM):
    """The runner's hold on the project as a claim on one ref: None when GitHub will not take that ref (the caller then
    does not run), '' when this runner holds the project, else plain words for who does. Created only
    where absent and renewed, freed or taken over only as a fast-forward of the value seen, so of two runners that start
    together exactly one push succeeds; the other is told who won. A claim that has stood unchanged for `runner_stale`
    of this runner's own watching is taken over."""
    key, me = of(root, ref), haltside.clone_id(root)
    try:
        cur, state = seen(root, cfg, ref)
        theirs = state.get('id') or ''
        left = runner_stale(cfg) - (silent(root, cur, ref) if cur else 0)

        def held():
            return claimwords.held(
                state.get('at') or fmt(now()),
                now() + timedelta(seconds=max(left, 0)),
                theirs in haltside.earlier_ids(root),
            )

        if cur and key in CLAIMED and theirs != me:  # it was running: the tip was taken over, or another runner won it
            return held()
        if cur and theirs not in ('', me, 'taken-over') and left > 0:
            return held()
        gen = int(state.get('gen') or bool(theirs)) + (
            theirs != me
        )  # the first claim is 1; a new holder is the next, a renewal the same
        tip, r = write_claim(root, cfg, cur, me, gen, ref)
        if r.returncode == 0:
            CLAIMED[key], GEN[key], CHECKED[key] = tip, gen, time.time()
            return ''
        again, state = seen(root, cfg, ref)
        if again and again != cur:  # beaten to it: by this runner's own other step (a renewal), or by another runner
            return '' if state.get('id') == me else held()
        return None  # the ref was refused for its own reasons
    except FactoryError:  # no repository here, or git would not make the commit: the claim is not to be had
        return None


def release_claim(root, cfg, ident='', ref=CLAIM):
    """Free the claim (or mark it taken over): a child of the value this process wrote, or of the one seen. The
    generation stays: whoever holds the project next has the next one."""
    key = of(root, ref)
    cur, state = (CLAIMED.pop(key, ''), {'gen': GEN.get(key)}) if not ident else seen(root, cfg, ref)
    GEN.pop(key, None)
    if cur:
        write_claim(root, cfg, cur, ident, int(state.get('gen') or 1), ref)


def fence(cfg, root, ref=CLAIM):
    """'' while this process still holds the claim it made (the same id and the same generation on GitHub), else plain
    words. A process that never claimed (a command, a test with no repository) has nothing to lose. GitHub is read at
    most every `FENCE_SECONDS`, and at once when the clock jumped (a computer that slept): an old runner that wakes up
    after a takeover stops here, before it writes."""
    key = of(root, ref)
    if key not in GEN:
        return ''
    if not GEN[key]:
        return claimwords.GONE  # it lost the project before: every later write is refused too, with no further read
    when = CHECKED.get(key, 0)
    if 0 <= time.time() - when < FENCE_SECONDS:
        return ''
    try:
        state = seen(root, cfg, ref)[1]
    except FactoryError:
        state = {}  # not read: not known to hold it, and a write waits for the next pass
    if state.get('id') == haltside.clone_id(root) and int(state.get('gen') or 0) == GEN[key]:
        CHECKED[key] = time.time()
        return ''
    GEN[key] = 0  # lost, until the next claim of its own
    CLAIMED.pop(key, None)
    return claimwords.GONE


WRITES = frozenset(
    'comment edit_comment delete_comment set_issue_body pin_issue close_issue reopen_issue add_labels remove_label '
    'create_label post_status protect put_file merge_pr update_branch create_branch delete_branch approve_pr '
    'dismiss_reviews create_private_repo create_pr create_issue graphql'.split()
)  # what the GitHub client does that changes something outside this computer (`api` with a method other than GET)


class Fenced:
    """The GitHub client of a runner (or the merge job): each call that writes first asks `fence` and refuses, in words,
    where this process no longer holds the project. Every other attribute is the client's own."""

    def __init__(self, gh, cfg, root, ref=CLAIM):
        object.__setattr__(self, '_gh', gh)
        object.__setattr__(self, '_ask', lambda: fence(cfg, root, ref))

    def __getattr__(self, name):
        got = getattr(self._gh, name)
        if not callable(got) or name not in WRITES | {'api'}:
            return got

        def guarded(*a, **k):
            if name != 'api' or str(k.get('method') or (a[1] if len(a) > 1 else 'GET')).upper() != 'GET':
                if why := self._ask():
                    raise FactoryError(why)
            return got(*a, **k)

        return guarded

    def __setattr__(self, name, value):
        setattr(self._gh, name, value)


def fenced(gh, cfg, root, ref=CLAIM):
    """`gh` as a client that writes only while this process holds the project (once: a fenced client is not wrapped)."""
    return gh if isinstance(gh, Fenced) else Fenced(gh, cfg, root, ref)


def hold(gh, cfg, root):
    """Plain words for why nothing may start now, else '': the halts are made to agree with GitHub (which cannot be
    read: nothing starts) and another runner may hold the project. The runner asks at the start of a tick and again
    right before it starts each agent, and each time claims the project (writes its own mark) and reads it back: of
    two runners that start together, the one whose mark is the last written holds it."""
    fresh = not os.path.exists(os.path.join(root, '.factory', 'runner-id'))  # a computer that kept nothing
    try:
        sync(gh, cfg, root)
        got = claim(cfg, root)
        if (
            got is None
        ):  # GitHub would not take the claim: another runner may hold the project, so this one does not run
            return claimwords.NO_CLAIM
        if got:
            return got
        taken = other_runner(gh, cfg, root)
        state = runner_mark(gh, cfg, root)[1]
        if taken or state is None:
            return taken
        mine = dict(state, id=haltside.clone_id(root), host=haltside.computer(), at=fmt(now()))
        kept.write(gh, cfg, root, RUNNER, mine, 'Held by a runner.', {gh.login().lower()})
        taken = other_runner(gh, cfg, root)
        if not taken:
            BEATEN.add(str(root))
            if fresh and state.get('host'):  # a runner was here before: the page says what was rebuilt
                lost.rebuilt(gh, cfg, root)
        return taken
    except FactoryError as e:
        return haltside.unreadable(e)


def hold_lander(cfg, root):
    """Plain words for why the merge job does not run now, else '': it holds its own claim on the project (a ref, as the
    runner does), so two computers do not land at once; with the claim not to be had, it does not run."""
    got = claim(cfg, root, LANDER)
    return claimwords.NO_CLAIM if got is None else got
