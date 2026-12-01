"""Every sentence the inbox says to the owner. Plain words: no technical term, no question that needs one, and no
request to paste a secret anywhere."""

EMPTY = 'There was nothing to keep: say what you want to tell the team, in your own words.'
WITHHELD = (
    'That looked like a secret (a password or a key), so it was not kept. Say it again without the secret; '
    'the team never needs one from you in a chat.'
)


def kept(n):
    return 'Kept as item %d of your inbox. It stays there until it is answered or you drop it.' % n


NOUN = {
    'question': 'a question',
    'clarification': 'a change to what you asked for before',
    'new requirement': 'something new you want',
    'instruction': 'an instruction to the team',
    'not-actionable': 'nothing the team has to do',
}


def proposal_sentence(kind, text, confirmed):
    """What the owner reads on the page about a proposal; nothing is done until they press."""
    sure = '' if confirmed else ' It was not confirmed as yours, so nothing happens until you press.'
    return 'It reads as %s. On offer: %s.%s Pressing approve keeps your yes with it; drop forgets it.' % (
        NOUN[kind],
        text.rstrip('.'),
        sure,
    )


REFUSED = (
    'This could not be turned into a proposal the team may act on, so it stays here as it was said. '
    'Drop it, or say it again in other words.'
)

GONE = 'That item is no longer in your inbox, so nothing was done.'
NOT_ASKING = 'That item is not a question the team is waiting on, so there is nothing to answer there.'


def answered():
    return 'Your answer is kept with the question. It reaches the team when you press approve on it on your page.'
