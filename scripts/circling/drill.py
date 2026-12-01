"""`factory drill`: each piece of state this computer keeps for the project, where the truth of it lives, whether it is
here now, and what a loss of it would cost. Read-only: it changes nothing, and it does not run the wipe case on a
throwaway clone (that was ruled not built). Each place comes from the code that writes it, with the settings."""

from pathlib import Path

from codemap import store as mapstore
from reporting import haltside

from sfk import agents, approvals, budget, common, leaks, page, records, words
from sfk.common import FactoryError

REBUILT_HALT = 'nothing is halted, or it is rebuilt from a mark on the page issue on GitHub'


def pieces(root, cfg):
    """[(what it is, its place, where it is rebuilt from or None, what a loss costs, what to do)]"""
    try:
        store = approvals.open_store(cfg, root)[0]
    except FactoryError:  # no settings on main: no store is named
        store = None
    out = [
        ('the team halt', common.halt_file(root), REBUILT_HALT, '', ''),
        ('the landing halt', common.merge_halt_file(root), REBUILT_HALT, '', ''),
        ("this clone's runner id", Path(root, haltside.RUNNER_ID), "rebuilt from the runner's mark on GitHub", '', ''),
        (
            "the runner's agent slots",
            Path(root, budget.SLOTS),
            'rebuilt by the next tick, which writes them again',
            '',
            '',
        ),
        ("the agents' working copies", Path(root, agents.WORK), 'rebuilt from the branches on GitHub', '', ''),
        ('the map of the code', Path(root, mapstore.STATE), 'rebuilt from the code itself, read again', '', ''),
        ('the last page written', Path(root, page.PAGE_FILE), 'rebuilt from the page issue on GitHub', '', ''),
        (
            "the runner's run records",
            records.records_dir(cfg, root),
            None,
            'the record of what each run was told and said is gone (each card on GitHub keeps one line for each run)',
            'Nothing to put back: later runs are recorded again',
        ),
        (
            "the ledger of the owner's records already acted on",
            approvals.applied_dir(cfg, root),
            None,
            'a record that was already acted on can be read and acted on again',
            "Look at the page for anything done twice, and answer a repeated record's item again only if it is wanted",
        ),
        (
            'the saved infrastructure plans, and the total spent on applied ones',
            Path(root, '.factory', 'infra'),
            None,
            'an approved plan must be planned again before it can be applied; the total spent can be read back from '
            "GitHub's statuses where they carry the cost, and where they do not the spend limit cannot be checked and "
            "each apply needs the owner's second yes",
            'Push the change again so that it is planned again, then give the second yes where the page asks for it',
        ),
        (
            "the owner's private words the scan looks for",
            Path(root, leaks.TERMS_FILE),
            None,
            'the scan knows fewer words, and says nothing about it',
            'Put the file back from your own copy',
        ),
    ]
    if store is not None:
        out.append(
            (
                "the owner's approval records",
                store.dir,
                None,
                'approvals given before are not seen, so work that waited on them waits again',
                "Put the records folder back from the approval function's copy, or press the buttons again",
            )
        )
    return out


def report(root, cfg=None):
    """One line for each piece: here, or what its absence means. A piece that is rebuilt is said so; a piece only this
    computer holds says, in three sentences, what its loss costs, since it may never have existed."""
    out = []
    for what, place, rebuilt, cost, todo in pieces(root, cfg or {}):
        if place.exists() or place.is_symlink():
            out.append('%s: here' % what)
        elif rebuilt:
            out.append('%s: not here (%s)' % (what, rebuilt))
        else:
            out.append(
                '%s: %s'
                % (what, words.say('This computer has no copy of %s' % what, 'If there was one, %s' % cost, todo))
            )
    return out
