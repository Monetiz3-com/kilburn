"""`factory status` after its table: everything that waits for the owner, each with the line to type, from the same
facts the page is drawn from (so a page that is short or cut hides nothing from the terminal)."""

import re

from sfk import page


def _typed(press):
    """The words that make one line to type unique: its item and its version."""
    return (re.search(r'approve-local --item \S+ --version \S+', press) or [press])[0]


def lines(gh, cfg, root):
    """['Waiting for you:', one line for each item or card, ...], or ['Nothing waits for you.']."""
    _, data = page.compute(root, cfg, gh, {'failing': [], 'ok': True})
    out = [
        '- %s: %s' % (i.get('title') or i['item'], ' '.join(str(i.get('sentence') or '').split()))
        for i in data['waiting']
    ]
    seen = ' '.join(out)
    out += [  # a card whose line an item above already holds is not said twice
        '- #%d: %s' % (c['n'], ' '.join(c['press'].split()))
        for c in data['cards']
        if 'approve-local' in c.get('press', '') and _typed(c['press']) not in seen
    ]
    return ['Waiting for you:'] + out if out else ['Nothing waits for you.']
