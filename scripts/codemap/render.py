"""The words: what the map says, from the map's own numbers, in plain language. The top view is three sentences with
numbers, then a table of at most 30 rows. Only numbers and area names vary; nothing here is a model's."""

import re

from mapquery import pages

HOW = {'size': 'size only', 'rules': 'simple rules', 'parser': "the language's reader"}


def plain(text):
    """Text for a person: a control character (a new line or a tab inside a file name) is shown as `\\xNN`, so one line
    stays one line and nothing can pass itself off as a second sentence."""
    return re.sub(r'[\x00-\x1f\x7f]', lambda m: '\\x%02x' % ord(m.group()), text)


def num(n):
    """1,234 below ten thousand; above, rounded to the thousand; millions as 2.1 million."""
    if n >= 1000000:
        return '%.1f million' % (n / 1e6)
    return '{:,}'.format(n if n < 10000 else round(n, -3))


def plural(n, one, many=None):
    return '%s %s' % ('{:,}'.format(n), one if n == 1 else (many or one + 's'))


def name(a):
    root = a['root']
    if root.endswith('(small)'):
        return 'the small parts of %s' % (root[: -len('/(small)')] or 'the project')
    return 'the project root' if root in ('', 'root') else root


def listing(items):
    return ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else (items[0] if items else '')


def how_read(m):
    """How the files were read, only the parts that are not zero: "40 were read closely (...), 12 by simple rules"."""
    got = {}
    for t in m['totals']['languages'].values():
        for k, v in t['how'].items():
            got[k] = got.get(k, 0) + v
    kinds = (
        ('parser', "were read closely (by the language's own reader)", "read closely (by the language's own reader)"),
        (
            'rules',
            'were read by simple rules that follow the obvious imports',
            'by simple rules that follow the obvious imports',
        ),
        ('size', 'were only counted by size', 'only counted by size'),
    )
    parts = [(got[k], first, later) for k, first, later in kinds if got.get(k)]
    return listing(
        ['%s %s' % ('{:,}'.format(n), first if i == 0 else later) for i, (n, first, later) in enumerate(parts)]
    )


