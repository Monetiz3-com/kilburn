"""`factory report --wave N`: what a wave cost and did, computed each time from GitHub and main (and the run records
for the cost). Nothing is written anywhere: status is computed, never kept.

For each task of the wave file on main: whether it landed, was dropped, is parked or is still live, the hours from its
card to its landing, attempts and review rounds, every wait and its reason, the owner's decisions on it, and whether
main reverted it. And, from the run records when they are given, the number of agent runs and their minutes by role
(subscriptions have no bill per run, so minutes are the cost); with no records it says "not measured". A card's own
cost is read from the one record each run leaves on the card (`use.py`): runs, minutes and the tokens a tool
reported. A wave is closed when every task in it is landed, dropped, or named in the `carried` list of the next wave
file on main (which arrives through a plan pull request). No money figure is made up.
"""

import json
import os
import re
from datetime import datetime, timezone

from sfk import flow, limits, queue, tasks, use
from sfk.common import FactoryError, git

LIVE = ('open', 'not opened', 'parked', 'reverted')


def when(s):
    try:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def wave_names(root, cfg):
    """The waves on main in the one order the queue reads them (`queue.wave_order`), each once."""
    return list(dict.fromkeys(t['wave'] for t in queue.read(root, cfg)))


def next_wave(root, cfg, name):
    """The wave after `name` in that order ('' for the last)."""
    names = wave_names(root, cfg)
    return names[names.index(name) + 1] if name in names and names.index(name) + 1 < len(names) else ''


def carried_on_main(root, cfg, name):
    """The task ids the next wave file on main names as carried into it from this wave."""
    nxt = next_wave(root, cfg, name)
    raw = (
        tasks.show(root, 'refs/remotes/origin/' + cfg['main'], '%s/%s.json' % (cfg['wave_dir'].rstrip('/'), nxt))
        if nxt
        else None
    )
    try:
        carried = (json.loads(raw) if raw else {}).get('carried')
    except ValueError:
        carried = None
    return {str(i): nxt for i in carried} if isinstance(carried, list) else {}


WAITING = re.compile(r'waiting: (.+?); retry after|waited longer than \d+ minutes \((.+?)\)')


def waits_of(comments, me):
    """Every wait the runner put on the card, with its reason, once each, in the order they happened."""
    seen = []
    for c in comments:
        if ((c.get('user') or {}).get('login') or '').lower() != str(me).lower():
            continue
        for m in WAITING.finditer(c.get('body') or ''):
            why = (m.group(1) or m.group(2)).strip()
            if why not in seen:
                seen.append(why)
    return seen


def number_at(root, cfg, command, sha):
    """The first number the measure's command prints in a clean checkout of `sha`, or why it could not be read."""
    from sfk import release

    try:
        r = release.run_at(root, cfg, sha, command, {'PATH': os.environ.get('PATH', '')})
    except (FactoryError, OSError) as e:
        return 'not measured: %s' % e
    m = re.search(r'-?\d+(?:\.\d+)?', r.stdout or '')
    return float(m.group(0)) if r.returncode == 0 and m else 'not measured: the command printed no number'


def measure(root, cfg, spec, landed_shas):
    """The number the wave is meant to move, before its first landing and now ('not measured' says why when it cannot
    be read, and with no measure named there is nothing to show)."""
    if not isinstance(spec, dict) or not all(isinstance(spec.get(k), str) for k in ('name', 'command', 'target')):
        return None
    ref = 'refs/remotes/origin/' + cfg['main']
    order = git(root, 'rev-list', '--first-parent', '--reverse', ref, check=False).stdout.split()
    firsts = [order.index(s) for s in landed_shas if s in order]
    out = {'name': spec['name'], 'target': spec['target'], 'before': 'not yet: nothing of this wave has landed'}
    if firsts:
        out['before'] = number_at(root, cfg, spec['command'], order[min(firsts)] + '^')
    out['after'] = number_at(root, cfg, spec['command'], ref)
    return out


def cost(records):
    if records is None:
        return 'not measured: no run records were given'
    if records.verify():  # a reader that skips what it cannot read must not be handed a damaged chain
        return 'not measured: chain: broken (run `factory records verify`)'
    out = {}
    for e in records.entries():
        if e.get('kind') != 'run':
            continue
        body = e.get('data') or e.get('body') or {}
        row = out.setdefault(body.get('role') or 'unknown', {'runs': 0, 'minutes': 0.0})
        row['runs'] += 1
        row['minutes'] = round(row['minutes'] + float(body.get('seconds') or 0) / 60, 1)
    return out or 'not measured: no run minutes were recorded'


def card_cost(comments, me):
    """What one card's agent runs took, from the one record each run leaves on its card (a comment by the runner's
    account, `use.LINE`): runs, minutes, and the tokens the tools reported (None when no run reported any)."""
    said = [m for m in (use.LINE.match((c.get('body') or '').strip()) for c in comments if _by(c, me)) if m]
    tokens = sum(int(m.group(2)) for m in said)
    return {'runs': len(said), 'minutes': round(sum(float(m.group(3)) for m in said), 1), 'tokens': tokens or None}


