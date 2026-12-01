"""A settings change in the owner's words: each key changed, old value and new, with the keys that turn a guard off or
widen what runs said first, and a key the factory does not know how to describe shown as it is and named as such."""

import json

from management import pagewords
from projectasks.guardkeys import is_guard, weakens

CHECKED = 'these timed workflows were checked by hand and do not merge or push: %s'


def value(v):
    """One value in plain words, short."""
    if v is None or v == '':
        return 'not set'
    if isinstance(v, bool):
        return 'on' if v else 'off'
    text = v if isinstance(v, str) else json.dumps(v, sort_keys=True)
    return "'%s'" % text[:70] if isinstance(v, str) else text[:90]


def words(old, new, known):
    """What a change does, for the owner. `known` is every setting the factory describes (anything else is raw)."""
    moved = [(k, value(old.get(k)), value(new.get(k))) for k in sorted(set(old) | set(new)) if old.get(k) != new.get(k)]
    odd = [c for c in moved if c[0] not in known]
    guards = [c for c in moved if c not in odd and is_guard(c[0])]
    rest = [c for c in moved if c not in odd and c not in guards]

    def low(k):
        """' (lowers)' or ' (may lower)' after a guard key's move, from the kind of key (projectasks.guardkeys)."""
        way = weakens(k, old.get(k, known.get(k)), new.get(k, known.get(k))) if is_guard(k) else ''
        return ' (%s)' % way if way else ''

    def lines(rows):
        added = [e.split(':')[0] for e in new.get('timers_checked') or [] if e not in (old.get('timers_checked') or [])]
        return '; '.join(
            CHECKED % ', '.join(added) if c[0] == 'timers_checked' and added else '%s: %s -> %s' % c + low(c[0])
            for c in rows
        )

    return ' '.join(
        part
        for part in (
            'A setting the factory cannot describe, shown as it is: %s.' % lines(odd) if odd else '',
            'Turns a guard off or widens what runs: %s.' % lines(guards) if guards else '',
            'Also changes: %s.' % lines(rest) if rest else '',
            '' if moved else 'Changes no setting.',
        )
        if part
    )


def items(gh, cfg, root):
    """The owner's item for each open settings change: approve or hold that exact version, as main's old values stand
    now. A branch a person pushed by hand is shown too, with the login; it lands only on the owner's record."""
    from adoption import adopt, cutover
    from kitkeeping import settingsrules

    from sfk import flow, settingschange
    from sfk.common import DEFAULTS
    from sfk.words import say

    if cfg.get('approval_source') != 'records' or not cutover.kit_lands(cfg, root):  # (a review is given on GitHub)
        return []
    out = []
    for pr in gh.open_prs():
        if not flow.is_settings_branch((pr.get('head') or {}).get('ref')):
            continue
        seen = settingsrules.seen(root, cfg, pr)
        item = settingschange.item(pr, seen)
        by = (
            'The kit opened'
            if adopt.created_by_factory(pr, cfg, gh.login(), gh)
            else 'A settings change by %s, pushed by hand,' % (pr.get('user') or {}).get('login')
        )
        what = words(seen[0], seen[1], DEFAULTS) if seen else 'It cannot be read here: it will not land'
        said = say(
            '%s a settings change (#%d)' % (by, pr['number']),
            'It lands only when you approve this exact version, as main holds these settings now, and then the factory '
            'lands it itself. ' + what,
            pagewords.press_sentence(cfg, item),
        )
        out.append(dict(item, sentence=said))
    return out
