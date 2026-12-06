"""The same failure on several cards: one mark on the page issue holds when each card last failed in which way, so that
a cause behind many cards is found once and not paid for by each of them. Only the factory's own account is believed."""

import threading
from datetime import timedelta

from circling import words as said

from . import approvals, selfreport
from . import marks as kept
from .common import FactoryError, fmt, now
from .flow import _time

NOTING = threading.Lock()  # the pass runs cards in threads: one note at a time, or a card's sighting is lost
MARK = '<!-- factory-circle '


def sightings(gh, cfg, root):
    """{signature: {'text': the failing line, 'cards': {card: when}, 'repair': its repair card}} of what was seen within
    `circle_hours`."""
    try:
        state = kept.find(gh, cfg, root, MARK, {gh.login().lower()})[2]
    except FactoryError:  # no page issue: nowhere to keep it, so nothing is compared
        return {}
    cut = now() - timedelta(hours=int(cfg.get('circle_hours', 6)))
    out = {}
    for sig, one in state.items():
        cards = {c: t for c, t in (one.get('cards') or {}).items() if _time(t) > cut}
        if cards:
            out[sig] = dict(one, cards=cards)
    return out


def note(gh, cfg, root, card, sig, text):
    """A card just failed with `sig`: remember it, and which card and when."""
    with NOTING:
        seen = sightings(gh, cfg, root)
        seen.setdefault(sig, {'text': text[:100], 'cards': {}})['cards'][str(card)] = fmt(now())
        try:
            kept.write(gh, cfg, root, MARK, seen, 'Failures seen.', {gh.login().lower()})
        except FactoryError:  # no page issue: nowhere to keep it, and a failure to remember is never the card's failure
            pass


def ours(gh, issue, mark):
    """Is `issue` a card this runner opened, by its mark? Anyone can open an issue with the mark's own words."""
    return (
        mark in (issue.get('body') or '')
        and ((issue.get('user') or {}).get('login') or '').lower() == gh.login().lower()
    )


def held(gh, cfg, root):
    """{signature: (text, cards, repair card, who closed it if not the owner, when it ends)} of the failures that came
    up on `circle_cards` cards or more within `circle_hours`. One repair card is opened for each, its number kept in
    the mark: a pass that sees it again opens no second. The owner lifts the hold by closing that card (a close by any
    other account lifts nothing), and it stays lifted while the card stays closed."""
    out, seen = {}, sightings(gh, cfg, root)
    for sig, one in seen.items():
        if len(one['cards']) < int(cfg.get('circle_cards', 3)):
            continue
        key, card, shut, closer = 'circle-' + sig[4:12], one.get('repair') or 0, False, ''
        try:  # remembering never fails the pass: the hold stands, and the next pass tries again
            card = card or next(  # a card opened on an earlier pass whose number could not be kept is found by its mark
                (i['number'] for i in gh.issues_all(cfg['label']) if ours(gh, i, selfreport.MARKER + key)), 0
            )
            if not card:  # kept here: selfreport.existing sees only the merge account's cards, not ours
                card = selfreport.open_card(
                    gh,
                    cfg,
                    key,
                    'One cause behind the failures on %d cards' % len(one['cards']),
                    said.repair(one['cards']),
                    ['the failure no longer comes up'],
                    [],
                    data={'failing_line': one['text']},
                )['number']
            row = gh.issue(card)
            who = (row.get('closed_by') or {}).get('login') or ''
            mine = who.lower() == gh.login().lower()  # the account the kit runs as may be an owner too: it never lifts
            shut = row['state'] == 'closed' and bool(who) and not mine and not approvals.who_problem(who, cfg)
            closer = (
                ''
                if row['state'] != 'closed' or shut
                else 'the kit'
                if mine
                else who or 'an account that cannot be read'
            )
            if one.get('repair') != card:
                one['repair'] = card
                kept.write(gh, cfg, root, MARK, seen, 'Failures seen.', {gh.login().lower()})
        except FactoryError:
            pass
        until = max(map(_time, one['cards'].values())) + timedelta(hours=int(cfg.get('circle_hours', 6)))
        if not shut:
            out[sig] = (one['text'], sorted(one['cards']), card, closer, until)
    return out


def why(cfg, held_):
    """The words for why a new build waits, or '' when nothing circles."""
    for text, cards, repair, closer, until in held_.values():
        return said.held(text, cards, int(cfg.get('circle_hours', 6)), repair, closer, until)
    return ''
