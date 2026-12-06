"""Replacing a task. The plan key `replaces` names the key (wave/id) of the task a task replaces or continues; the end
of that chain is the goal's root. `problems` is what the plan check says about the links in a plan, `failed` counts the
cards of a goal that ended without landing, and `limit_reached` says whether a goal has spent the replans the owner
allowed. All of it is pure: the caller reads the plan and the cards."""

import re

CHAIN_MAX = 10
LINE = re.compile(r'^Factory count: goal_(more|drop) \+1\s*$')  # the runner's own line on a goal's newest card

# How a card ended, and whether it counts as a failed candidate of its goal. A reason that is not in the table does
# not count (the queue then does not hold a goal for a reason nobody classed); `tests/test_a4_goal_replans.py` keeps
# the table whole against the reasons the runner writes.
COUNTS = {
    'attempts': True,  # parked out of attempts (the card has no `parked_why`: `flow.out_of_attempts` says so)
    'verdicts': True,  # parked at the limit of review verdicts
    'closed': True,  # the card itself closed by hand
    'done_not_on_main': True,  # closed as done by the factory, its change not on main
    'dropped': True,  # dropped by the owner's own decision
    'pr_closed_awaiting': False,  # a pull request was closed and the card waits for the owner: not a failure yet
    'plan_change': False,  # sent back by a changed requirement: the same card reopens, the same candidate
    'wait': False,
    'arrangement': False,
    'blocked': False,
    'plan': False,
    'unguarded': False,
    'planless': False,  # the card's task is not found in the plan on main: nothing was built to the task, so no count
    'advisory': False,
    'inherited': False,
    'readback': False,  # a read-back that named callers the code does not show: the owner decides
    'dropped_dep': False,
    'human_why': False,  # sorted again or sent to a person, who is told why
    'refused_lines': False,  # parked after its changes were refused
    'unclassed': False,  # waits for a person for a reason nobody classed
    'landed': False,
    'live': False,
}
PARKED = {'closed': 'pr_closed_awaiting'}  # `parked_why` values whose row is named otherwise; the rest name their row


def root_of(key, links, kept=None):
    """(root, problem): follow `links` ({key: the key it replaces}) from `key`. `kept` is {key: the goal root its card
    recorded}: a card that has one ends the walk, so a task taken out of the plan does not lose its goal. problem is ''
    or why the chain fails."""
    kept, seen = kept or {}, [key]
    while seen[-1] not in kept and links.get(seen[-1]):
        nxt = links[seen[-1]]
        if nxt in seen:
            return seen[-1], 'a cycle of replaces: %s' % ' -> '.join(seen + [nxt])
        seen.append(nxt)
        if len(seen) - 1 > CHAIN_MAX:
            return nxt, 'a chain of replaces longer than %d' % CHAIN_MAX
    return kept.get(seen[-1], seen[-1]), ''


def parked_end(state, n, cfg):
    """How a card that waits for a person ended, as a key of COUNTS, from its own state (the order of
    `flow.park_reason`). A reason the runner writes names its row; with none, out of attempts is `attempts` and a
    reason in words (`human_why`, `refused_lines`) is not a failure."""
    from sfk import flow

    why = state.get('parked_why') or ''
    if why:  # a reason the runner writes; `verdicts` is reserved for the review-verdict limit, which nothing writes yet
        end = PARKED.get(why, why)
        return end if end in COUNTS and end != 'verdicts' else 'unclassed'
    if state.get('parked') in flow.SIDES and flow.out_of_attempts(state, n, cfg, state['parked']):
        return 'attempts'
    return 'human_why' if state.get('human_why') else 'refused_lines' if state.get('refused_lines') else 'unclassed'


def problems(tasks, base, line_of, notes, cards=None):
    """['path:line: ...'] for the links of a plan, and a note for a link whose two tasks share no requirement.
    `tasks` is [(path, task dict)] of the wave files, `base` the wave folder with its slash, `cards` the set of keys
    that have a card, or None when the cards cannot be read (a key that is not in the plan is then only noted)."""
    keyed = [(p, t, '%s/%s' % (p[len(base) : -len('.json')], t.get('id'))) for p, t in tasks]
    by_key = {k: t for _, t, k in keyed}
    links = {k: t['replaces'] for _, t, k in keyed if isinstance(t.get('replaces'), str)}
    out = []
    for path, t, key in keyed:
        if 'replaces' not in t:
            continue
        at, link = '%s:%d: task %s' % (path, line_of(path, t.get('id')), t.get('id')), t['replaces']
        if not isinstance(link, str) or not link.strip() or ' ' in link or '/' not in link:
            out.append('%s has a "replaces" that is not the key of a task (wave/id, as w1/a)' % at)
        elif link not in by_key and cards is not None and link not in cards:
            out.append('%s replaces %s, which is neither a task of the plan nor a task with a card' % (at, link))
        elif link not in by_key and cards is not None and link in cards:
            continue  # a task taken out of the plan after a card was opened for it
        elif link not in by_key:
            notes.append('%s replaces %s, which is not in the plan: it must be a task that has a card' % (at, link))
        elif key in links:
            problem = root_of(key, links)[1]
            if problem:
                out.append('%s: %s' % (at, problem))
            old, new = by_key[link].get('requirements') or [], t.get('requirements') or []
            if old and new and not set(old) & set(new):
                notes.append('%s replaces %s and shares no requirement with it' % (at, link))
    return out


def failed(cards):
    """The numbers of the cards that failed, once each. `cards` is [{'number': n, 'end': how it ended}]."""
    return sorted({c['number'] for c in cards if COUNTS.get(c['end'])})


def limit_reached(failed_cards, replans_max, allowance=0):
    """True when a goal has had one failed candidate more than the replans allowed: `replans_max` of 0 is off. The first
    candidate is the goal's own card, so `replans_max` replans mean `replans_max` + 1 candidates."""
    return replans_max > 0 and len(failed_cards) > replans_max + allowance


def end_of(issue, delivered, parked=''):
    """How a card ended, as a key of COUNTS. `parked` is '' for a card that does not wait for a person, else why it
    waits (the `parked_why` of its state, 'attempts' when it has none)."""
    labels = {(lb if isinstance(lb, str) else lb.get('name', '')) for lb in issue.get('labels') or []}
    if delivered:
        return 'landed'
    if issue.get('state') == 'closed':
        return 'dropped' if 'dropped' in labels else 'done_not_on_main' if 'stage/done' in labels else 'closed'
    return parked or 'live'


def standing(comments, kit):
    """(`goal_more` lines, whether a `goal_drop` line stands) among the comments on one card by the kit's own accounts
    (`kit` is a set of lower-case logins: the owner's press is written by the machine's account and read by the
    runner's, so both count; an agent's never does). The lines are not counters of the card: a release that starts the
    counters afresh leaves them alone."""
    mine = [
        LINE.match((c.get('body') or '').strip())
        for c in comments
        if (c.get('user') or {}).get('login', '').lower() in kit
    ]
    kinds = [m.group(1) for m in mine if m]
    return kinds.count('more'), 'drop' in kinds


def lookalike(task, others):
    """The key of a task in `others` ({key: task}) whose title or paths `task` repeats, or ''; for a task that does not
    say `replaces`."""
    return next(
        (k for k, o in others.items() if o.get('title') == task.get('title') or o.get('paths') == task.get('paths')), ''
    )
