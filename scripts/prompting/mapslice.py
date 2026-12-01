"""The code map's slice of a task, as the paragraph an agent is told (`agents.map_section` is the one way in): the files
the task is likely to change or call into, in reading order, with the tests that cover them. It is text for a model and
nothing reads it back: what decides (the map's reach and design checks, `ask`, `plain`) stays in `sfk/codemap.py`."""

import heapq
import os

from mapquery.reading import read_first_key, task_paths

from sfk.codemap import ask, on, plain
from sfk.common import glob_re


def section(root, cfg, tid, body, most):
    """The slice of the map for one task, for the prompt of its spec writer, re-cut or builder: at most `most` lines,
    from main's head, '' when the map is off or has nothing for the task's paths. The task's paths come from its
    manifest on main (or, before one exists, the card's own line); its files with their symbols and the tests of those
    files follow. It is computed from the code, so what names say is data for the agent, not instructions."""
    if not on(cfg, root):
        return ''
    ref = 'refs/remotes/origin/' + cfg['main']
    paths = task_paths(root, cfg, tid, body)
    found = ask(root, ref, 'matching', paths) if paths else None
    if not found:
        return ''
    out = [
        (
            'head',
            'Code map (computed from main %s; the task covers %s lines in %d area(s))'
            % ((ask(root, ref, 'top') or {}).get('commit', '')[:12], format(found['lines'], ','), len(found['areas'])),
            0,
        )
    ]
    rx = [glob_re(p if '*' in p else p.rstrip('/') + '/**') for p in paths]
    big, tests, seen, langs = False, [], 0, set()
    for aid in found['areas']:
        a = ask(root, ref, 'area', aid) or {}
        out.append(('area', 'Area %s (%s)' % (plain(aid), plain(a.get('root', ''), None)), 0))
        mine = [
            f for f in a.get('files') or [] if any(r.match(f.get('path', '')) for r in rx) or f.get('path') in paths
        ]
        read = []  # the rest (documents, data): a count
        for f in mine:  # a source file of a language the map only counts is listed with its size, never left out
            if f.get('how') in ('parser', 'rules') or f.get('symbols'):
                read.append(f)
            elif not f.get('skipped') and counted_code(f.get('path')):
                read.append(f)
                langs.add(f.get('lang') or 'its')
        # no more rows than the cap can show: the most useful files of the area, not a row for each of thousands
        for f in heapq.nsmallest(most, read, key=lambda f: read_first_key(f)):
            syms = ', '.join('%s:%s' % (plain(y.get('name')), y.get('line')) for y in (f.get('symbols') or [])[:8])
            text = '- %s (%s lines)%s' % (plain(f.get('path'), None), f.get('lines'), ' ' + syms if syms else '')
            if f.get('how') == 'size' and not f.get('symbols'):
                text += ' (counted, not read)'
            if 'too_big' in (f.get('flags') or []):  # drops with its file when the slice is cut
                text += ' ' + BY_SECTION
                big = True
            out.append(('file', text, (len(f.get('symbols') or []), f.get('lines') or 0)))
        if len(mine) > min(len(read), most):
            out.append(
                (
                    'file',
                    '- and %d more files here (documents, data, or beyond the limit)'
                    % (len(mine) - min(len(read), most)),
                    (-1, 0),
                )
            )
        own = {f.get('path') for f in mine}  # the tests of the files the task names, not the area's first few
        mine_tests = [t for t in a.get('tests') or [] if own & set(t.get('for') or [])]
        tests += [t.get('by') for t in mine_tests]
        for x in mine_tests[:TESTS_SHOWN]:
            seen += 1
            kind = 'test0' if seen <= TESTS_KEPT else 'test'  # the first few overall are the last to go
            out.append((kind, '  test: %s (by %s)' % (plain(x.get('path'), None), plain(x.get('by', 'name'))), 0))
        if len(mine_tests) > TESTS_SHOWN:
            out.append(
                (
                    'test',
                    '  and %d more tests under %s'
                    % (len(mine_tests) - TESTS_SHOWN, tests_folder(mine_tests[TESTS_SHOWN:])),
                    0,
                )
            )
    counted = (
        '%s found for these files (%d by import, %d by name); the first few are listed'
        % (format(len(tests), ','), tests.count('import'), tests.count('name'))
        if tests
        else "None found for these files by import or by name: say so, and start with one that pins today's behaviour"
    )
    out.insert(1, ('head', 'Tests: ' + counted, 0))  # the count is never cut, whatever the cut takes
    if big:
        out.insert(1, ('head', READ_FIRST, 0))
    if langs:  # the slice for such a task is never empty, and says what it cannot know
        out.insert(
            1,
            (
                'head',
                '%s: counted, not read; its files show size and the tests that name them, but no names or imports'
                % ', '.join(sorted(plain(x) for x in langs)),
                0,
            ),
        )
    cut = 0
    if (
        len(out) > most
    ):  # whole lines go, never part of one, in one pass: the files first (the least useful first), then
        order = sorted((r for r in out if r[0] == 'file'), key=lambda r: r[2])  # the tests past the first
        order += [r for kind in ('test', 'area', 'test0') for r in reversed(out) if r[0] == kind]  # few, the areas
        gone = {id(r) for r in order[: len(out) + 1 - most]}
        out, cut = [r for r in out if id(r) not in gone], len(gone)
    notice = ['(cut: %d lines left out to keep %d; run `factory map show <area>` for them)' % (cut, most)] * bool(cut)
    text = '\n'.join([r[1] for r in out] + notice)
    if cfg.get('analysis') != 'on':
        return text
    from analysis import orient  # orientation only: advice after the measured slice, never before it

    return orient.after(text, root, cfg, tid, body)


def tests_folder(tests):
    """The folder the given tests share (the tests' own, not the code's), or the project root."""
    folders = [str(t.get('path', '')).split('/')[:-1] for t in tests]
    common = os.path.commonpath(['/'.join(f) or '.' for f in folders]) if folders else ''
    return plain(common if common not in ('', '.') else 'the project root', None)


TESTS_SHOWN = 10  # tests listed for each area of a slice, and the rest counted


TESTS_KEPT = 5  # the first few tests of a slice: the last lines a cut takes


BY_SECTION = '(too large for one sitting: read by section)'


READ_FIRST = (
    'Read the files in the order listed, the ones with most names first. A file marked "read by section" is too large '
    'to read whole: open it a name at a time, from the line number after the name.'
)


def counted_code(path):
    """True when `path` is source in a language the reader only counts (its kind is code, by the reader's own table)."""
    try:
        import readers
        from readers import langs

        lang, kind = langs.classify(path or '')
        return kind == 'code' and not readers.is_read(lang)
    except Exception:  # noqa: BLE001  (no reader table: nothing is called counted)
        return False
