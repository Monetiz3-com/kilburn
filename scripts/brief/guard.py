"""The runner's record of the brief the reviewers were shown, and the card's brief now (the core compares the two)."""

import re

from . import signature, text

LINE = re.compile(r'^Factory brief: ([0-9a-f]{12}) \((\w+)\)\s*$')
PATHS = re.compile(r'^Paths it may change:.*$', re.M)
REASON = 'the brief changed after it was approved: it is checked again'  # what the core says when it compares


def current(body, replies='', answers=()):
    """The signature of the brief as the card has it now: the body with the sections a trusted reply supplied, its
    paths line and the owner's answers to the card's questions (the reviewers are shown them too)."""
    found = PATHS.search(body or '')
    sections = text.sections((body or '') + '\n' + (replies or ''))
    return signature.brief_sig(sections, found.group(0) if found else '', answers)


def compare(was, now):
    """What the recorded signature says of the card's brief now: 'new' when nothing was recorded (a card from before
    this existed), 'same' or 'moved'. The one question the runner and the merge job both ask; each words the answer."""
    return 'new' if was is None else 'same' if was == now else 'moved'


def line(sig, role):
    return 'Factory brief: %s (%s)' % (sig, role)


def seen(comments, runner_login):
    """The signature the newest brief line on the card names, or None when there is none. Only the kit's own accounts
    count: `runner_login` is one name or several."""
    names = {runner_login} if isinstance(runner_login, str) else set(runner_login)
    names = {(n or '').lower() for n in names} - {''}
    out = None
    for c in comments:
        m = LINE.match((c.get('body') or '').strip())
        if m and ((c.get('user') or {}).get('login') or '').lower() in names:
            out = m.group(1)
    return out
