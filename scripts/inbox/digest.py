"""The owner's digest: one sentence a day on the page about what came into the inbox, counted from the store's own rows
and from nothing else ("3 things came in: 1 answered, 1 waiting for you, 1 became requirement R-41"). A day with
nothing that came in has no sentence. A row's pointer says where it went: `requirement:<id>`, `card:<n>`,
`answer:<comment>` or `note:<card>`, `dropped...`."""

from .routewords import at_most, kind_of, number_of

DAY_HOURS = 24


def sentence(rows):
    """The one sentence, or '' when nothing came in during the last day."""
    new = [r for r in rows if r['age_hours'] < DAY_HOURS]
    pick = lambda kind: [r.get('pointer') or '' for r in new if kind_of(r.get('pointer')) == kind]  # noqa: E731
    answered, dropped, waiting = pick('answer'), pick('dropped'), [r for r in new if r['state'] == 'waiting']
    parts = ['%d answered' % len(answered)] * bool(answered) + ['%d waiting for you' % len(waiting)] * bool(waiting)
    newest = lambda kind: sorted(pick(kind), key=number_of, reverse=True)  # noqa: E731  (the five newest are shown)
    parts += at_most(
        ['1 became requirement %s' % p.partition(':')[2] for p in newest('requirement')],
        5,
        'became a requirement',
        'became requirements',
    )
    parts += at_most(
        ['1 became card #%s' % p.partition(':')[2] for p in newest('card')], 5, 'became a card', 'became cards'
    )
    parts += ['%d dropped' % len(dropped)] * bool(dropped)
    other = [r for r in new if r['state'] != 'waiting' and not kind_of(r.get('pointer'))]
    rest = len([r for r in other if r['state'] != 'closed'])  # only an open item is being looked at
    parts += ['%d being looked at' % rest] * bool(rest) + ['%d closed' % (len(other) - rest)] * (len(other) > rest)
    return '%d thing%s came in: %s' % (len(new), 's' * (len(new) != 1), ', '.join(parts)) if new else ''
