"""The words for what `find` and `classes` answer, and for what the map only counted: one plain line each, from the
answer's own numbers."""

from codemap.render import listing, plural

CUT = {
    'hits': 'it stopped at %d text hits',
    'size': 'it stopped at its output limit',
    'time': 'it stopped at its time limit',
}


def find_lines(r, commit, most_text):
    """The lines `factory map find` prints: the first says how many and whether the text search was cut."""
    cut = (
        'text search: CUT (%s), so some text hits may be missing.'
        % (CUT[r['cut_reason']] % most_text if '%d' in CUT[r['cut_reason']] else CUT[r['cut_reason']])
        if r['cut']
        else 'text search: complete.'
    )
    out = ['find: %s for "%s" in commit %s; %s' % (plural(r['total'], 'hit'), ' '.join(r['words']), commit[:12], cut)]
    out += [
        '%s %s%s' % (h['kind'], h['path'], (':%d %s' % (h['line'], h['text'])) if h['kind'] != 'path' else '')
        for h in r['hits']
    ]
    if r['total'] > len(r['hits']):
        out.append('... %d of %d hits are shown; `--limit N` shows more.' % (len(r['hits']), r['total']))
    if r['names_cut']:
        out.append(
            'The names of %s were cut by the reader, so a name hit may be missing there.'
            % ', '.join(r['names_cut'][:5])
        )
    return out


def classes_lines(r):
    big = r['largest']
    out = [
        '%d file%s matched%s.%s'
        % (
            r['total'],
            '' if r['total'] == 1 else 's',
            '' if not big else '; the largest is %s (%s)' % (big['path'], plural(big['lines'], 'line')),
            ' %d of %d are listed.' % (len(r['files']), r['total']) if r['cut'] else '',
        )
    ]
    return out + ['  %s %s (%s)' % (f['class'], f['path'], plural(f['lines'], 'line')) for f in r['files']]


def counted_only(m):
    """(languages, lines, share of all code) for the code languages every file of which was only counted by size."""
    t = m['totals']
    langs = {k: v for k, v in t['languages'].items() if v['kind'] == 'code' and v['how'] and set(v['how']) == {'size'}}
    lines = sum(v['lines'] for v in langs.values())
    return sorted(langs, key=lambda k: (-langs[k]['lines'], k)), lines, lines / (t['code_lines'] or 1)


def counted_sentence(m):
    """One plain sentence naming each language that was counted and never read, and how much of the code that is."""
    names, lines, share = counted_only(m)
    pct = round(share * 100)
    return (
        '%s of that code (%s, %s) was only counted by size and never read, '
        'so the factory cannot tell who uses it.'
        % ('About %d%%' % pct if pct else 'Under 1%', listing(names), plural(lines, 'line'))
        if names and lines
        else ''
    )
