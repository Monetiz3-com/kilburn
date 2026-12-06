"""A day's limit of use per model family.

The kit cannot see what a subscription costs, so the limit is in what it can see: the tokens a model tool reports and
the minutes an agent ran. The owner sets `day_limit_tokens` and `day_limit_minutes` per family (the family a model
entry names, like `claude`); a tool that reports no tokens is held by minutes. Each finished run leaves one record on
its card, a comment by the runner's account (`Factory use: <family> <tokens> tokens <minutes> min`; the tokens are
`unknown` when the tool reported none, which is not zero); the last day's use
is the sum of those comments, read from GitHub, so no file on one machine decides it, and a card cost reads the same
records. A family that has reached a limit has no new run started until enough of its use is a day old; runs that
already started finish. The page says so in plain words."""

import re
from datetime import timedelta

from . import flow
from .common import fmt, now

LINE = re.compile(r'^Factory use: (\S+) (\d+|unknown) tokens (\d+(?:\.\d+)?) min$')
DAY = timedelta(days=1)


def record(gh, n, family, tokens, minutes):
    """Leave the run's use on its card (`unknown` tokens when the tool reported none: not the same as none used)."""
    gh.comment(
        n, 'Factory use: %s %s tokens %.1f min' % (family, 'unknown' if tokens is None else int(tokens), minutes)
    )


KEYS = {'tokens': 'day_limit_tokens', 'minutes': 'day_limit_minutes'}


def limits(cfg, kind):
    """{family: limit} of the positive numbers the owner set for `kind` ('tokens' or 'minutes')."""
    raw = cfg.get(KEYS[kind]) or {}
    return {k: v for k, v in raw.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0}


def problems(cfg):
    """Plain-words problems with the two settings: a limit is a number above zero, named by a family the models have."""
    models = cfg.get('models') if isinstance(cfg.get('models'), dict) else {}
    out, known = [], {m.get('family') for m in models.values() if isinstance(m, dict)}
    for kind in ('tokens', 'minutes'):
        raw = cfg.get(KEYS[kind]) or {}
        if not isinstance(raw, dict):
            continue
        for fam, v in raw.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                out.append('%s.%s must be a number above zero, not %r' % (KEYS[kind], fam, str(v)[:30]))
            elif fam not in known:
                out.append('%s names the family %r, which no model of this project has' % (KEYS[kind], str(fam)[:30]))
    return out


def used(gh, cfg, me):
    """[(time, family, tokens, minutes, unknown)] of the last day, from the runner's own comments on the cards;
    `unknown` is True for a run whose tool reported no tokens (its tokens are then 0 here)."""
    cutoff = now() - DAY
    cards = [i['number'] for i in gh.issues_all(cfg['label'])]
    out = []
    for comments in gh.comments_by_number(cards, since=fmt(cutoff)).values():
        for c in comments:
            m = LINE.match((c.get('body') or '').strip())
            if m and (c.get('user') or {}).get('login') == me:
                try:
                    when = flow._time(c.get('created_at') or '')
                except ValueError:
                    continue
                if when > cutoff:  # tokens the tool did not report count nothing to a token limit: its minutes hold it
                    out.append(
                        (
                            when,
                            m.group(1),
                            int(m.group(2)) if m.group(2).isdigit() else 0,
                            float(m.group(3)),
                            m.group(2) == 'unknown',
                        )
                    )
    return sorted(out)


def holds(gh, cfg, me):
    """{side: {'why': 'day limit', 'until', 'family', 'what'}} for the sides whose family has reached a limit: `until`
    is when enough of its use is a day old, `what` says which limit and the use in words. {} when no limit is set."""
    by = {'tokens': limits(cfg, 'tokens'), 'minutes': limits(cfg, 'minutes')}
    if not (by['tokens'] or by['minutes']):
        return {}
    rows, out = used(gh, cfg, me), {}
    for side, model in sorted((cfg.get('models') or {}).items()):
        fam = (model or {}).get('family')
        mine = [r for r in rows if r[1] == fam]
        for i, kind in enumerate(('tokens', 'minutes')):
            limit = by[kind].get(fam)
            total = sum(r[2 + i] for r in mine)
            if not limit or total < limit:
                continue
            left, until = total, None
            for r in mine:  # the use that is oldest becomes a day old first
                left -= r[2 + i]
                if left < limit:
                    until = fmt(r[0] + DAY)
                    break
            held = {'why': 'day limit', 'until': until or fmt(now() + DAY), 'family': fam}
            held['what'] = '%s %s used in the last day, and the limit is %s' % (
                format(round(total), ','),
                kind,
                format(round(limit), ','),
            )
            if side not in out or held['until'] > out[side]['until']:
                out[side] = held
    return out


def blind(gh, cfg, me):
    """[sentence] for each family with a day limit in tokens only whose tools reported no tokens in the last day: such a
    limit counts nothing for it, so only a limit in minutes can hold it."""
    tokens, minutes = limits(cfg, 'tokens'), limits(cfg, 'minutes')
    if not tokens:
        return []
    unknown = {}
    for _, family, _, _, none in used(gh, cfg, me):
        unknown[family] = unknown.get(family, 0) + none
    return [
        "%s's tool reported no tokens in %d run%s: a limit in tokens (day_limit_tokens) cannot hold it; a limit in "
        'minutes (day_limit_minutes) can' % (family, n, '' if n == 1 else 's')
        for family, n in sorted(unknown.items())
        if n and family in tokens and family not in minutes
    ]
