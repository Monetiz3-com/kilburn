"""What the page says of the inbox, from the items the store reads (`inbox.store.items`): the open ones first with
their age, the ones nobody has dealt with for too long as roadblocks, and a line for the release note. The words are in
`inbox/routewords.py`; this only chooses which items and which words."""

import collections
import unicodedata

from management import readerstate

from sfk import inboxrules as rules
from sfk import leaks

from . import arrival, digest
from . import routewords as words

EXCERPT = 80
MOST = 5  # lines of one kind the page shows; the rest are counted


def excerpt(item):
    """The first line of what was said, without its quote marks, cut short, and with anything secret taken out."""
    plain = ''.join(c for c in str(item.get('words') or '') if c == '\n' or unicodedata.category(c)[0] != 'C')
    first = next((ln.lstrip('> ').strip() for ln in plain.split('\n') if ln.lstrip('> ').strip()), '')
    return (
        leaks.safe(first.replace('"', "'").replace('\u201c', "'").replace('\u201d', "'"), EXCERPT)
        if first
        else 'something without words'
    )


def stale_after(cfg):
    return cfg['inbox_stale_hours']


def oldest_first(items):
    return sorted(items, key=lambda i: -(i.get('age_hours') or 0))


def is_stale(item, cfg):
    return rules.open_item(item) and (item.get('age_hours') or 0) > stale_after(cfg)


def open_lines(items, cfg, arrivals=None):
    """One line for each open item that is not yet a roadblock, the oldest first; `arrivals` is {item number: what a yes
    would hold}."""
    said = arrivals or {}
    return [
        words.open_line(i, excerpt(i), said.get(i['n'], ''))
        for i in oldest_first(items)
        if rules.open_item(i) and not is_stale(i, cfg)
    ]


def roadblocks(items, cfg):
    """A roadblock for each open item older than the setting allows."""
    return [words.stale_line(i, excerpt(i), stale_after(cfg)) for i in oldest_first(items) if is_stale(i, cfg)]


def release_line(items, since_hours):
    """For the release note: what came in since the last release (`since_hours` ago), and where each went ('' if
    nothing came in)."""
    came = [i for i in sorted(items, key=lambda i: i.get('age_hours') or 0) if (i.get('age_hours') or 0) < since_hours]
    kinds = collections.Counter(  # no known pointer: still waiting if open, else closed (the digest reads it the same)
        words.kind_of(i.get('pointer')) or ('' if rules.open_item(i) else 'closed') for i in came
    )
    return words.came_in(kinds) if came else ''


def release_note(gh, cfg, root, old):
    """The release offer's last sentence, with its space in front: what came into the inbox since production's version
    `old` was made ('' when nothing did; with no production yet, or a version that does not resolve, every item
    counts)."""
    from datetime import datetime, timezone

    from sfk.common import git, now

    from . import store

    made = git(root, 'log', '-1', '--format=%ct', old, check=False).stdout.strip() if old else ''
    since = (now() - datetime.fromtimestamp(int(made), timezone.utc)).total_seconds() / 3600 if made else 10**9
    said = release_line(store.items(gh, cfg), since)
    return ' %s.' % said if said else ''


def lines(gh, cfg, root, rows, landed, items=None):
    """[(kind, text)] for the top of the page, the pairs `first_items` holds: the roadblocks first, then the open items
    (each change to the plan with what a yes would hold). `rows` and `landed` are the page's own; `items` are the
    store's, read here when not given."""
    if items is None:
        from . import store

        items = store.items(gh, cfg)
    arrivals = {i['n']: arrival.says(gh, cfg, root, i) for i in items if rules.open_item(i)}
    said = digest.sentence(items)  # the day's one sentence, when something came in
    unread = readerstate.line(root, sum(1 for i in items if i['state'] == 'open'))  # first: nothing is read until fixed
    shown = [
        words.at_most(x, MOST, one, many)
        for x, one, many in (
            (roadblocks(items, cfg), 'roadblock', 'roadblocks'),
            (open_lines(items, cfg, arrivals), 'open item', 'open items'),
        )
    ]
    return [('inbox', text) for text in [unread] * bool(unread) + shown[0] + shown[1] + [said] * bool(said)]
