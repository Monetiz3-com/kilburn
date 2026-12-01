"""Every sentence of the inbox the owner reads. Plain words: what happened, what it means, what to do. None asks for a
secret and none uses a word that only the kit's builders know."""

import re

from sfk.words import say

# --- closing and reopening an item (close.py)


# What each kind of pointer means, in four phrases: closed with it, opened again for lack of it, not closed for lack of
# it, and where an item went (the release note). `%s` is the requirement or the card.
POINTERS = {
    'requirement': (
        'It became requirement %s in your plan',
        'The requirement it became (%s) is no longer in your plan',
        'the requirement is not in your plan',
        'became requirement %s',
    ),
    'card': ('It became card #%s', 'The card it became (#%s) is gone', 'there is no such card', 'became card #%s'),
    'answer': (
        'It was answered in the comment above',
        'The answer given to it is gone',
        'there is no answer on it from me',
        'was answered',
    ),
    'dropped': (
        'You said to drop it',
        'Your "drop it" is no longer on record',
        'you have not said to drop it',
        'was dropped by you',
    ),
}


def phrase(kind, n, ref=''):
    """Phrase `n` of a kind of pointer; '' for a pointer that is none of the four."""
    return (POINTERS.get(kind) or ('',) * 4)[n].replace('%s', ref)


def closed(kind, ref):
    """The line written on an item when it is closed: what it was closed with, in words."""
    return say(phrase(kind, 0, ref), 'So it is done and off your list', 'Nothing more is needed from you')


def reopened(kind, ref):
    """The line written on an item the machine opened again, because what it was closed with is no longer true."""
    return say(
        'I opened this again: %s' % phrase(kind, 1, ref),
        'So nothing answers it any more',
        'Say what you want done with it, or drop it',
    )


def not_closed(kind):
    """Why the machine would not close an item: what it was to be closed with is not true."""
    return say(
        'I did not close this item: %s' % (phrase(kind, 2) or 'it was not told what the item became'),
        'An item stays open until something real answers it',
        'It stays on your list',
    )


# --- what the page says of the inbox (pagelines.py)


