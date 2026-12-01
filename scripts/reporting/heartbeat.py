"""When the runner and the machine last ran, kept on GitHub (a mark on the page issue each of them edits in place), and
what the page says when one of them has gone quiet.

A pass that found nothing to do writes nothing else, so "the last time anything changed" cannot tell a quiet runner from
a dead one. Each pass leaves its own time here, at most once a minute. The runner writes `runner`, the machine writes
`machine`; each is read only from the login that writes it (the runner's account and the machine's), so nobody else can
say the checks are fresh. A last run older than two intervals is the first item on the page.
"""

from sfk import halts, marks, words
from sfk.common import FactoryError, fmt, maker, now

from . import haltside

WHO = ('runner', 'machine')
MARK = '<!-- factory-heartbeat-%s '
EVERY = 60  # seconds: a pass writes its time at most this often


def at(gh, cfg, root, who, key='at'):
    """The time `who` last said it ran ('' when it never did, or no page issue is set); with `key`, another thing the
    mark holds (the runner's `agents`, what it said about its number of agents)."""
    name = maker(cfg, who)
    if not name:
        return ''
    try:
        return marks.find(gh, cfg, root, MARK % who, {name})[2].get(key, '')
    except FactoryError:
        return ''


def beat(gh, cfg, root, who, agents=''):
    """Leave this pass's time (the account that runs writes it), and with it the runner's own sentence about its number
    of agents. Never raises: a pass that cannot say so still did its work."""
    try:
        n, cid, state = marks.find(gh, cfg, root, MARK % who, {gh.login().lower()})
        if state.get('at') and (now() - _time(state['at'])).total_seconds() < EVERY and state.get('agents') == agents:
            return False
        if (
            who == 'runner'
            and state.get('id') not in (None, '', haltside.clone_id(root), 'taken-over')
            and str(root) in halts.BEATEN
        ):
            return False  # taken over: it leaves the other's mark alone
        new = {'at': fmt(now())}
        new.update({'id': haltside.clone_id(root), 'host': haltside.computer()} if who == 'runner' else {})
        new.update({'agents': agents, 'agents_at': fmt(now())} if agents else {})
        marks.write(gh, cfg, root, MARK % who, new, 'Last pass of the %s.' % who, {gh.login().lower()})
        halts.BEATEN.add(str(root)) if who == 'runner' else None
        return True
    except FactoryError:
        return False


def _time(text):
    from sfk.flow import _time as parse

    return parse(text)


def intervals(cfg, who):
    """Seconds in two intervals of `who`: the runner's loop interval, the machine's wake period."""
    if who == 'runner':
        return 2 * int(cfg.get('runner_interval_seconds', 300))
    return 2 * 60 * int(cfg.get('machine_wake_minutes', 60))


def stale_note(gh, cfg, root):
    """The page's first item when a pass that should be running has not run for two intervals, else ''. In runner mode
    the runner is the one that checks; with `checks_on: machine` or `merge_mode: job` both must be running (the machine
    lands and releases). Once one has run for this project (its mark exists) its silence is shown with cards or
    without: a machine that died while the queue was empty is the one nobody notices. A project where nothing has ever
    run shows nothing."""
    need = WHO if 'machine' == cfg.get('checks_on') or 'job' == cfg.get('merge_mode') else ('runner',)
    has_cards = bool(gh.issues_all(cfg['label']))
    out, seen_by = [], {who: at(gh, cfg, root, who) for who in WHO}
    for who in need:
        seen = seen_by[who]
        if not seen:
            if has_cards and any(seen_by.values()):  # the other has run and this one never has, since set-up
                out.append((who, ''))
            continue  # nothing has run at all yet: the page says "not known", and set-up says how to start it
        if (now() - _time(seen)).total_seconds() > intervals(cfg, who):
            out.append((who, seen))
    if not out:
        return ''
    who, seen = min(out, key=lambda x: x[1])  # a pass that never ran ('') comes first
    if not seen:
        return 'nothing has been checked yet: the %s has not run since set-up' % who
    return 'nothing has been checked since %s: the %s has not run for more than two of its intervals' % (
        words.ago(seen),
        who,
    )
