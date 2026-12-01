"""An inbox item that arrives while cards are being built: which cards a proposal would hold and which carry on, and the
items that do not agree. The machine only shows them: it never merges two items and never picks one."""

from sfk import inboxrules as rules

from . import routewords as words


def cards(gh, cfg, root, reqs):
    """({task key: card number} the proposal would hold, {task key: card number} that carry on): among the cards that
    are open and whose task has not landed, those whose task serves one of the requirements, and the others."""
    from sfk import plan, queue  # (here, not at the top: the page imports this package, and plan reaches the page)

    found, _, _ = queue.sort_out(root, cfg)
    done = plan.landed_wave_keys(root, 'refs/remotes/origin/' + cfg['main'])
    open_cards = {
        k: c['number'] for k, c in queue.opened(gh, cfg).items() if k not in done and c.get('state', 'open') == 'open'
    }
    serving = {t['key'] for r in reqs for t in plan.serving(found, r)}
    return (
        {k: n for k, n in open_cards.items() if k in serving},
        {k: n for k, n in open_cards.items() if k not in serving},
    )


def says(gh, cfg, root, item):
    """What the owner is told about the cards before they say yes to this item ('' when it changes no requirement)."""
    if not rules.changes(item):
        return ''
    held, carry = cards(gh, cfg, root, rules.reqs_of(item))
    return words.arrival(rules.reqs_of(item), held.values(), carry.values())


def disagreements(cfg, root, items, excerpt):
    """[(kind, item numbers, the sentence)]: what `rules.disagreements` found, said side by side."""
    by = {i['n']: i for i in items}
    return [
        (
            kind,
            numbers,
            words.side_by_side(req, *(excerpt(by[n]) for n in numbers))
            if kind == 'items'
            else words.against_plan(req, excerpt(by[numbers[0]]), line),
        )
        for kind, numbers, req, line in rules.disagreements(cfg, root, items)
    ]
