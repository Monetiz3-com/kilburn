"""The trace: each requirement of a functional spec is tied to the code it touches, or said to be new.

`docs/plan/trace.json` (beside the wave files) is `{"R-3": {"touches": [{"path": ..., "quote": a whole line of that
file}]}, "R-4": {"nothing_exists": "the words searched"},
"R-5": {"touches": [...], "missing": "what is not there yet"}}` (partly there: both halves, never counted as done).
The plan check proves the trace is not invented: every file is on main and every quoted line is a line of it, not that
it is right. A task whose paths lie outside the files its requirements touch gives a reason, `outside_trace`, or lists
the path under `creates`.
"""

import json
import re
import unicodedata
from pathlib import Path

from . import codemap, leaks, tasks
from .common import git, glob_re, run

SHORT, LONG = 8, 200  # a quote shorter than SHORT ("}") is found in any file and proves nothing; longer is not a line
COMMON = 5  # a line found in more files than this ("import os") says nothing about where the requirement lives
SEARCH_SECONDS = 30  # one search of main for a quote: past it the quote is not checked, and that is a problem
SPEC_MARK = '(spec:'  # the PRD line of a requirement that came out of a functional spec carries this
FIELDS = {'touches', 'nothing_exists', 'unserved', 'missing'}
FORM = '%s requirement %s: each file is {"path": a file in the project, "quote": a line from it}'


def said(words):
    """Does `missing` say something: three letters or digits once format and space characters are dropped, and not
    only "none", "nothing" or "n/a"?"""
    text = ''.join(c for c in words if unicodedata.category(c)[0] not in 'CZ') if isinstance(words, str) else ''
    return sum(c.isalnum() for c in text) >= 3 and text.lower().rstrip('.') not in ('none', 'nothing', 'n/a')


def at(text, key):
    """The line of a requirement's entry in the trace file, so a problem can name it."""
    return next((n for n, x in enumerate(text.splitlines(), 1) if re.search(r'"%s"\s*:' % re.escape(key), x)), 1)


def read(root, ref, wave_dir):
    """(the text, the trace as a dict), or (the text, a problem line). From `ref` if given, else the working tree."""
    path = '%s/trace.json' % wave_dir.rstrip('/')
    file = Path(root) / path
    text = (tasks.show(root, ref, path) or '') if ref else file.read_text(encoding='utf-8') if file.is_file() else ''
    try:
        data = json.loads(text) if text.strip() else {}
    except ValueError as e:
        return text, '%s:%d: not valid JSON (%s)' % (path, getattr(e, 'lineno', 1), e)
    if not isinstance(data, dict):
        return text, '%s:1: the trace is an object with one entry for each requirement' % path
    return text, data


