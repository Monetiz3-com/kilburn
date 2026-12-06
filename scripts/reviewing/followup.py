"""The words for a review that names no blocker: what the reviewer is asked, the follow-up card of its suggestions and
the page line."""

ASK = 'a review asked for changes but named no valid Blocker line: name a valid Blocker line or approve'
NONE = 'the %s review asked for changes and still names no blocker (%s); a person decides: accept it as it is, or drop'
PAGE = 'suggestions only, nothing blocking'
KEPT = 10


def line(card):
    """The page's one line for a card whose suggestions are on a follow-up card ('' when it has none)."""
    return '%s (#%s)' % (PAGE, card) if card else ''


def title(n):
    return 'Follow-up on #%d: suggestions' % n


def add(old, head, remarks):
    """The card's body with one more heading for `head` (newest first, ten at most); a head already there is not
    written again."""
    if not remarks or ('## ' + head[:12]) in (old or ''):
        return old or ''
    parts = [p for p in (old or '').split('\n## ') if p.strip()]
    parts = [p if p.startswith('## ') else '## ' + p for p in parts]
    new = '## %s\n%s' % (head[:12], '\n'.join('- ' + r for r in remarks))
    return '\n\n'.join(([new] + parts)[:KEPT])
