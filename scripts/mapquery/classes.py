"""`classes`: what kind of file each file a task names is, so a plan can refuse a generated, data or lock file named
without saying it is regenerated, and can see the largest single file named. A question put to a built map."""

from codemap import query
from readers.langs import classify

MAX_FILES = 20


def klass(why, kind, path):
    if why == 'vendored':
        return 'vendored'
    if why in ('generated', 'minified'):
        return 'generated'
    if classify(path)[0] == 'Lock file':
        return 'lock'
    if classify(path)[0] == 'Other':
        return 'unknown'  # a kind the kit does not know is not data: it cannot tell, and asks nothing of it
    return kind if kind in ('code', 'doc', 'data') else 'data'


def classes(root, commit, patterns, limit=MAX_FILES):
    """{'files': [{'path', 'class', 'lines'}] (the first `limit` by path), 'total': files matched, 'cut': more than
    `limit` matched, 'largest': {'path', 'lines'} or None}: `class` is generated, data, lock, vendored, code, doc or
    unknown (a kind of file the kit has no name for)."""
    got = query.prepared(root, commit)
    rows = got[1] if got else []
    seen, found = set(), []
    for (path, count, _area, why, size, kind, _orig), parts in rows:
        if path in seen or not any(query.glob_match(p, parts) for p in patterns):
            continue
        seen.add(path)
        found.append({'path': path, 'class': klass(why, kind, path), 'lines': size // 40 if count is None else count})
    found.sort(key=lambda f: f['path'])
    big = max(found, key=lambda f: (f['lines'], f['path']), default=None)
    return {
        'files': found[:limit],
        'total': len(found),
        'cut': len(found) > limit,
        'largest': {'path': big['path'], 'lines': big['lines']} if big else None,
    }
