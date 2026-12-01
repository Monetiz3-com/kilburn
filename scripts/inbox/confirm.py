"""The owner's side of the inbox: what the page offers and what a press does. The press is for one item and one exact
proposal (its name holds the proposal's hash), so a changed proposal voids it."""

from management import pagewords

from sfk import approvals
from sfk import inboxrules as rules
from sfk.common import FactoryError

from . import arrival, close, questions, route, store, words


def items(gh, cfg, root):
    """The page items for the inbox, in the shape release_items has: {item, title, version, values, sentence}."""

    out = []
    for row in store.items(gh, cfg):
        if row['state'] != 'waiting' or row['run']:  # a run's question is answered by its own path
            continue
        if rules.open_plan_change(
            gh, store.mark_of(gh, cfg, row['n'], route.ROUTED_RE)
        ):  # its plan change is open: the plan's own item decides
            continue
        title = 'In your inbox: ' + store.unquoted(row['words'])[:60]
        if row['proposal']:
            ref, said = row['proposal']['hash'], None
            values = rules.presses(row['proposal'])
        elif row['refused']:
            ref, values, said = 'asis', ['drop'], words.REFUSED
        else:
            continue
        said = said or words.proposal_sentence(
            row['proposal']['kind'], row['proposal']['text'], row['provenance'] == 'owner'
        )
        item = {'item': approvals.item('inbox', row['n'], ref), 'title': title, 'version': ref, 'values': values}
        held = arrival.says(gh, cfg, root, row)  # what a yes would hold of the cards being built
        out.append(
            dict(item, sentence=said + ' ' + (held + '. ' if held else '') + pagewords.press_sentence(cfg, item))
        )
    return out + questions.items(gh, cfg, root)  # and the answers to the questions the team asked


def apply(gh, cfg, root, rec, out=print):
    """The owner's press: drop it (closed, with the owner's record as its pointer) or approve it (the routing acts)."""
    n = int(rec['item'].split('/')[1])
    if any(r['n'] == n for r in store.items(gh, cfg, kind='question')):  # a run's question: its own path, which a drop
        return questions.apply(gh, cfg, root, rec, out)  # does not close
    rows = store.items(gh, cfg)
    row = next((r for r in rows if r['n'] == n), None)
    if row is None:  # gone between the page and the press: said in words, and the press is used up
        out('inbox: item %d is gone' % n)
        return words.GONE
    if rec['value'] == 'drop':
        done, line = close.close(gh, cfg, root, row, 'dropped:' + rec['item'].split('/')[2])
        if not done:
            raise FactoryError(line)
        out('inbox: the owner dropped item %d' % n)
        return 'the owner dropped item %d' % n
    return route.apply(gh, cfg, root, row, rows, out)[1]