def top_text(m, start=0):
    t, areas = m['totals'], m['areas']
    code = sorted(((v['lines'], k) for k, v in t['languages'].items() if v['kind'] == 'code'), reverse=True)
    total = sum(n for n, _ in code)
    main = [k for n, k in code[:2] if total and n * 10 >= total]
    s1 = 'The project has %s and about %s of code' % (plural(len(areas), 'area'), plural(t['code_lines'], 'line'))
    s1 += ', mostly %s' % listing(main) if main else ''
    unknown = t['languages'].get('Other', {}).get('lines', 0)  # a language the map does not know: its own number
    other = t['doc_lines'] + t['data_lines'] - unknown  # documents and data are another number, never "the code"
    s1 += (
        ', and about %s more %s of documents and data.' % (num(other), 'line' if other == 1 else 'lines')
        if other
        else '.'
    )
    s1 += (' About %s in languages the map does not know.' % plural(unknown, 'line')) * bool(unknown)
    from mapquery import say

    s1 = (s1 + ' ' + say.counted_sentence(m)).strip()  # before anything about imports
    big = [a for a in sorted(areas, key=lambda a: (-a['code_lines'], a['id'])) if a['code_lines']][:3]
    if len(big) > 1:
        s2 = 'The largest by code %s %s.' % (
            'are' if len(big) > 1 else 'is',
            listing(['%s (%s)' % (name(a), plural(a['code_lines'], 'line')) for a in big]),
        )
    elif big:
        s2 = 'Nearly all the code is in %s.' % name(big[0])
    else:
        s2 = 'It holds no code the factory could read.' if areas else 'The factory found no files in it.'
    bare = [a for a in areas if a.get('code_files') and a.get('has_tests') is False]
    alone = [a for a in areas if a.get('test_files') and not a.get('code_files')]  # nothing but tests: none tests it
    if len(areas) > 1 and 'has_tests' in (areas[0] if areas else {}):
        s2 = (
            s2.rstrip('.')
            + (
                '; %s no tests the factory can find' % (plural(len(bare), 'area has', 'areas have'))
                if bare
                else '; the areas that are not tests themselves have tests'
                if alone
                else '; each has tests'
            )
            + '.'
        )
    subs = m['skipped'].get('submodule', {}).get('paths', [])
    left = sum(v['files'] for k, v in m['skipped'].items() if k != 'submodule')
    s3 = 'Of its %s files, %s' % ('{:,}'.format(t['files']), how_read(m) or 'none were read')
    s3 += (
        '; %s more (generated, copied in, too large or not text) were left out.' % '{:,}'.format(left) if left else '.'
    )
    if subs:
        s3 += ' It also holds %s (%s), whose code is not part of this map.' % (
            plural(len(subs), 'submodule'),
            ', '.join(subs[:5]) + (' and more' if len(subs) > 5 else ''),
        )
    rows = sorted(m['groups'], key=lambda g: (-g['code_lines'], -g['lines'], g['name']))
    table = ['| Part | Areas | Files | Code lines | Other lines |', '|---|---|---|---|---|']
    table += [
        '| %s | %d | %s | %s | %s |'
        % (
            g['name'],
            g['areas'],
            '{:,}'.format(g['files']),
            '{:,}'.format(g['code_lines']),
            '{:,}'.format(g['lines'] - g['code_lines']),
        )
        for g in pages.window(rows, start, pages.MAX_PARTS)
    ]
    notes = []
    note = pages.cut_note(
        'Parts',
        start,
        pages.MAX_PARTS,
        len(rows),
        'largest by code first',
        'factory map show',
        'and `factory map show PART` opens one',
    )
    if note:
        notes.append(note)
    if m['copies']['files']:
        notes.append(
            '%s in %s that are copies of other files are counted once.'
            % (plural(m['copies']['lines'], 'line'), plural(m['copies']['files'], 'file'))
        )
    over = [a for a in areas if a['oversize']]
    if over:
        w = max(over, key=lambda a: a['code_lines'])
        notes.append(
            '%s still too large to read at once and cannot be split further (the largest is %s, %s of code).'
            % (plural(len(over), 'area is', 'areas are'), name(w), plural(w['code_lines'], 'line'))
        )
    unsure = [a for a in areas if a.get('has_tests') == 'cannot tell']
    if unsure:
        notes.append(
            'In %s files sit in test folders that nothing says are tests, so it cannot tell whether those have tests.'
            % plural(len(unsure), 'area')
        )
    shares = [
        '%s %d%%' % (k, round(v['share'] * 100))
        for k, v in sorted(m['limits']['imports'].items())
        if v['share'] is not None
    ]
    if shares:
        notes.append("Share of the project's own imports it could follow: %s." % ', '.join(shares))
    if m['limits'].get('unread_configs'):
        notes.append(
            'It could not read %s, so what imports through path aliases is unknown (TS and JS: cannot tell).'
            % ', '.join(m['limits']['unread_configs'][:5])
        )
    names = {a['id']: name(a) for a in areas}
    big = m.get('too_big')
    if big and big['count']:
        w = big['worst'][0]
        notes.append(
            'Files of code too large to read at once (over %s): %d; the largest, %s, is in %s.'
            % (plural(big['limit'], 'line'), big['count'], plural(w['lines'], 'line'), names.get(w['area'], w['area']))
        )
    h = m.get('history')
    if h and h['used'] and m.get('hot'):
        where = []
        for x in m['hot']:  # the areas of the files that changed most (files are for `map show`, not for the owner)
            if names.get(x['area'], x['area']) not in where:
                where.append(names.get(x['area'], x['area']))
        notes.append('Changed most in the last year, with its size: %s.' % ', '.join(where[:3]))
    if h and not h['used']:
        notes.append('History was not read (%s).' % h['reason'])
    if h and h['pairs_dropped']:
        notes.append('Which files change together is only partly known: the count of pairs was cut at its limit.')
    if h and h['shallow']:
        notes.append(
            'History is incomplete: this copy of the project has only %s of it.' % plural(h['commits'], 'commit')
        )
    tool = m['limits']['tools']
    if tool.get('ctags'):
        notes.append('It also used %s for the names in some languages.' % tool['ctags'].split(',')[0])
    s1, s2, s3 = plain(s1), plain(s2), plain(s3)
    table, notes = [plain(x) for x in table], [plain(x) for x in notes]
    return '%s %s %s\n\n%s\n%s' % (s1, s2, s3, '\n'.join(table), ('\n' + '\n'.join(notes) + '\n') if notes else '')


def group_text(g, rows, start=0):
    """One top-level part opened into its areas, the largest by code first (`start`: how many to skip)."""
    out = [
        'Part %s: %s, %s of code.' % (g['name'], plural(g['areas'], 'area'), plural(g['code_lines'], 'line')),
        '',
    ]
    out += ['| Area | Files | Code lines | Tests |', '|---|---|---|---|']
    ordered = sorted(rows, key=lambda a: (-a['code_lines'], a['id']))
    for a in pages.window(ordered, start, pages.MAX_AREAS):
        tests = {True: 'found', False: 'none found', 'cannot tell': 'cannot tell'}.get(a.get('has_tests'), '')
        tests = 'only copies of other files' if a.get('copies_only') else tests
        out.append(
            '| %s | %s | %s | %s |' % (a['id'], '{:,}'.format(a['files']), '{:,}'.format(a['code_lines']), tests)
        )
    note = pages.cut_note(
        'Areas',
        start,
        pages.MAX_AREAS,
        len(rows),
        'largest by code first',
        'factory map show ' + g['name'],
        'and `factory map show AREA` opens one',
    )
    out += ['', note] if note else []
    return '\n'.join(plain(x) for x in out) + '\n'


