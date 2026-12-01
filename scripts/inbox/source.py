"""The inbox item a card came from: the item that was closed with the card as its pointer (`card:<n>`)."""

from . import store


def of_card(gh, cfg, n):
    """`inbox/<item>` for card #n, or '' when no inbox item became it (or the inbox cannot be read)."""
    try:
        rows = store.items(gh, cfg)
    except Exception:  # noqa: BLE001  (the name of a run's source is never a reason for the run not to start)
        return ''
    return next(('inbox/%d' % r['n'] for r in rows if r['pointer'] == 'card:%d' % n), '')


def open_lines(sign_in, cfg):
    """One plain line for each inbox item still open, for a hand-over: its number, what kind, where it stands and how
    old, and no word of what was said (those words are untrusted and may hold anything). `sign_in` is a way to get the
    GitHub reader; none of it working means no lines."""
    try:
        rows = store.items(sign_in(), cfg)
    except Exception:  # noqa: BLE001  (a hand-over is written without GitHub too)
        return []
    kinds, stands = {'question': 'a question an agent asked'}, {'waiting': 'proposed, waits for the owner'}
    return [
        '- item %d: %s, %s, %d hours old'
        % (r['n'], kinds.get(r['kind'], 'something said'), stands.get(r['state'], 'not looked at yet'), r['age_hours'])
        for r in rows
        if r['state'] != 'closed'
    ]
