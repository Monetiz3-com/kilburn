"""Writing the map of one commit from the file list and what was read: areas, resolved imports, the graph between
areas, the tests of each file, the index and the words. Output is sorted and holds no time and no absolute path."""

import json
import os

from readers import modules, notebook, pyread, pytestconf, testfiles  # noqa: F401
from readers.links import stand_for

from sfk import common, evidence

from . import areas as areas_mod
from . import gitio, render, resolve, store, testmap, tools

FORMAT = 1
TOO_BIG = 1500  # lines: a file over this is too large to read in one go
HOT = 10  # hot spots listed per area and for the project
MIN_SHARE = 0.5  # below this share of internal imports resolved, "no importers found" is "cannot tell"
WORTH_TESTING = 5  # a code file under this many lines is not listed as untested
PAIRS = 10  # file pairs kept for an area-to-area edge
TOP_EDGES = 15


def write_json(path, obj):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(obj, sort_keys=True, separators=(',', ':')) + '\n')  # dumps uses the fast encoder


def groups(rows):
    """The top of the tree: each area belongs to its top-level folder (or `root`), the few dozen things a person can
    read at once; each group opens into its areas."""
    out = {}
    for a in rows:
        first = a['root'].split('/')[0]
        g = out.setdefault(
            'root' if first in ('', 'root', '(small)') else first, {'areas': 0, 'files': 0, 'lines': 0, 'code_lines': 0}
        )
        g['areas'] += 1
        for k in ('files', 'lines', 'code_lines'):
            g[k] += a[k]
    return [dict(name=k, **out[k]) for k in sorted(out)]


def cycles(nodes, edges):
    """Groups of areas that import each other round and round (strongly connected, more than one), sorted."""
    seen, low, stack, on, found, n = {}, {}, [], set(), [], [0]
    out = {a: sorted(b for (x, b) in edges if x == a) for a in nodes}

    def visit(v):
        seen[v] = low[v] = n[0]
        n[0] += 1
        stack.append(v)
        on.add(v)
        for w in out[v]:
            if w not in seen:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], seen[w])
        if low[v] == seen[v]:
            group = []
            while True:
                w = stack.pop()
                on.discard(w)
                group.append(w)
                if w == v:
                    break
            if len(group) > 1:
                found.append(sorted(group))

    for v in sorted(nodes):
        if v not in seen:
            visit(v)
    return sorted(found)