def entry_problems(root, ref, where, rid, e, lines, cfg=None):
    """What is wrong with one requirement's entry; `lines` keeps the lines of the files already read, by path."""
    if not isinstance(e, dict) or not (e.get('touches') or e.get('nothing_exists')) or set(e) - FIELDS:
        return ['%s requirement %s needs "touches" (files, each with a quoted line) or "nothing_exists"' % (where, rid)]
    if 'nothing_exists' in e:
        ok = isinstance(e['nothing_exists'], str) and e['nothing_exists'].strip() and len(e) == 1
        return (
            [] if ok else ['%s requirement %s: "nothing_exists" is the words searched for, written out' % (where, rid)]
        )
    free = e.get('unserved', {})
    if not isinstance(free, dict) or not all(
        isinstance(k, str) and isinstance(v, str) and v.strip() for k, v in free.items()
    ):
        return ['%s requirement %s: "unserved" is {"<area>": "why no task changes it"}' % (where, rid)]
    if 'missing' in e and not said(e['missing']):
        return ['%s requirement %s: "missing" says what is partly there, in three letters or more' % (where, rid)]
    out = []
    for t in e['touches'] if isinstance(e['touches'], list) else [None]:
        path, quote = (t.get('path'), t.get('quote')) if isinstance(t, dict) else (None, None)
        if not isinstance(path, str) or not isinstance(quote, str) or tasks.path_problem(path):
            out.append(FORM % (where, rid))
            continue
        quote = quote.strip()
        if ref and path not in lines:
            text = tasks.show(root, ref, path)
            lines[path] = None if text is None else {x.strip() for x in text.splitlines()}
        bad = None
        if ref and lines[path] is None:
            bad = '%s is not a file on main' % path
        elif not SHORT <= len(quote) <= LONG or '\n' in quote:
            bad = 'the quote for %s is one line of %d to %d characters' % (path, SHORT, LONG)
        elif leaks.scan_text(quote, [], 'builtin') or leaks.local_refs(quote):
            bad = 'the quote for %s holds a name, a key or a path: quote another line' % path
        elif ref and quote not in lines[path]:
            bad = 'the line quoted for %s is not in that file on main' % path
        elif (
            ref
            and (
                found := run(['git', 'grep', '-F', '-l', '-e', quote, ref], cwd=str(root), timeout=SEARCH_SECONDS)
            ).returncode
            == 124
        ):
            bad = (
                'the quote for %s is not checked: the search of main ran out of time (it could be in many files)' % path
            )
        elif ref and len(found.stdout.split()) > COMMON:
            bad = 'the line quoted for %s is in more than %d files, so it proves nothing: quote a line of its own' % (
                path,
                COMMON,
            )
        sym = t.get('symbol')
        if not bad and ref and cfg is not None and codemap.on(cfg) and isinstance(sym, str) and sym.strip():
            bad = missing_symbol(root, ref, path, sym.strip())
        out += ['%s requirement %s: %s' % (where, rid, bad)] * bool(bad)
    return out


def missing_symbol(root, ref, path, sym):
    """A sentence when the code map says the name a touch is about is not in the file, else ''."""
    from plandecide import namelookup

    rec = codemap.ask(root, ref, 'file_record', path) or {}
    if not rec or (rec.get('how') == 'size' and not rec.get('symbols')):
        return ''
    answer, _ = namelookup.resolve(rec, lambda p: tasks.show(root, ref, p), sym, path)
    return (
        'the symbol "%s" is not a name in %s' % (codemap.plain(sym), codemap.plain(path, None)) * (answer == 'absent')
    )


def covers(task_path, touched):
    """Does a task's path (a file, a folder or a pattern) take in the touched file?"""
    rx = glob_re(task_path if '*' in task_path else task_path.rstrip('/') + '/**')
    return task_path == touched or bool(rx.match(touched))


def sound(data, rtexts, retired):
    """The entries that are well formed, for a requirement that exists (the files are read apart, by `problems`)."""
    return {
        r: e for r, e in data.items() if r in rtexts and r not in retired and not entry_problems(0, 0, '', r, e, {})
    }


def area_problems(root, ref, path, text, good, parsed):
    """Each area a requirement's trace touches is named by a task that serves it, or the entry says why not."""
    out = []
    for rid, e in sorted(good.items()):
        areas = lambda paths: (codemap.ask(root, ref, 'matching', paths) or {}).get('areas')  # noqa: E731
        touched = {a for t in e.get('touches', []) for a in areas([t['path']]) or []}
        serving = [
            t['paths']
            for w in parsed.values()
            if isinstance(w, dict) and isinstance(w.get('tasks'), list)
            for t in w['tasks']
            if isinstance(t, dict) and rid in (t.get('requirements') or []) and isinstance(t.get('paths'), list)
        ]
        served = {a for paths in serving for a in areas(paths) or []}
        for a in sorted(touched - served - set(e.get('unserved', {}))):
            out.append(
                '%s:%d: requirement %s touches the area %s and no task that serves it names that area. Add the path '
                'to a task, or say in "unserved" why none changes it' % (path, at(text, rid), rid, codemap.plain(a))
            )
    return out


