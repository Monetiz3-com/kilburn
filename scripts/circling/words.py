"""What an owner reads when the same failure has come up on several cards: what happened, what it means, what to do."""

from sfk import words

RUNNER = (
    'the kit'  # who closed the repair card when the account the kit runs as did: it lifts nothing, whoever else it is
)


def held(text, cards, hours, repair=None, closer='', until=None):
    """Why new builds wait: the same failure on several cards within `hours`, and what lifts the wait."""
    nth = ' #%s' % repair if repair and repair > 0 else ''
    return words.say(
        'The same failure came up on %d cards within %d hours (%s): %s'
        % (
            len(cards),
            hours,
            ', '.join('#%s' % c for c in sorted(cards, key=int)),
            'the line is in the repair card%s' % nth if nth else 'its line is on each card',
        ),
        'It is probably one cause and not the cards, so no new build starts until it is found; running ones go on',
        (  # a repair card closed by anyone but the owner (the merge job, when the fix landed) lifts nothing
            'The repair card%s was closed by %s, which does not lift the hold: it ends by itself at %s, or sooner if '
            'you reopen that card and close it yourself' % (nth, closer, until.astimezone().strftime('%H:%M on %d %b'))
            if closer and until and closer != RUNNER
            else 'The fix landed; the hold ends by itself at %s, or when you reopen that card and close it yourself'
            % until.astimezone().strftime('%H:%M on %d %b')
            if closer and until
            else 'Fix the cause (one repair card%s was opened for it); the wait ends by itself when the failure stops '
            'coming, or when you close that card' % nth
        ),
    )


def repair(cards):
    """The repair card's goal, in the kit's own words: nothing a test printed is part of it."""
    return (
        'The same failure came up on cards %s. It is probably one cause, so this card is opened to find it, and no new '
        'build starts until it is gone or the owner closes this card.'
        % ', '.join('#%s' % c for c in sorted(cards, key=int))
    )


def lost(kind):
    """What the owner reads when a piece only this computer held is gone: what happened, what it means, what to do."""
    what, means, todo = {
        'terms': (
            "This computer no longer has the file of the owner's private words",
            'The scan for leaks now knows fewer words and says nothing about it',
            'Put the file back from your own copy, or make it empty if there are to be none',
        ),
        'approvals': (
            "This computer no longer has the owner's approval records",
            'Approvals given before are not seen, so work that waited on them waits again',
            "Put the records folder back from the approval function's copy, or press the buttons again",
        ),
    }[kind]
    return words.say(what, means, todo)


def rebuilt():
    """What the owner reads after a runner started on a computer that had lost what it kept locally."""
    return words.say(
        'A runner started on a computer that had lost what it kept for this project, and rebuilt it from GitHub',
        'The halts, the runner id and the working copies are back; nothing else changed, and no work was done twice',
        'Nothing to do; run `factory drill` to see what only that computer ever held',
    )


def returned():
    """Why a card is parked: its work is back to what it was two attempts ago."""
    return words.say(
        'The work on this card is back to exactly what it was two attempts ago',
        'Going round again would only repeat it, so no further attempt is made',
        'Look at what the attempts changed, then say how it should go on, or drop the card',
    )


def stopped():
    """Why nothing starts while the team is halted, for the page's agents line."""
    return 'No agent starts: the team is stopped until you start it again on this page.'
