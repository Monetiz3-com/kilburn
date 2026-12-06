"""What a wave report reads that is not about its cards: the number the wave is meant to move (its `measure`, read in a
clean checkout of the commit before the wave's first landing and of main now; the report shows both and does not
judge the target), the cards of each wave, and what the agents' runs took."""

import os
import re

from sfk.common import FactoryError, HaltedBefore, git


def number_at(root, cfg, command, sha):
    """The first number the measure's command prints in a clean checkout of `sha`, or why it could not be read."""
    from sfk import release

    try:
        r = release.run_at(
            root, cfg, sha, command, {'PATH': os.environ.get('PATH', '')}, setup=cfg.get('grade_setup_cmd') or ''
        )  # the project's own set-up first, as every other step in a clean checkout
    except HaltedBefore:
        return 'not measured: landing is halted'
    except (FactoryError, OSError) as e:
        return 'not measured: %s' % e
    if getattr(r, 'step', '') == 'setup':
        return 'not measured: the set-up command failed in a clean checkout (it runs with PATH only, no HOME)'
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


TARGET = re.compile(
    r'(?:<=|>=|\u2264|\u2265|==?|<|>|at least|at most|no more than|no less than|more than|less than|fewer than'
    r'|greater than|under|over|below|above|reach|reaches|reaching)?\s*(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)'
    r'(?:\s*%|\s*(?!(?:x|times)\b)[a-z]+)?',
    re.I,
)  # the bare forms a target is read from: a number (with a thousands comma), a sign or words that only say which side
# of it, and a percent sign or one unit word after it ("95%", "2.5 s", "500ms"); "10x" and "reduce by 5" are not read


def verdict(m):
    """`met`, `missed` or `unknown` for a measure: did the number go from `before` to the target, in the direction from
    `before`? The target is read only in a bare form (`10`, `<= 3`, `at least 10`, `under 3`, `reach 5`); any other
    text ("reduce by 5", "10x", "by Q3: 80") has no number the kit can judge, and a number that was not measured is
    unknown too, so a number never read is never called met. A target equal to `before` is met only by staying at it,
    and a number that moved from it has no direction to judge: unknown."""
    nums = [m.get(k) for k in ('before', 'after')]
    found = TARGET.fullmatch(str(m.get('target')).strip().rstrip('.').strip())
    if not found or not all(isinstance(x, float) for x in nums):
        return 'unknown'
    (before, after), target = nums, float(found.group(1).replace(',', ''))
    if target == before:
        return 'met' if after == target else 'unknown'
    return 'met' if (after >= target if target > before else after <= target) else 'missed'


def card_waves(gh, cfg):
    """{card number: wave} for the cards the queue's own accounts opened, from the `Wave task:` marker of each (a
    superseded card has the same marker as its successor, so it is in the same wave): one listing, the one
    `queue.opened` reads. A card with no marker is in no wave."""
    from sfk import queue

    ours = {gh.login().lower(), *((cfg['accounts'].get(k) or '').lower() for k in ('merger', 'runner'))} - {''}
    out = {}
    for card in gh.issues_all(cfg['label']):
        m = queue.MARK.search(card.get('body') or '')
        if m and ((card.get('user') or {}).get('login') or '').lower() in ours:
            out[card['number']] = m.group(1).split('/')[0]
    return out


def cost(records, waves=None, name=None):
    """What the agents' runs took. The wave's own runs are by role (a run is `<role>#<card>` in the records, and its
    card's marker names its wave); `this_wave` is the wave's own total (0 runs when it has none), `project` is every
    run, and `other_cards` the runs of cards that are in no wave."""
    if records is None:
        return 'not measured: no run records were given'
    if records.verify():  # a reader that skips what it cannot read must not be handed a damaged chain
        return 'not measured: chain: broken (run `factory records verify`)'
    out, total, other = {}, {'runs': 0, 'minutes': 0.0}, {'runs': 0, 'minutes': 0.0}
    for e in records.entries():
        if e.get('kind') != 'run':
            continue
        body = e.get('data') or e.get('body') or {}
        seconds = body.get('seconds')
        ok = isinstance(seconds, (int, float)) and not isinstance(seconds, bool) and 0 <= seconds < float('inf')
        minutes = seconds / 60 if ok else None  # an end before its start, or no time at all: unknown, never negative
        card = str(e.get('agent') or '').rpartition('#')[2]
        wave = (waves or {}).get(int(card)) if card.isdigit() else None
        rows = [total]
        if waves is None or wave == name:
            rows.append(out.setdefault(body.get('role') or 'unknown', {'runs': 0, 'minutes': 0.0}))
        elif wave is None:
            rows.append(other)
        for row in rows:
            row['runs'] += 1
            if minutes is None:
                row['minutes_unknown'] = row.get('minutes_unknown', 0) + 1
            else:
                row['minutes'] = round(row['minutes'] + minutes, 1)
    if not total['runs']:
        return 'not measured: no run minutes were recorded'
    if waves is None:
        return dict(out, project=total)
    mine = {'runs': sum(r['runs'] for r in out.values()), 'minutes': round(sum(r['minutes'] for r in out.values()), 1)}
    if unknown := sum(r.get('minutes_unknown', 0) for r in out.values()):
        mine['minutes_unknown'] = unknown
    return dict(out, this_wave=mine, project=total, **({'other_cards': other} if other['runs'] else {}))
