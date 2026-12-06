"""The ledger's round lines: `Factory count: rounds +1 <head>`, one per rejected head, and the builds made. A line with
no head, as every older one is, still counts as a round in the runner's sums; it names no head here."""

import re

ROUND_KEYS = ('rounds', 'spec_rounds')
LINE = re.compile(r'^Factory count: (rounds|spec_rounds|\*) (reset|\+1)(?: ([0-9a-f]{7,40}))?\s*$')
BUILD = re.compile(r'^Factory attempt: fails \+1 \(builder, started\)')


def line(key, head=''):
    """The words of one more round (or other count) on the record, with the rejected head when it has one."""
    return 'Factory count: %s +1%s' % (key, ' ' + head if head and key in ROUND_KEYS else '')


def _mine(c, login):
    return ((c.get('user') or {}).get('login') or '').lower() == (login or '').lower()


def heads(comments, login, key='rounds'):
    """The distinct heads that were rejected since the last reset, in order, by the runner's own lines."""
    out = []
    for c in comments:
        m = LINE.match((c.get('body') or '').strip())
        if not m or not _mine(c, login) or m.group(1) not in (key, '*'):
            continue
        if m.group(2) == 'reset':
            out = []
        elif m.group(3) and m.group(3) not in out:
            out.append(m.group(3))
    return out


def counted(comments, login, head, key='rounds'):
    """True when the ledger already holds a round for this head: the write is skipped, so a crash between the ledger
    and the state cannot count it twice."""
    return head in heads(comments, login, key)


def builds(comments, login):
    """How many builds the card has had, from the runner's own attempt lines: a reset of the counters gives fresh
    attempts and never takes this back."""
    return sum(1 for c in comments if _mine(c, login) and BUILD.match((c.get('body') or '').strip()))


RECUT = re.compile(r'^Factory: the re-cut (?:began|landed) after (\d+) builds?\b')


def recut_line(made, landed=False):
    """The runner's line when a re-cut begins (or lands): how many builds the card had had before it."""
    return 'Factory: the re-cut %s after %d build%s' % ('landed' if landed else 'began', made, '' if made == 1 else 's')


def before_recut(comments, login):
    """The builds the card had had when its first re-cut began, from the runner's own line, or 0 when it was never
    re-cut: what the park calls the tries by one AI model, whether or not the re-cut landed."""
    for c in comments:
        m = RECUT.match((c.get('body') or '').strip())
        if m and _mine(c, login):
            return int(m.group(1))
    return 0
