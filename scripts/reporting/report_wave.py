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
import re
from collections import Counter
from datetime import datetime, timezone

from goalcheck import delivered as goal_delivered
from goalcheck import goalread
from planning.landing import delivered, pick_pr
from planning.wavefacts import card_waves, cost, measure, verdict

from sfk import flow, limits, queue, tasks, use
from sfk.common import FactoryError, git

LIVE = ('open', 'not opened', 'parked', 'reverted')
ORDER = (
    'landed',
    'dropped',
    'carried',
    'parked',
    'reverted',
    'open',
    'unopened',
)  # the states shown first, in this order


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


def card_cost(comments, me):
    """What one card's agent runs took, from the one record each run leaves on its card (a comment by the runner's
    account, `use.LINE`): runs, minutes, the tokens the tools reported (None when no run reported any) and how many
    runs reported none (`unknown`, never counted as zero)."""
    said = [m for m in (use.LINE.match((c.get('body') or '').strip()) for c in comments if _by(c, me)) if m]
    tokens = sum(int(m.group(2)) for m in said if m.group(2).isdigit())
    unknown = sum(1 for m in said if m.group(2) == 'unknown')
    return {
        'runs': len(said),
        'minutes': round(sum(float(m.group(3)) for m in said), 1),
        'tokens': tokens or None,
        'unknown': unknown,
    }


def tokens_said(c):
    """The tokens of a card's cost in words: `12,000 tokens`, `12,000 tokens + unknown` when some runs reported none,
    `tokens unknown` when every run's was unknown, and `tokens not reported` when none was ever said."""
    if not c['tokens']:
        return 'tokens unknown' if c.get('unknown') else 'tokens not reported'
    return '{:,} tokens'.format(c['tokens']) + (' + unknown' if c.get('unknown') else '')


def _by(comment, me):
    return ((comment.get('user') or {}).get('login') or '').lower() == me.lower()


def build(root, cfg, gh, wave, records=None, measured=True, why=None):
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
    ledger = cost(records, card_waves(gh, cfg), name) if records is not None else cost(None)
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
            if row['state'] == 'open':  # a pull request merged into another branch is not a landing: the row says so
                merged = pick_pr([p for p in gh.prs_for_branch(flow.branch(n)) if p.get('merged_at')])
                said = delivered(merged, cfg) if merged else ('yes', '')
                row['note'] = said[1] * (said[0] == 'no')
            spent = card_cost(gh.comments(n), me)
            if spent['runs']:
                row['cost'] = spent
            if row['state'] == 'landed':
                start = when(card.get('created_at'))
                end = git(root, 'log', '-1', '--format=%ct', landed[str(n)], check=False).stdout.strip()
                row['hours'] = round((int(end) - start) / 3600, 1) if start and end and int(end) >= start else None
        rows.append(row)
    if any(r['state'] in ('not opened', 'open') for r in rows):  # why a task waits: one reading, for every row
        why = queue.waiting_reasons(root, cfg, gh) if why is None else why  # one reading for the report, or the page's
        for r, t in zip(rows, sorted(items, key=lambda x: x['id'])):
            r['why'] = why.get(t['key'], '') * (r['state'] in ('not opened', 'open'))
    live = [r['id'] for r in rows if r['state'] in LIVE]
    mine = [landed[str(r['card'])] for r in rows if r['state'] == 'landed' and str(r['card']) in landed]
    m = measure(root, cfg, limits.wave_file(root, cfg, ref, name).get('measure'), mine) if measured else None
    sha = goal_delivered.of(root, cfg, rows, mine)  # the version the goal is checked on
    check = goalread.line(root, cfg, name, sha)
    measure_verdict = verdict(m) if m else None
    if check:
        goal = check + (' (the independent check on %s)' % sha[:12] if sha else '')
    else:  # the measure's word is the measure's, said as such: it is not a check of the goal
        goal = 'not checked by the kit' + (' (the measure says %s)' % measure_verdict if measure_verdict else '')
    return {
        'wave': name,
        'tasks': rows,
        'cost': ledger,
        'measure': m,
        # separate from `closed`: work done is not the goal met; the independent check of the delivered version wins
        'goal': goal,
        'measure_verdict': measure_verdict,
        'goal_note': goalread.disagreement(check, measure_verdict),  # said plainly when the two do not agree
        'delivered': sha,
        'closed': not live,
        'live': live,
    }


def summaries(root, cfg, gh, rows=None, landed=None):
    """One line of numbers per wave on main, for the page: computed now, from the same facts as the report, but not the
    measure (it runs the project's command in clean checkouts: `factory report --wave N` does that, on request)."""
    try:
        names = wave_names(root, cfg)
    except FactoryError:
        return []
    out, why = [], queue.waiting_reasons(root, cfg, gh, rows, landed) if names else {}  # once for every wave
    for name in names:
        rep = build(root, cfg, gh, name, measured=False, why=why)
        count = {}
        for r in rep['tasks']:
            key = r['state'].replace('not opened', 'unopened').split(' ')[0]
            count[key] = count.get(key, 0) + 1
        out.append(
            {
                'wave': name,
                'closed': rep['closed'],
                'goal': goalread.line(root, cfg, name, rep['delivered']),
                'tasks': count,
                'waiting': {k.split('/', 1)[-1]: v for k, v in sorted(why.items()) if k.startswith(name + '/')},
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
            used = ', %.1f agent minutes, %s' % (c['minutes'], tokens_said(c)) if c else ''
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
        if r.get('why'):
            out('  why it waits: %s' % r['why'])
        for w in r.get('waits') or []:
            out('  waited: %s' % w)
        if r.get('note'):
            out('  %s' % r['note'])
    count = Counter(r['state'].replace('not opened', 'unopened').split(' ')[0] for r in rep['tasks'])
    shown = ', '.join('%d %s' % (count[k], k) for k in sorted(count, key=lambda k: ((*ORDER, k).index(k), k)))
    out('tasks: %s (%s)' % ('closed' if rep['closed'] else 'open: ' + ', '.join(rep['live']) + ' not done', shown))
    m = rep.get('measure')
    out('goal: %s' % rep['goal'])
    if rep.get('goal_note'):
        out('  %s' % rep['goal_note'])
    out(
        'measure %s: before %s, after %s (target %s): %s'
        % (m['name'], m['before'], m['after'], m['target'], rep['measure_verdict'])
        if m
        else 'measure: none set'
    )
    out('cost: %s' % (rep['cost'] if isinstance(rep['cost'], str) else json.dumps(rep['cost'], sort_keys=True)))
    return rep