def when(age_hours):
    """How long ago, as the owner reads it: today, or a number of days."""
    days = int(age_hours // 24)
    return 'today' if days < 1 else '1 day ago' if days == 1 else '%d days ago' % days


def who(provenance):
    """Who said it. Only what the owner's own account wrote is said to be the owner's: nothing else is "you said"."""
    return {
        'owner': 'You said',
        'relayed': 'An assistant passed on',
        'not confirmed': 'Someone wrote, not yet confirmed as you',
    }.get(provenance, 'Someone wrote, not yet confirmed as you')


def waits(item):
    """(what an open item waits for, what the owner does about it)."""
    if item.get('run'):  # a run's question
        return 'your answer', 'Answer it on this page'
    if item.get('state') == 'waiting':
        return 'your yes or no on what the machine proposes', 'Say yes or drop it on this page'
    return 'the machine to read it', 'Nothing is needed from you yet'


def open_line(item, excerpt, arrival=''):
    """One open item for the top of the page, in three sentences: when, who and what; what it waits for and, for a
    change to the plan, what it would hold; and what the owner does."""
    wait, todo = waits(item)
    return say(
        '%s (%s): "%s"' % (when(item.get('age_hours') or 0), who(item.get('provenance')), excerpt),
        'It waits for %s%s' % (wait, '; ' + arrival if arrival else ''),
        todo,
    )


def stale_line(item, excerpt, hours):
    """A roadblock: an item nobody has dealt with for longer than the owner allowed."""
    return say(
        '"%s" has waited more than %d hours for %s' % (excerpt, hours, waits(item)[0]),
        'Nothing is lost, but nothing happens to it until it is dealt with',
        'Open the inbox on this page and decide it, or drop it',
    )


WENT = (  # where an item went, for the release note, by kind of pointer: one, and more than one (counts, never words)
    ('requirement', 'became a requirement', 'became requirements'),
    ('card', 'became a card', 'became cards'),
    ('answer', 'was answered', 'were answered'),
    ('dropped', 'was dropped by you', 'were dropped by you'),
    ('', 'is still waiting', 'are still waiting'),
    ('closed', 'closed otherwise', 'closed otherwise'),
)


def at_most(lines, most, one, many):
    """`lines` cut to the first `most`, with a last line that counts the rest ("and 1 more open item", "and 7 more open
    items")."""
    n = len(lines) - most
    return lines if n <= 0 else lines[:most] + ['and %d more %s' % (n, one if n == 1 else many)]


def kind_of(pointer):
    """What a pointer says an item became, read one way by the digest and the release note: `requirement`, `card`,
    `answer` (`answer:` or `note:`), `dropped` (anything that starts with that word), else ''."""
    head = (pointer or '').partition(':')[0]
    if head.startswith('dropped'):
        return 'dropped'
    return {'note': 'answer'}.get(head, head) if head in ('requirement', 'card', 'answer', 'note') else ''


def number_of(pointer):
    """The number in a pointer (`card:12`, `requirement:R-41`), 0 when it has none: what it is sorted by."""
    found = re.search(r'\d+', (pointer or '').partition(':')[2])
    return int(found[0]) if found else 0


def came_in(counts):
    """The release note's sentence: how many things came in since the last release and where each went, in counts. What
    anyone wrote is never in it: the owner reads this beside the offer to promote."""
    n = sum(counts.values())
    parts = ['%d %s' % (counts[k], one if counts[k] == 1 else many) for k, one, many in WENT if counts.get(k)]
    return 'Since the last release %s: %s' % (
        '1 thing came in' if n == 1 else '%d things came in' % n,
        ', '.join(parts),
    )


# --- what an arriving item holds, and what does not agree (arrival.py)


def _list(numbers):
    numbers = sorted(numbers)
    return 'card #%d' % numbers[0] if len(numbers) == 1 else 'cards %s' % ', '.join('#%d' % x for x in numbers)


def arrival(reqs, held, carry):
    """What a proposal about requirements would do to the cards that are being built, said before the owner says yes."""
    about = ' and '.join(reqs) if reqs else 'this'
    if not held:
        now = 'No card is building %s, so none would stop' % about
    else:
        now = '%s builds %s and may need its spec looked at again' % (_list(held).capitalize(), about)
    rest = '%s would carry on' % _list(carry) if carry else 'no other card is being built'
    return '%s; %s' % (now, rest)


def side_by_side(req, a, b):
    """Two open items that do not agree about one requirement, or one against what the plan says."""
    return say(
        'These two do not agree about %s: "%s" and "%s"' % (req, a, b),
        'I changed nothing and I closed neither: both stay as they are until you decide',
        'Drop the one you do not want; the other can then go ahead',
    )


def against_plan(req, said, line):
    return say(
        '"%s" does not agree with %s in your plan: "%s"' % (said, req, line),
        'I changed nothing: the plan still says what it said',
        'Say yes to change the requirement, or drop what came in',
    )


# --- routing a confirmed item (route.py)


def not_pressed():
    return say(
        'This item was not used: you have not said yes to it',
        'Nothing in the inbox changes your plan or your team until you do',
        'Say yes on this page when you want it done',
    )


def not_usable(why):
    return say(
        'This item was not used: %s' % why,
        'Nothing was changed and the item is still open',
        'Drop it, or say it again in other words',
    )


def routed(req, pr):
    return say(
        'I opened plan change #%s for %s' % (pr, req),
        'Your plan changes only when you approve that change',
        'Approve it on this page when you are ready; this item closes by itself once it is in your plan',
    )


def plan_waits(why):
    return say(
        'This item waits: %s' % why,
        'It is not lost and it is still open',
        'Nothing is needed from you; I try again by myself',
    )


def answered(text):
    return say(
        'Here is the answer: %s' % text,
        'It comes from your plan and your documents, not from a change',
        'Say if you want something changed',
    )


def waits_for_controls():
    return say(
        'This is an instruction to your team, and the controls that carry it out are not on this project yet',
        'Nothing was changed and the item is still open',
        'It waits; I will tell you here when the controls are there',
    )


NEW_REQUIREMENT_WHY = 'it came in through the inbox; the planner cuts its tasks next'
