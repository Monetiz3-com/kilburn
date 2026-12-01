"""Closing an inbox item, and checking again that what it was closed with is still true.

An item closes only with a pointer the machine can read back: a requirement of the plan on main, a card, an answer
the machine wrote on the item, or the owner's own "drop it". A pointer is written `kind:ref` (`requirement:R-41`,
`card:12`, `answer:<comment id>`, `dropped:<proposal hash>`). Every pass reads the pointers of the closed items
again; an item whose pointer stopped being true is opened again with a note, and an item whose pointer was never
true is never closed."""

from sfk import inboxrules as rules

from . import routewords as words

MARK = '<!-- factory-inbox-closed %s -->'  # on the machine's closing comment: the item's pointer, read back from it


def close(gh, cfg, root, item, pointer):
    """Close the item with `pointer` if it is true now: (True, the line written) or (False, why not, in words)."""
    kind, ref = rules.parse(pointer)
    if not rules.holds(gh, cfg, root, item, pointer):
        return False, words.not_closed(kind)
    line = words.closed(kind, ref)
    gh.comment(item['n'], '%s\n\n%s' % (line, MARK % ('%s:%s' % (kind, ref))))
    gh.close_issue(item['n'])
    return True, line


def reread(gh, cfg, root, items, out=print):
    """Every pass: open again each closed item whose pointer is no longer true, with a note. Returns their numbers."""
    again = []
    for item in items:
        if item.get('state') != 'closed' or not item.get('pointer'):
            continue
        if rules.holds(gh, cfg, root, item, item['pointer']):
            continue
        kind, ref = rules.parse(item['pointer'])
        gh.reopen_issue(item['n'])
        gh.comment(item['n'], words.reopened(kind, ref))
        out(words.reopened(kind, ref))
        again.append(item['n'])
    return again
