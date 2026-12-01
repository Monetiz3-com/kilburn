"""The roster in plain words: what runs, what finished, what waits and why, what to do about it."""

from sfk import words

from . import controls

TODO = {
    'halt': 'An owner runs `factory resume` when it is safe',
    '': 'Nothing to do unless it keeps waiting',
}


def control(scope, value):
    """A control in force, in the owner's words."""
    if value == 'pause':
        return controls.said(scope)
    where = scope.partition(':')[2]
    if value == 'first':
        return 'Card #%s goes first in the queue' % where
    if value == 'other':
        return 'Card #%s is handed to the other side' % where
    if value.startswith('max-'):
        return 'At most %s agents run at a time' % value[4:]
    if value == 'auto':
        return 'The number of agents follows the settings'
    return '%s: %s' % (scope, value)


def who(r):
    kind = ' '.join(
        x
        for x in (
            r['role'],
            '(%s)' % ' '.join(x for x in (r['side'], r['tool']) if x) if r['side'] or r['tool'] else '',
        )
        if x
    )
    return ('card #%s: %s' % (r['card'], kind) if r['card'] else kind or 'the factory').strip()


def line(r):
    if r['kind'] == 'running':
        return 'Running: %s, since %s' % (who(r), r['since'] or 'a time it did not say')
    if r['kind'] == 'finished':
        return 'Finished: %s, %s%s' % (who(r), r['result'], (' (%s)' % r['why']) if r['why'] else '')
    if r['kind'] == 'ignored':
        return 'Not believed: %s' % r['why']
    if r['kind'] == 'control':
        return 'In force since %s: %s' % (r['since'] or 'a time it did not say', r['why'])
    return words.say(
        'Waiting: %s' % ('card #%s, %s' % (r['card'], r['why']) if r['card'] else r['why']),
        'It does not start until then',
        TODO.get(r['role'], TODO['']),
    )


def lines(rows):
    """One block per kind, empty kinds said as nothing, in the order an owner reads them."""
    out = []
    for kind, title in (
        ('running', 'Running now'),
        ('finished', 'Finished lately'),
        ('waiting', 'Waiting'),
        ('control', 'Controls in force'),
        ('ignored', 'Records not believed'),
    ):
        mine = [r for r in rows if r['kind'] == kind]
        if kind == 'ignored' and not mine:
            continue  # nothing was refused: nothing to say
        out.append('%s:' % title)
        out += ['  ' + line(r) for r in mine] or ['  nothing']
    return out
