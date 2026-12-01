"""What the reviewer of a build is shown of the code's reach: who outside the changed areas imports the files a change
touches, laid out as text from the reader's own answers. It decides nothing; the plan check's reach rule is
`sfk/codemap.py`, in the core."""

from sfk import codemap as kit


def reach_evidence(root, cfg, head, files, most=20):
    """For the reviewer of a build: who outside the changed areas imports the files this change touches (read at main's
    head, where they are used today), and the public names those files lost or gained between main and `head`. Counts
    plus the first `most` importers, and it says when the list is cut or the reader cannot tell. Computed by the
    reader, not by the builder, so the task's own claim about reach can be checked against it. '' when the map is off
    or says nothing."""
    ref = 'refs/remotes/origin/' + cfg['main']
    old = [f for f in files if (kit.ask(root, ref, 'file_record', f) or {}).get('path')]
    r = kit.ask(root, ref, 'reach', old) if kit.on(cfg, root) and old else None
    if not r:
        return ''
    out = [
        '%s (%s)'
        % (
            ', '.join('%s: %d' % (kit.plain(a), n) for a, n in sorted(r['outside'].items()))
            or 'no importer outside the changed areas',
            r['how'],
        )
    ]
    out += [
        '- %s (%s)' % (kit.plain(i['path']), kit.plain(i['area']))
        for i in r['importers']
        if i['area'] not in r['areas']
    ][:most]
    if r.get('cut') or len(out) > most + 1:
        out.append(
            '(the list is cut at %d of %d importers; run `factory map reach` for the rest)'
            % (most, r['importers_total'])
        )
    if r.get('cannot_tell'):
        out.append(
            'The reader cannot tell who uses: %s (read by size or rules only: no importer found means nothing)'
            % ', '.join(kit.plain(p) for p in r['cannot_tell'][:most])
        )
    for f in old:
        after = kit.ask(root, head, 'file_record', f)  # None: the head's map could not be built, so nothing is said
        was = {y['name'] for y in (kit.ask(root, ref, 'file_record', f) or {}).get('symbols') or []}
        now = {y['name'] for y in (after or {}).get('symbols') or []}
        if after is not None and was != now:
            out.append(
                'Public names in %s: removed %s; added %s'
                % (
                    kit.plain(f),
                    ', '.join(sorted(map(kit.plain, was - now))) or 'none',
                    ', '.join(sorted(map(kit.plain, now - was))) or 'none',
                )
            )
    return '\n'.join(out)