def problems(root, ref, wave_dir, rtexts, retired, parsed, texts, notes, cfg=None):
    """The trace's problems as `file:line: what`; what it counted goes to `notes`. `rtexts` is {requirement id: its PRD
    line}. With no trace file and no requirement from a spec there is nothing to hold."""
    from planning import trace_words

    from .plan import line_of

    path = '%s/trace.json' % wave_dir.rstrip('/')
    text, data = read(root, None, wave_dir)
    if isinstance(data, str):
        return [data]
    from plandecide import rows

    def of_a_table(line):  # the trace entry of the whole-table unit it came from covers a row of it
        return rows.row_of(line) in rtexts

    spec = sorted(
        r
        for r, line in rtexts.items()
        if SPEC_MARK in line and r not in retired and r not in data and not of_a_table(line)
    )
    out, lines = ['%s:1: requirement %s comes from a functional spec and has no trace' % (path, r) for r in spec], {}
    for rid, e in data.items():
        if rid in retired or rid not in rtexts:
            why = 'retired' if rid in retired else 'not in the PRD'
            out.append('%s:%d: requirement %s is %s' % (path, at(text, rid), rid, why))
        else:
            out += entry_problems(root, ref, '%s:%d:' % (path, at(text, rid)), rid, e, lines, cfg)
    notes += trace_words.summary(rtexts, retired, data)
    good = sound(data, rtexts, retired)
    if ref and cfg is not None and codemap.on(cfg):
        from planning import contradiction

        notes += contradiction.notes(
            root, ref, {r: e['nothing_exists'] for r, e in good.items() if 'nothing_exists' in e}
        )
    tree = git(root, 'ls-tree', '-r', '--name-only', ref, check=False).stdout.splitlines() if ref else []
    if ref and cfg is not None and codemap.on(cfg):
        out += area_problems(root, ref, path, text, good, parsed)
    for wpath, w in parsed.items():
        for t in [t for t in (w.get('tasks') if isinstance(w, dict) else 0) or [] if isinstance(t, dict)]:
            mine = [good[r] for r in t.get('requirements') or [] if isinstance(r, str) and r in good]
            files = [x['path'] for e in mine for x in e.get('touches', [])]
            made = [p for p in t.get('creates') or [] if tasks.show(root, ref, p) is None] if ref else t.get('creates')
            if mine and not (t.get('outside_trace') or '').strip():
                for p in (p for p in t.get('paths') or [] if isinstance(p, str) and p not in (made or [])):
                    first = next((f for f in [f for f in tree if covers(p, f)] or [p] if f not in files), None)
                    if first:
                        out.append(
                            '%s:%d: task %s changes %s%s, which no requirement it serves touches in the trace. Name '
                            'the reason in "outside_trace", list it under "creates" as well as "paths" if it is new (a '
                            'file already on main is not new), or add it to the trace'
                            % (
                                wpath,
                                line_of(texts[wpath], t.get('id')),
                                t.get('id'),
                                p,
                                '' if first == p else ' (the first file outside it is %s)' % first,
                            )
                        )
    return out


def holds(root, ref, reason, items):
    """The keys of the tasks (`items`, as the queue reads them) that a problem of the trace file holds: the tasks that
    serve the requirement it is about; when it is about none of theirs or about the whole file, every task of a
    requirement that came from a spec, or where there is none, every task. Never none: a trace fault that holds
    nothing would let the queue open what the check refused."""
    from .plan import requirement_texts

    m = re.match(r'requirement (\S+?)(?::| )', reason)
    mine = [t['key'] for t in items if m and m.group(1) in t.get('requirements', [])]
    prd = requirement_texts(tasks.show(root, ref, 'docs/program/PRD.md') or '')
    spec = {r for r, line in prd.items() if SPEC_MARK in line}
    return mine or [t['key'] for t in items if spec & set(t.get('requirements', []))] or [t['key'] for t in items]
