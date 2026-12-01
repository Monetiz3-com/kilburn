"""The lines `factory status` prints about the agents' slots: how many run of how many may, what runs and which cards
wait and why. It reads what the budget keeps and decides nothing: the count of slots is `sfk/budget.py`'s."""

from pathlib import Path

from sfk.budget import _read, capacity, host, running


def report(cfg, root, h=None):
    """Lines for `factory status`: the slot count and what binds it, what runs, and which cards wait and why."""
    d = Path(root) / '.factory' / 'slots'
    run = running(d)
    enforced = _read(d / 'capacity.json')  # what the runner enforces, measured at its last tick
    why = enforced.get('why') if h is None and isinstance(enforced.get('why'), str) else None
    if why is None:
        why = capacity(cfg, h or host(cfg, root))[2]
    lines = ['agents: %d running of %s' % (len(run), why)]  # the sentence an owner reads is `sentence`, on the page
    for s in run:
        lines.append('  running #%s %s since %s' % (s.get('card'), s.get('role'), s.get('since')))
    busy = {str(s.get('card')) for s in run}
    for card, w in sorted(_read(d / 'waiting.json').items()):
        if card not in busy and isinstance(w, dict):
            lines.append('  waiting #%s %s since %s: %s' % (card, w.get('role'), w.get('since'), w.get('why')))
    return lines
