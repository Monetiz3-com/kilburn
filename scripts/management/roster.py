"""The roster: who runs now, what finished lately, what waits and why, and the controls in force. It reads GitHub and
nothing else that decides: the runner's own comments on the cards (an attempt that started and has no end, and the
`Factory run:` line each run leaves), the cards' own waiting reasons and the halts. Local run records only add the name
of a run that is still going, and a run that began and left no end (said as such, only where this computer kept its
record); take every one away and the roster is the same otherwise. A comment in the `Factory run:` form from an account
that is not the runner's own enters nothing. Rows are plain dicts so the command and the page share them."""

import re

from sfk import flow, halts, runner
from sfk.common import FactoryError, merge_halted

from . import controls, rosterwords, runs

ATTEMPT = re.compile(r'^Factory attempt: \w+ ([+-])1 \((?:([^,)]*), )?started\)')
ENDED = 'Factory run ended'
LAST = 10  # finished runs listed
KEYS = ('kind', 'card', 'role', 'side', 'tool', 'since', 'result', 'why')


def row(kind, card=None, role='', side='', tool='', since='', result='', why='', name=''):
    return {
        'kind': kind,
        'card': card,
        'role': role,
        'side': side,
        'tool': tool,
        'since': since,
        'result': result,
        'why': why,
        'name': name,
    }


def named(name):
    """(card, role, side, tool) from `<project>/<card>/<role>/<side>-<tool>/try<n>`: the project is `owner/name`, so
    the parts are counted from the end. Empty where the name does not say."""
    parts = name.split('/')
    if len(parts) < 5:
        return None, '', '', ''
    side, _, tool = parts[-2].partition('-')
    return (int(parts[-4]) if parts[-4].isdigit() else None), parts[-3], side, tool


def local_unfinished(root, card):
    """The local records of a card's runs that have no end (this machine only)."""
    return [r for r in runs.read(root, card) if not r.get('finished')]


def running(root, card, comments, me):
    """The runner's open attempts on a card: a `started` line with no `Factory run ended` after it. The local record
    of that run, when there is one, only names it. Local records of runs that began and left no end, while no
    attempt is open, are runs that ended without a result."""
    open_ = None
    for c in comments:
        if (c.get('user') or {}).get('login', '').lower() != me.lower():
            continue
        b = (c.get('body') or '').strip()
        m = ATTEMPT.match(b)
        if m:
            open_ = (m.group(2) or '', c.get('created_at') or '') if m.group(1) == '+' else None
        elif b.startswith(ENDED) or (b.startswith('Factory attempt: ') and flow.DIED in b):
            open_ = None
    mine = local_unfinished(root, card)
    if not open_:
        return [
            row(
                'finished',
                card,
                r.get('role', ''),
                r.get('side', ''),
                r.get('tool', ''),
                r.get('started', ''),
                runs.NONE,
                name=r.get('name', ''),
            )
            for r in mine
        ]
    role, since = open_
    rec = next((r for r in reversed(mine) if r.get('role') == role), {})
    return [row('running', card, role, rec.get('side', ''), rec.get('tool', ''), since, name=rec.get('name', ''))]


def finished(comments, me):
    """The runs that ended, from the `Factory run:` lines of the runner's own account (`runs.ended` reads each)."""
    out = []
    for c in comments:
        login = (c.get('user') or {}).get('login') or ''
        if login.lower() != me.lower():  # `runs.ended` compares the case exactly: the account is the same in any case
            continue
        for r in runs.ended([c], login):
            card, role, side, tool = named(r['name'])
            use = '%d tokens, %.1f min%s' % (r['tokens'], r['minutes'], (', level ' + r['level']) if r['level'] else '')
            out.append(row('finished', card, role, side, tool, c.get('created_at') or '', r['result'], use, r['name']))
    return out


def why_waits(gh, cfg, issue, me, held, root=None):
    """Why a card waits, in the words the page and `status` use, or '' when it is not waiting."""
    try:
        reqs, consumed = (runner.reqs_reader(root, cfg), runner.consumed_reader(root, cfg)) if root else (None, None)
        f = flow.facts(gh, cfg, issue, me, reqs=reqs, consumed=consumed)  # the runner's own reading of the plan
        d = flow.decide(f, cfg)
    except FactoryError as e:
        return 'it could not be read: %s' % e
    st = f['state']
    if d['stage'] == 'human' or f['stage'] == 'human':
        return d['note'] or flow.park_reason(st, issue['number'], cfg)
    return flow.waiting_text(st) or (runner.side_wait_text(held, runner.run_side(cfg, d)) if d['run'] else '')


def rows(gh, cfg, root):
    """The roster of the project in `root`: rows of kind running, finished, waiting and control."""
    me = cfg['accounts'].get('runner') or gh.login()
    out, done = [], []
    opened = {i['number']: i for i in gh.issues(cfg['label'])}
    held = runner.held_sides(gh, cfg, me, list(opened.values()))
    for issue in gh.issues_all(cfg['label']):
        n = issue['number']
        comments = gh.comments(n)
        done += finished(comments, me)
        if n in opened:
            out += running(root, n, comments, me)
            why = why_waits(gh, cfg, issue, me, held, root)
            if why and not any(r['card'] == n for r in out):
                out.append(row('waiting', n, why=why))
    out += sorted(done, key=lambda r: r['since'])[-LAST:]
    try:
        got = halts.marks(gh, cfg, root)
    except FactoryError:
        got = None
    halted = {name: why for name, (_, why) in ((got[1] if got else {}).items())}
    for name, why in (('team', runner.halted(root)), ('lander', merge_halted(root))):  # a halt only the files know
        if why and name not in halted:
            halted[name] = why
    for name, why in sorted(halted.items()):
        out.append(row('waiting', role='halt', why='the %s halt: %s' % (name, why or 'no reason was given')))
    for d in controls.details(cfg, root):
        out.append(
            row(
                'control', since=d['at'], why='%s (set by %s)' % (rosterwords.control(d['scope'], d['value']), d['who'])
            )
        )
    for name, why in controls.refused(cfg, root):
        out.append(row('ignored', why='the owner record %s was not believed: %s' % (name, why)))
    return out
