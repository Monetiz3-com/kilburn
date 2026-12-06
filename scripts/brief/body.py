"""The body of a card the queue wrote: a stamp that says whose words it still is, and what to do with it when the task
it came from changes."""

import hashlib
import re

MARK = re.compile(r'<!-- factory-body: ([0-9a-f]{12}) -->\s*$')


def _digest(text):
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]


def stamp(text):
    """The text with a closing mark that names it: a body that still matches its mark is the queue's own, unedited."""
    return text + '<!-- factory-body: %s -->\n' % _digest(text)


def unedited(body):
    m = MARK.search(body or '')
    return bool(m) and _digest(body[: m.start()]) == m.group(1)


def how(old, new, before):
    """What the queue does with an open card's body, given what it holds now (`old`), what the task renders to now
    (`new`) and what the task rendered to before the sections of this version (`before`, which carries no mark):
    '' to leave it, 'rewrite' for a body that is the queue's own and unedited, 'upgrade' for a card from before the
    marks whose body is exactly what the queue wrote then (only sections are added: nothing else is read as changed)."""
    old = old or ''
    if old == new:
        return ''
    if MARK.search(old):
        return 'rewrite' if unedited(old) else ''
    return 'upgrade' if old.strip() == before.strip() else ''