def _by(comment, me):
    return ((comment.get('user') or {}).get('login') or '').lower() == me.lower()


def build(root, cfg, gh, wave, records=None):
    name = 'wave-%s' % wave if str(wave).isdigit() else str(wave)
    items = [t for t in queue.read(root, cfg) if t['wave'] == name]
    if not items:
        raise FactoryError('there is no wave %s on main (%s)' % (wave, name))
    ref = 'refs/remotes/origin/' + cfg['main']
    landed = tasks.landed(root, ref)
    cards, carried = queue.opened(gh, cfg), carried_on_main(root, cfg, name)
    reverted = tasks.reverted(root, ref)
    me = cfg['accounts'].get('runner') or ''
    rows = []
    for t in sorted(items, key=lambda x: x['id']):
        card = cards.get(t['key'])
        row = {'id': t['id'], 'title': t.get('title') or '', 'card': card['number'] if card else None}
        if t['id'] in carried:
            row['state'] = 'carried to %s' % carried[t['id']]
        elif not card:
            row['state'] = 'not opened'
        else:
            n = card['number']
            _, st = flow.read_state(gh.comments(n), me)
            labels = flow.label_names(card)
            if str(n) in landed:
                row['state'] = 'landed'
            elif str(n) in reverted or t['id'] in reverted:
                row['state'] = 'reverted'  # main took it back: it is not done
            elif card.get('state') == 'closed' and 'dropped' in labels:
                row['state'] = 'dropped'
            elif st.get('parked') or flow.stage_of(card) == 'human':
                row['state'] = 'parked'
            else:
                row['state'] = 'open'
            row.update(
                attempts=st.get('fails', 0) + st.get('spec_fails', 0),
                review_rounds=st.get('rounds', 0) + st.get('spec_rounds', 0),
                decisions=[{'choice': r.get('choice'), 'at': r.get('at')} for r in st.get('releases') or []],
                waits=waits_of(gh.comments(n), me),
                reverted=str(n) in reverted or t['id'] in reverted,
            )
            spent = card_cost(gh.comments(n), me)
            if spent['runs']:
                row['cost'] = spent
            if row['state'] == 'landed':
                start = when(card.get('created_at'))
                end = git(root, 'log', '-1', '--format=%ct', landed[str(n)], check=False).stdout.strip()
                row['hours'] = round((int(end) - start) / 3600, 1) if start and end else None
        rows.append(row)
    live = [r['id'] for r in rows if r['state'] in LIVE]
    mine = [landed[str(r['card'])] for r in rows if r['state'] == 'landed' and str(r['card']) in landed]
    return {
        'wave': name,
        'tasks': rows,
        'cost': cost(records),
        'measure': measure(root, cfg, limits.wave_file(root, cfg, ref, name).get('measure'), mine),
        'closed': not live,
        'live': live,
    }


def summaries(root, cfg, gh):
    """One line of numbers per wave on main, for the page: computed now, from the same facts as the report."""
    try:
        names = wave_names(root, cfg)
    except FactoryError:
        return []
    out = []
    for name in names:
        rep = build(root, cfg, gh, name)
        count = {}
        for r in rep['tasks']:
            key = r['state'].split(' ')[0]
            count[key] = count.get(key, 0) + 1
        out.append(
            {
                'wave': name,
                'closed': rep['closed'],
                'tasks': count,
                'cost': 'not measured' if isinstance(rep['cost'], str) else 'measured',
            }
        )
    return out


def run(root, cfg, gh, wave, records=None, out=print):
    rep = build(root, cfg, gh, wave, records)
    for r in rep['tasks']:
        out(
            '%s%s: %s%s'
            % (
                r['id'],
                ' ' + r['title'] if r.get('title') else '',
                r['state'],
                ' (card #%d)' % r['card'] if r['card'] else '',
            )
        )
        if 'attempts' in r:  # a card that was opened
            c = r.get('cost')
            used = (
                ', %.1f agent minutes, %s'
                % (c['minutes'], '{:,} tokens'.format(c['tokens']) if c['tokens'] else 'tokens not reported')
                if c
                else ''
            )
            out(
                '  cost: %d attempt%s, %d review round%s%s%s'
                % (
                    r['attempts'],
                    '' if r['attempts'] == 1 else 's',
                    r['review_rounds'],
                    '' if r['review_rounds'] == 1 else 's',
                    ', %s hours' % r['hours'] if r.get('hours') is not None else '',
                    used,
                )
            )
        for w in r.get('waits') or []:
            out('  waited: %s' % w)
    m = rep.get('measure')
    if m:
        out('measure %s: before %s, after %s (target %s)' % (m['name'], m['before'], m['after'], m['target']))
    out('cost: %s' % (rep['cost'] if isinstance(rep['cost'], str) else json.dumps(rep['cost'], sort_keys=True)))
    out('wave %s is %s' % (rep['wave'], 'closed' if rep['closed'] else 'open: ' + ', '.join(rep['live']) + ' not done'))
    return rep
