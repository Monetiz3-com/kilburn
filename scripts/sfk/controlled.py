"""What the owner's controls change in a tick: the deciding part, in the core. `management.controls` reads the
owner's records into `{scope: value}` and says the words; this module says what a tick does with them. A control only
adds a hold, an order or a side to what the tick already does: it starts nothing the flow did not decide to run, it
never reaches a gate, a check, an approval or a card's own rule."""

import re

from . import agents, approvals
from .common import FactoryError

PAUSE, FIRST, OTHER = 'pause', 'first', 'other'
UNTIL = 'until:'  # a record that ends by itself has this and its end time as its version


def in_force(records, at):
    """{scope: record} of what stands at `at` (a UTC time like 2026-11-26T10:00:00Z): of the records `(when, scope,
    record, why)` the reader honoured (`why` is ''), the newest of each scope; `resume` and a record whose `until:` time
    has passed (or cannot be read) end it."""
    newest, owner_at = {}, {}
    for (
        _when,
        scope,
        rec,
        why,
    ) in records:  # the owner's own records on a scope end an unmarked stop dated just past them
        if not why and approvals.sealed(rec):
            owner_at[scope] = max(owner_at.get(scope, ''), rec['at'])
    for when, scope, rec, why in records:
        if (
            not why
            and not approvals.sealed(rec)
            and scope in owner_at
            and rec['at'] <= approvals.slack(owner_at[scope])
        ):
            continue
        if not why and when > newest.get(scope, ((), None))[0]:
            newest[scope] = (when, rec)
    return {k: r for k, (_, r) in sorted(newest.items()) if r['value'] != 'resume' and not lapsed(r, at)}


def lapsed(rec, at):
    version = str(rec.get('version', ''))
    end = version[len(UNTIL) :]
    return version.startswith(UNTIL) and not (re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', end) and end > at)


def holds(held, card, role, side, said):
    """The words for why this card's run does not start because the owner paused the team, the card, its role or its
    side, or ''. `said` makes the words of a scope."""
    return next(
        (said(s) for s in ('team', 'card:%s' % card, 'role:%s' % role, 'side:%s' % side) if held.get(s) == PAUSE), ''
    )


def order(held, issues):
    """The cards the owner put first come first; every other keeps the order it had."""
    return sorted(issues, key=lambda i: held.get('first:%s' % i['number']) != FIRST)


def refused(cfg, store, value):
    """Why a terminal may not write this control: 'signed' (the settings sign the owner's records, or keep none on this
    computer: only the page presses), or the words the other family's swap is refused in (a hand-over the settings
    forbid), else ''."""
    if cfg.get('approval_public_key') or store is None:
        return 'signed'
    for role in ('spec_writer', 'builder') if value == OTHER else ():
        try:
            agents.other_family_cfg(cfg, role, handed=True)
        except FactoryError as e:
            return str(e)
    return ''