def area_text(a, start=0, match=None, pattern=''):
    """One area: its size, then its largest files (`start`: how many to skip; `match`: a function of a path that keeps
    only the files under a path or pattern)."""
    counted = [f for f in a['files'] if 'skipped' not in f and 'copy_of' not in f]
    copies = [f for f in a['files'] if 'copy_of' in f]
    lines = sum(f['lines'] for f in counted)
    out = [
        'Area %s: %s, %s in %s.'
        % (a['id'], a['root'] or 'the project root', plural(lines, 'line'), plural(len(counted), 'file'))
    ]
    left = len(a['files']) - len(counted) - len(copies)
    if left:
        out.append('%s not read (generated, minified, too large or not text).' % plural(left, 'file'))
    if copies:
        out.append('%s are copies of files elsewhere and are counted once, there.' % plural(len(copies), 'file'))
    out += ['', '| File | Lines | Read |', '|---|---|---|']
    shown = sorted((f for f in counted if match is None or match(f['path'])), key=lambda f: (-f['lines'], f['path']))
    for f in pages.window(shown, start, pages.MAX_FILES):
        out.append('| %s | %s | %s |' % (f['path'], '{:,}'.format(f['lines']), HOW[f['how']]))
    note = pages.cut_note(
        'Files',
        start,
        pages.MAX_FILES,
        len(shown),
        'largest first',
        'factory map show ' + a['id'],
        '`--match PATH` keeps the files of a path (a file, or a folder) or of a pattern with * and **',
        len(shown) != len(counted),
    )
    if match and counted and not shown:  # said as what happened, not as a page past the end
        note = 'No file of this area matches %s: `--match` takes a path or a pattern, not part of a name.' % pattern
    out += ['', note] if note else []
    if 'tests' in a:
        out.append('')
        if a['tests']:
            out.append(
                'Tests the factory found for this area%s:'
                % (
                    ' (%d of %d; `factory map reach PATH` lists the tests of one file)'
                    % (pages.MAX_TESTS, len(a['tests']))
                    if len(a['tests']) > pages.MAX_TESTS
                    else ''
                )
            )
            out += [
                '- %s (found by %s, covers %s)' % (t['path'], t['by'], plural(len(t['for']), 'file'))
                for t in a['tests'][: pages.MAX_TESTS]
            ]
        else:
            out.append('No test was found for this area, by import or by name; there may be tests it cannot see.')
        if a['untested']:
            out.append(
                'Files with no test found: %d (for example %s).' % (len(a['untested']), ', '.join(a['untested'][:3]))
            )
    if a.get('too_big'):
        out.append('Files too large to read at once: %s.' % ', '.join(a['too_big'][:5]))
    if a.get('hot'):
        out.append(
            'Changed most: %s.'
            % ', '.join('%s (%s)' % (h['path'], plural(h['changes'], 'change')) for h in a['hot'][:3])
        )
    if a.get('co_change'):
        out.append(
            'Files that change together: %s.'
            % ', '.join('%s and %s (%s)' % (c['a'], c['b'], plural(c['times'], 'time')) for c in a['co_change'][:3])
        )
    for key, word in (('imports_out', 'uses'), ('imports_in', 'is used by')):
        if a.get(key):
            out.append(
                'This area %s: %s.'
                % (word, ', '.join('%s (%s)' % (e['area'], plural(e['imports'], 'import')) for e in a[key][:8]))
            )
    return '\n'.join(plain(x) for x in out) + '\n'


def file_text(f):
    if 'skipped' in f:
        return '%s: not read (%s), %s bytes.\n' % (f['path'], f['skipped'], '{:,}'.format(f['bytes']))
    if 'copy_of' in f:
        return '%s: a copy of %s (%s); it is counted once, there, and ask about that file for its names.\n' % (
            plain(f['path']),
            plain(f['copy_of']),
            plural(f['lines'], 'line'),
        )
    out = ['%s: %s, %s, read by %s.' % (f['path'], f['lang'], plural(f['lines'], 'line'), HOW[f['how']])]
    if f.get('error'):
        out.append('The language reader could not read it (%s), so simple rules were used.' % f['error'])
    if f.get('symbols'):
        out.append('Public names: %s.' % ', '.join('%s (line %d)' % (x['name'], x['line']) for x in f['symbols'][:15]))
    if f.get('cut'):
        out.append(
            'The reader kept the first %d names of this file and left the rest: a name may be missing.'
            % len(f['symbols'])
        )
    got = [i for i in f.get('imports', []) if i['kind'] == 'file']
    if got:
        out.append('Imports from this project: %s.' % ', '.join(sorted({i['to'] for i in got})[:15]))
    if f.get('test_for'):
        out.append('This test covers: %s.' % ', '.join(f['test_for'][:10]))
    return '\n'.join(plain(x) for x in out) + '\n'
