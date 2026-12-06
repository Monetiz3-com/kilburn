"""The two lines added to the runner's own history of a card, and the one small reader of them (it is not a counter:
the count of rejected heads is read from `Factory count: rounds +1 <head>` lines by the brief package)."""

HOLD = 'Factory hold: '
ACCEPTED = 'Factory advisory: accepted '
VOID = 'Factory void: '  # the runner's line that voids what was said of a head: an earlier accept of it goes with it


def hold_line(head, guarantee):
    return '%s%s %s' % (HOLD, head, guarantee)


def accepted_line(head, kind='', who=''):
    """The owner's accept of `head`, with the slot it fills (`check:<account>` or `review:<account>`) when known."""
    return ACCEPTED + head + (' %s:%s' % (kind, who) if kind and who else '')


def read(comments, runner):
    """(holds, accepted): {(head, guarantee)} and {head: [(kind, account)]}, one for each accept of it (a bare line is
    the first reviewer's check), from the runner's own comments only."""
    holds, accepted = set(), {}
    for c in comments:
        if ((c.get('user') or {}).get('login') or '').lower() != (runner or '').lower():
            continue
        body = (c.get('body') or '').strip()
        parts = body.split()
        if body.startswith(HOLD) and len(parts) == 4:
            holds.add((parts[2], parts[3]))
        elif body.startswith(VOID) and len(parts) > 2:
            accepted.pop(parts[2], None)
        elif body.startswith(ACCEPTED) and len(parts) in (4, 5):
            kind, _, who = (parts[4] if len(parts) == 5 else 'check:').partition(':')
            accepted.setdefault(parts[3], []).append((kind, who))
    return holds, accepted
