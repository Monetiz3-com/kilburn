"""`reach`: who imports some files, and which tests cover them, from a kept map. A question put to a built map, so it
lives beside `find` and `classes`; nothing here writes the map."""

import os

from codemap import query, store

REACH_TOP = 20
BARREL_HOPS = 6  # barrels passed on through one after another: further than this, reach says it cannot tell
WORDS = 'static imports only: files that import these, not callers. Reach lowers risk and proves nothing'


def _edges(root, commit):
    """(who imports each file, the files that only pass names on) for a kept map."""
    base = query.kept_file(root, commit, '')

    def read(path):
        rev, passes, may = {}, set(), set()
        with open(path, encoding='utf-8') as f:
            for ln in f:
                src, _, rest = ln.rstrip('\n').partition('\t')
                dst, _, flag = rest.partition('\t')
                rev.setdefault(store.unesc(dst), []).append(store.unesc(src))
                if flag:  # the name is declared in several files and nothing says which one this file uses
                    may.add((store.unesc(src), store.unesc(dst)))
        try:
            with open(os.path.join(base, 'passes.txt'), encoding='utf-8') as f:
                passes = {store.unesc(ln.rstrip('\n')) for ln in f if ln.strip()}
        except OSError:
            pass
        return rev, passes, may

    return query.memo(os.path.join(base, 'edges.tsv'), read)


def parents(path):
    """The folders above a file, nearest first (`a/b/c.py`: `a/b`, `a`)."""
    return [path.rsplit('/', n)[0] for n in range(1, path.count('/') + 1)]


def through(rev, starts, known):
    """The files `starts` and everything they import, directly or through other files, by the map's edges, with the
    `__init__.py` of each folder a file sits in (importing a module runs its packages' first), sorted."""
    forward = {}
    for dst, srcs in rev.items():
        for src in srcs:
            forward.setdefault(src, set()).add(dst)
    seen, todo = set(), list(starts)
    while todo:
        path = todo.pop()
        if path not in seen:
            seen.add(path)
            todo.extend(forward.get(path, ()))
            todo.extend(i for i in (d + '/__init__.py' for d in parents(path)) if i in known)
    return sorted(seen)


def reach(root, commit, paths, most=REACH_TOP, closure=False):
    """Who imports these files (one hop further through a file that only passes names on), the tests that cover them,
    and how far to trust it. Counts are exact; the list of importers is cut at `most` (REACH_TOP if not given; None
    gives them all) and says so. With `closure`: {'files': every file `paths` import, through others}, nothing else."""
    got, links, m = query.prepared(root, commit), _edges(root, commit), query.top(root, commit)
    if got is None or links is None or m is None:
        return None
    if closure:
        return {'files': through(links[0], paths, {r[0] for r in got[0]})}
    rows, split, _folders = got
    rev, passes, may = links
    area_of = {r[0]: r[2] for r in rows}
    want, unmatched, left_out = set(), [], []
    for pat in paths:  # a path is read as `matching` reads it: a folder is all under it, `*` and `**` are patterns
        hit = {r[0] for r, parts in split if r[3] == '' and query.glob_match(pat, parts)}
        want |= hit
        if not hit:  # a file the map left out (generated, too large) is there, and tells nothing: not "no such file"
            (left_out if any(query.glob_match(pat, parts) for _, parts in split) else unmatched).append(pat)
    found = {}  # importer -> via
    for p in sorted(want):
        for src in rev.get(p, ()):
            found.setdefault(src, '')
    frontier = sorted(found)
    for _ in range(BARREL_HOPS):  # a barrel that passes on another barrel: followed, but only so far
        step = []
        for src in frontier:
            for hop in rev.get(src, ()) if src in passes else ():
                if hop not in found:
                    found[hop] = src
                    step.append(hop)
        frontier = step
    stopped = any(s in passes for s in frontier)  # a barrel whose importers were not looked at: nothing is told of them
    found = {s: v for s, v in found.items() if s not in want}
    mine = sorted({area_of[p] for p in want if p in area_of})
    maybe = {s for s in found if all((s, w) in may for w in want if s in rev.get(w, ()))}  # only by an ambiguous name
    listed = [
        dict(path=s, area=area_of.get(s, ''), **({'via': v} if v else {}), **({'may': True} if s in maybe else {}))
        for s, v in sorted(found.items())
    ]
    outside = {}
    for s in found:
        if area_of.get(s) not in mine:
            outside[area_of.get(s, '')] = outside.get(area_of.get(s, ''), 0) + 1
    tests, langs, blind, copies = [], set(), [], {}
    for aid in mine:
        a = query.area(root, commit, aid) or {}
        for f in a.get('files', []):
            if f['path'] in want and 'copy_of' in f:
                copies[f['path']] = f['copy_of']  # who imports THIS path is known; its own imports are its original's
            elif f['path'] in want:
                langs.add(f['lang'])
                if (
                    f.get('how', 'size') == 'size'
                    or m['limits']['imports'].get(f['lang'], {}).get('trust') == 'cannot tell'
                    or (
                        f['lang'] in query.JS_FAMILY
                        and any(query.under(f['path'], c) for c in m['limits'].get('unread_configs', ()))
                    )
                    or os.path.dirname(f['path']) in m['limits'].get('cut_dirs', ())
                ):
                    blind.append(f['path'])
        tests += [{'path': t['path'], 'by': t['by']} for t in a.get('tests', []) if want & set(t['for'])]
    return {
        'paths': sorted(want),
        'areas': mine,
        'importers': listed if most is None else listed[:most],
        'importers_total': len(listed),
        'may_total': len(maybe),
        'cut': most is not None and len(listed) > most,
        'outside': {k: outside[k] for k in sorted(outside)},
        'tests': sorted(tests, key=lambda t: (t['path'], t['by'])),
        # a pattern that matches no file tells nothing; nor does a file whose barrels were followed only so far
        'cannot_tell': sorted(blind + left_out + unmatched + (sorted(want) if stopped else [])),
        'unmatched': unmatched,
        'left_out': left_out,
        'copies': {k: copies[k] for k in sorted(copies)},
        'languages': {k: v.get('share') for k, v in m['limits']['imports'].items() if k in langs},
        'how': WORDS,
    }