def write(out, commit, entries, keys, fetch, root, helper=None, hist=None):
    """`fetch(key)` gives a file's kept record as text: records are read one at a time, never all held at once."""

    def rec(i):
        return json.loads(fetch(keys[i]) or '{}') if keys[i] else {}

    skip_of, lines_of = [e[5] for e in entries], [0] * len(entries)
    mixed = {}  # a notebook: its code cells and its other cells are counted apart, by what each is
    for i in range(len(entries)):
        if keys[i]:
            r = rec(i)
            skip_of[i] = r.get('skip', '')
            lines_of[i] = r.get('lines', 0) if not skip_of[i] else 0
            if 'code_lines' in r and not skip_of[i]:
                mixed[i] = (r['code_lines'], r.get('doc_lines', 0), r.get('kernel') or entries[i][3])
    counted_by_path = sorted(
        (i for i in range(len(entries)) if keys[i] and not skip_of[i]), key=lambda i: entries[i][0]
    )
    same = common.generated_or_copied(  # one rule, the kit's
        {entries[i][0]: entries[i][1] for i in counted_by_path},
        lines={entries[i][0]: lines_of[i] for i in counted_by_path}.get,
    )
    original = {entries[i][1]: entries[i][0] for i in counted_by_path if same.get(entries[i][0]) != 'copy'}
    dup_of = {  # a copy is counted once, through the file the kit's rule kept (which need not come first by name)
        entries[i][0]: original[entries[i][1]]
        for i in counted_by_path
        if same.get(entries[i][0]) == 'copy' and entries[i][1] in original
    }
    live = [i for i, e in enumerate(entries) if e[5] != 'vendored']
    paths = [entries[i][0] for i in live]
    w_all = [0 if entries[i][0] in dup_of else lines_of[i] for i in live]
    w_code = [(mixed[i][0] if w and i in mixed else w) if entries[i][4] == 'code' else 0 for w, i in zip(w_all, live)]
    blobs = {}

    def read(path):  # a small workspace file, read from git by the one path asked for
        if path not in blobs:
            with gitio.Blobs(root) as b:
                data = b.read(entries[live[paths.index(path)]][1])
            blobs[path] = (data or b'')[:100000].decode('utf-8', 'replace')
        return blobs[path]

    n_files = [1 if entries[i][4] == 'code' else 0 for i in live]
    found = areas_mod.discover(paths, w_all, w_code, n_files, [entries[i][0] in dup_of for i in live], read)
    area_of = {paths[m]: a[0] for a in found for m in a[2]}
    counted = [i for i in range(len(entries)) if keys[i] and not skip_of[i]]
    pkgs, scala = {}, {}  # the package of a Java, Kotlin or C# file; the packages and names of a Scala file
    for i in counted:
        if entries[i][3] in ('Java', 'Kotlin', 'C#'):
            pkg = rec(i).get('pkg')
            if pkg:
                pkgs[entries[i][0]] = pkg
        if entries[i][3] in (*resolve.SCALA, 'Kotlin') and entries[i][0] not in dup_of:
            r = rec(i)
            scala[entries[i][0]] = {k: list(r.get(k, ())) for k in ('decl', 'vis')}
            scala[entries[i][0]]['pkg'] = r.get('pkg', '')
    roots = sorted(areas_mod.find_roots(paths, read), key=lambda x: -len(x))

    def module_of(path):  # the folder of the nearest build file above a path: one build module
        return next((r for r in roots if not r or path.startswith(r + '/')), '')

    links = {entries[i][0] for i in live if skip_of[i] == 'link'}  # a symlink's text is the path it points to
    real = stand_for({p: read(p) for p in links}, {p for p in paths if p not in links})  # a link's other names
    builds = {
        p: read(p)
        for p in paths
        if os.path.basename(p) in ('build.sbt', 'pom.xml') or p.endswith(('build.gradle', 'build.gradle.kts'))
    }
    resolvers = resolve.make(
        paths + sorted(set(real) - set(paths)),
        read,
        pkgs,
        scala,
        module_of,
        modules.graph(builds),
        testfiles.in_test_folder,
    )
    maybe = set()  # (importer, file) pairs where the name is declared in several files and nothing says which

    def through_links(got):
        """An import that landed on a link or a path under a linked folder is one of the real file; if the link
        stands for no project file, it is unresolved."""
        for g in got:
            if g['kind'] == 'file':
                g['to'] = real.get(g['to'], g['to'])
                if g['to'] in links:
                    g['kind'] = 'unresolved'
        return got

    confs = {
        os.path.dirname(p): pytestconf.patterns(read(p)) for p in paths if os.path.basename(p) in pytestconf.CONFIGS
    }
    imports, edges, stats, passes, tests, unclear, cut_dirs = {}, {}, {}, set(), set(), set(), set()
    for i in counted:
        e, p = entries[i], entries[i][0]
        r = rec(i)
        if (
            p in dup_of
        ):  # a copy is a stub with no names or tests, but its relative imports are its own: beside other files
            r = {'raw': r['raw']} if 'raw' in r else {}
        if r.get('passes'):
            passes.add(p)
        if (
            e[4] == 'code' and p not in dup_of
        ):  # a test: the kit says so, or the folder says maybe and the file is written with a test framework
            kind = evidence.test_kind(p)
            if (
                kind == 'test'
                or testfiles.named(p)
                or pytestconf.configured(p, confs)
                or (e[3] == 'Scala' and testfiles.by_place(p))
                or ((kind == 'maybe' or e[3] == 'Scala') and testfiles.uses_framework(r.get('raw', ())))
            ):
                tests.add(p)
            elif kind == 'maybe':
                unclear.add(p)  # in a test folder, but nothing says it is a test: cannot tell
        lang = r.get('kernel') or e[3]  # a notebook's imports are those of its kernel's language
        if 'raw' in r and lang in resolvers:
            res = resolvers[lang]
            got = through_links(
                res.imports(p, r['raw'], r) if getattr(res, 'wants_rec', False) else res.imports(p, r['raw'])
            )
            imports[p] = json.dumps(got)
            s = stats.setdefault(lang, {'resolved': 0, 'unresolved': 0, 'external': 0})
            for g in got:
                s['resolved' if g['kind'] == 'file' else g['kind']] += 1
                cut_dirs.update(g.get('cut', ()))
            targets = sorted({g['to'] for g in got if g['kind'] == 'file' and g['to'] != p})
            maybe |= {(p, g['to']) for g in got if g.get('may')} - {(p, g['to']) for g in got if not g.get('may')}
            if targets:
                edges[p] = targets
    code = sorted(entries[i][0] for i in counted if entries[i][4] == 'code' and entries[i][0] not in unclear)
    cov, named_only = testmap.cover(code, edges, passes, tests)
    unclear |= named_only  # the same name elsewhere is not a pairing: such a file is not called untested
    tests_for = {}
    for f, hits in cov.items():
        for t, _by in hits:
            tests_for.setdefault(t, set()).add(f)

    pairs, weight = {}, {}
    for src, dsts in edges.items():
        for dst in dsts:
            a, b = area_of.get(src), area_of.get(dst)
            if a and b and a != b:
                weight[(a, b)] = weight.get((a, b), 0) + 1
                pairs.setdefault((a, b), []).append([src, dst])
    skipped, langs, summary, index, big, names = {}, {}, [], [], [], []
    kinds, copies = {}, {'files': 0, 'lines': 0, 'bytes': 0}
    scored = sorted(
        (
            (hist['changes'][entries[i][0]] * lines_of[i], entries[i][0], i)
            for i in counted
            if hist['changes'].get(entries[i][0])
        ),
        key=lambda t: (-t[0], t[1]),
    )  # hot spots: how much a file changed times how big it is
    level_of = {
        p: 'high' if r < max(1, len(scored) // 10) else 'med' if r < max(1, len(scored) * 4 // 10) else 'low'
        for r, (_, p, _) in enumerate(scored)
    }
    hot = [
        {
            'path': p,
            'lines': lines_of[i],
            'changes': hist['changes'][p],
            'level': level_of[p],
            'area': area_of.get(p, ''),
        }
        for _, p, i in scored[:HOT]
    ]
    for i, e in enumerate(entries):
        if skip_of[i]:
            r = rec(i) if keys[i] else {}
            s = skipped.setdefault(skip_of[i], {'files': 0, 'bytes': 0, 'lines': 0 if 'lines' in r else None})
            s['files'] += 1
            s['bytes'] += e[2]
            if skip_of[i] == 'submodule':  # named, not only counted: it is another project's code
                s.setdefault('paths', []).append(e[0])
            if skip_of[i] == 'vendored':  # not in any area, but its size is kept for a task that names it
                index.append('%s\t-\t-\tvendored\t%d\t%s\t' % (store.esc(e[0]), e[2], e[4]))
            if 'lines' in r and s['lines'] is not None:
                s['lines'] += r['lines']
    os.makedirs(os.path.join(out, 'areas'))
    for aid, aroot, members, over, merged in found:
        files, alang, nlines, ncount, ntests, ncode, acode = [], {}, 0, 0, 0, 0, 0
        found_tests, untested, abig, ahot = {}, [], [], []
        for m in members:
            i = live[m]
            e = entries[i]
            f = {'path': e[0], 'lang': e[3] or 'Other', 'bytes': e[2], 'blob': e[1]}
            if skip_of[i]:
                f['skipped'] = skip_of[i]
                if keys[i]:
                    r = rec(i)
                    if 'lines' in r:
                        f['lines'] = r['lines']
            elif e[0] in dup_of:  # a copy is a stub: where it is, whose it is, its size; counted nowhere
                f.update(lines=lines_of[i], copy_of=dup_of[e[0]])
                for k, v in (('files', 1), ('lines', lines_of[i]), ('bytes', f['bytes'])):
                    copies[k] += v
            else:
                r = rec(i)
                f.update(lines=r.get('lines', 0), how=r.get('how', 'size'))
                if 'symbols' in r:
                    f['symbols'] = r['symbols']
                    if r.get('cut'):
                        f['cut'] = True
                if helper and helper['ctags'] and e[4] == 'code' and e[3] != 'Python':
                    tags = fetch(tools.key(helper['ctags'], e[1]))
                    if tags is not None:  # the tool's names replace the rules' for this file, and the record says so
                        f['symbols'], f['source'] = json.loads(tags), 'ctags'
                names += [
                    '%s\t%d\t%s\t%s' % (store.esc(e[0]), x['line'], store.esc(x['kind']), store.esc(x['name']))
                    for x in f.get('symbols', ())
                ]
                names += ['%s\t0\tcut\t' % store.esc(e[0])] * bool(f.get('cut'))  # a mark: this file's names are cut
                if e[0] in imports:
                    f['imports'] = json.loads(imports[e[0]])
                if 'error' in r:
                    f['error'] = r['error']
                if e[0] in tests_for:
                    f['test_for'] = sorted(tests_for[e[0]])
                if e[0] in passes:
                    f['passes'] = True
                if e[0] in hist['pairs']:
                    f['co_change'] = [{'path': p, 'times': n, 'share': sh} for p, n, sh in hist['pairs'][e[0]]]
                if f['lines'] > TOO_BIG and e[4] == 'code':  # code only: a long document or data file is not "too big"
                    f['flags'] = ['too_big']
                    big.append({'path': e[0], 'lines': f['lines'], 'area': aid})
                    abig.append(e[0])
                if e[0] in level_of:
                    ahot.append(
                        {'path': e[0], 'lines': f['lines'], 'changes': hist['changes'][e[0]], 'level': level_of[e[0]]}
                    )
                nlines, ncount = nlines + f['lines'], ncount + 1
                if i in mixed:  # code cells are code in the kernel's language, the rest is documents
                    code_n, doc_n, kernel = mixed[i]
                    f['kernel'] = kernel
                    parts = [(kernel, 'code', code_n, True)] + ([('Markdown', 'doc', doc_n, False)] if doc_n else [])
                else:
                    parts = [(f['lang'], e[4], f['lines'], True)]
                for plang, pkind, pn, first in parts:
                    kinds[pkind] = kinds.get(pkind, 0) + pn
                    acode += pn if pkind == 'code' else 0
                    alang[plang] = alang.get(plang, 0) + pn
                    t = langs.setdefault(plang, {'files': 0, 'lines': 0, 'bytes': 0, 'kind': pkind, 'how': {}})
                    t['files'] += first
                    t['lines'] += pn
                    t['bytes'] += f['bytes'] if first else 0
                    if first:
                        t['how'][f['how']] = t['how'].get(f['how'], 0) + 1
                ncode += e[4] == 'code' and e[0] not in tests and e[0] not in unclear
                if e[0] in tests:
                    ntests += 1
                elif e[4] == 'code' and e[0] in cov:
                    for t_path, by in cov[e[0]]:
                        found_tests.setdefault((t_path, by), []).append(e[0])
                elif e[4] == 'code' and e[0] not in unclear and f['lines'] >= WORTH_TESTING and e[0] not in passes:
                    untested.append(e[0])
            files.append(f)
            index.append(
                '%s\t%s\t%s\t%s\t%d\t%s\t%s'
                % (
                    store.esc(f['path']),
                    (mixed[i][0] if i in mixed else f.get('lines', '-')) if not skip_of[i] else '-',
                    aid,
                    skip_of[i],
                    f['bytes'],
                    e[4],
                    store.esc(f.get('copy_of', '')),
                )
            )
        row = {'id': aid, 'root': aroot, 'files': ncount, 'lines': nlines, 'languages': alang, 'oversize': over}
        unsure = sum(1 for m in members if paths[m] in unclear)
        row.update(test_files=ntests, untested_files=len(untested), code_files=ncode, code_lines=acode)
        row['has_tests'] = True if ntests or found_tests else ('cannot tell' if unsure else False)
        if merged:
            row['merged'] = merged
        if aroot.rsplit('/', 1)[-1].startswith('(copies'):
            row['copies_only'] = True  # nothing here is counted: every file is a copy of one elsewhere
        summary.append(row)
        near = {}  # file pairs that change together, with at least one file here, each once
        for f in files:
            for c in f.get('co_change', []):
                near[tuple(sorted((f['path'], c['path'])))] = (c['times'], c['share'])
        outs = [(b, n) for (a, b), n in sorted(weight.items()) if a == aid]
        ins = [(a, n) for (a, b), n in sorted(weight.items()) if b == aid]
        write_json(
            os.path.join(out, 'areas', aid + '.json'),
            {
                'id': aid,
                'root': aroot,
                'commit': commit,
                'files': files,
                'tests': [{'path': t, 'by': by, 'for': sorted(fs)} for (t, by), fs in sorted(found_tests.items())],
                'untested': sorted(untested),
                'too_big': sorted(abig),
                'hot': sorted(ahot, key=lambda h: (-h['changes'] * h['lines'], h['path']))[:HOT],
                'co_change': [
                    {'a': x, 'b': y, 'times': n, 'share': sh}
                    for (x, y), (n, sh) in sorted(near.items(), key=lambda kv: (-kv[1][0], kv[0]))[:30]
                ],
                'imports_out': [{'area': b, 'imports': n, 'files': pairs[(aid, b)][:PAIRS]} for b, n in outs],
                'imports_in': [{'area': a, 'imports': n, 'files': pairs[(a, aid)][:PAIRS]} for a, n in ins],
            },
        )
    limits = {}
    for lang, s in sorted(stats.items()):
        internal = s['resolved'] + s['unresolved']
        share = round(s['resolved'] / internal, 3) if internal else None
        limits[lang] = dict(
            s, internal=internal, share=share, trust='ok' if share is None or share >= MIN_SHARE else 'cannot tell'
        )
    top_edges = sorted(weight.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_EDGES]
    top = {
        'format': FORMAT,
        'commit': commit,
        'reader': store.READER,
        'python': store.PYTHON,
        'totals': {
            'files': sum(a['files'] for a in summary),
            'lines': sum(a['lines'] for a in summary),
            'code_lines': kinds.get('code', 0),
            'doc_lines': kinds.get('doc', 0),
            'data_lines': kinds.get('data', 0),
            'bytes': sum(t['bytes'] for t in langs.values()),
            'languages': {k: langs[k] for k in sorted(langs)},
        },
        'skipped': {k: skipped[k] for k in sorted(skipped)},
        'areas': summary,
        'groups': groups(summary),
        'copies': copies,
        'graph': {
            'edges': [{'from': a, 'to': b, 'imports': n} for (a, b), n in top_edges],
            'edges_total': len(weight),
            'cycles': cycles([a['id'] for a in summary], set(weight)),
        },
        'history': {k: v for k, v in hist['meta'].items() if k != 'new'},  # how many were new is not the commit's
        'hot': hot,
        'too_big': {
            'limit': TOO_BIG,
            'count': len(big),
            'worst': sorted(big, key=lambda b: (-b['lines'], b['path']))[:5],
        },
        'limits': {
            'imports': limits,
            'cut_dirs': sorted(cut_dirs)[:50],  # packages with more files than one import follows: reach is not told
            'unread_configs': sorted(set(resolvers['JavaScript'].unread)),  # tsconfig files it could not follow
            'size_only': sorted(k for k, t in langs.items() if set(t['how']) == {'size'} and t['kind'] == 'code'),
            'tools': {'ctags': (helper or {}).get('ctags'), 'skipped': (helper or {}).get('skipped') or None},
        },
    }
    files = {}  # name -> text: map.json comes last and records each size, so a file cut short is seen
    for name, rows in (
        ('index.tsv', index),
        ('names.tsv', names),
        (
            'edges.tsv',
            [
                '%s\t%s%s' % (store.esc(s), store.esc(d), '\tmay' * ((s, d) in maybe))
                for s, ds in edges.items()
                for d in ds
            ],
        ),
        ('passes.txt', [store.esc(p) for p in passes]),
    ):
        files[name] = '\n'.join(sorted(rows)) + ('\n' if rows else '')
    files['top.md'] = render.top_text(top)
    for name, text in files.items():
        with open(os.path.join(out, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    top['sizes'] = {name: len(text.encode()) for name, text in files.items()}
    write_json(os.path.join(out, 'map.json'), top)
