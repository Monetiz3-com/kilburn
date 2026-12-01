"""Reading a kept map: the project page, an area, one file, the files that match some task paths. A function returns
None when no map is kept for that commit; `ensure` builds one first."""

import difflib
import json
import os
import re

from . import store

JS_FAMILY = ('JavaScript', 'TypeScript', 'Vue', 'Svelte')  # read by one resolver


def under(path, config):
    """True when `path` is in the folder of the config file `config`: where that config applies."""
    return not os.path.dirname(config) or path.startswith(os.path.dirname(config) + '/')


def _dir(root, commit):
    return os.path.join(store.folder(root), commit[:12])


def kept_file(root, commit, name):
    """The path of one file kept with a commit's map (`names.tsv`): for what asks a built map and never writes it."""
    return os.path.join(_dir(root, commit), name)


def _json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def top(root, commit):
    return _json(os.path.join(_dir(root, commit), 'map.json'))


def area(root, commit, area_id):
    if not re.fullmatch(r'[\w.()~%-]+', area_id or ''):
        return None
    return _json(os.path.join(_dir(root, commit), 'areas', area_id + '.json'))


_MEMO = {}  # what a kept map's files give once read, kept while the file is unchanged (a plan check asks many times)


def memo(path, make, tag=''):
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, tag, st.st_mtime_ns, st.st_size)
    if key not in _MEMO:
        if len(_MEMO) > 8:
            _MEMO.clear()
        _MEMO[key] = make(path)
    return _MEMO[key]


def _rows(path):
    with open(path, encoding='utf-8') as f:
        rows = [ln.rstrip('\n').split('\t') for ln in f if ln.strip()]
    return [
        (store.unesc(p), None if n == '-' else int(n), a, s, int(b), k, store.unesc(o)) for p, n, a, s, b, k, o in rows
    ]


def index(root, commit):
    """[(path, lines or None, area id, skipped reason, bytes, kind, original or '')] for every file, sorted by path."""
    return memo(os.path.join(_dir(root, commit), 'index.tsv'), _rows)


def _prepared(path):
    rows = _rows(path)
    folders = set()
    for r in rows:
        d = os.path.dirname(r[0])
        while d and d not in folders:
            folders.add(d)
            d = os.path.dirname(d)
    return rows, [(r, r[0].split('/')) for r in rows], folders


def prepared(root, commit):
    """(rows, rows with their path split into names, every folder): the index ready for matching."""
    return memo(os.path.join(_dir(root, commit), 'index.tsv'), _prepared, 'prepared')


def file_record(root, commit, path):
    rows = index(root, commit) or []
    hit = next((r for r in rows if r[0] == path), None)
    a = area(root, commit, hit[2]) if hit else None
    return next((f for f in (a or {}).get('files', []) if f['path'] == path), None)


def owner_text(root, commit):
    try:
        with open(os.path.join(_dir(root, commit), 'top.md'), encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def glob_match(pattern, parts):
    """A task path against a file's folders and name (`parts`): `*` and `?` inside one name, `**/` any folders or none,
    any other `**` any characters, no wildcard = that file or that whole folder. The places of the path reached are
    kept after each piece of the pattern and nothing is tried twice: the work is the pattern's pieces times the path's
    length, and no pattern can hang. The same walk as the core's `glob_re`, which a shared table of cases holds."""
    pat = pattern.strip()
    pat = (pat[2:] if pat.startswith('./') else pat).rstrip('/')
    path = '/'.join(parts)
    if '*' not in pat and '?' not in pat:
        return path == pat or path.startswith(pat + '/')
    n, reached = len(path), {0}
    for piece in re.findall(r'\*\*/|\*\*|\*|\?|.', pat, re.S):
        if not reached:
            return False
        low = min(reached)
        if piece == '**/':
            reached |= {i + 1 for i in range(low, n) if path[i] == '/'}
        elif piece == '**':
            reached = set(range(low, n + 1))
        elif piece == '*':
            reached = {j for i in reached for j in range(i, (path.find('/', i) if '/' in path[i:] else n) + 1)}
        elif piece == '?':
            reached = {i + 1 for i in reached if i < n and path[i] != '/'}
        else:
            reached = {i + 1 for i in reached if i < n and path[i] == piece}
    return n in reached


def closest(pattern, folders):
    """The existing folder nearest a path that matches nothing: its longest real prefix, then the best name there."""
    have = ''
    for part in re.split(r'[*?]', pattern)[0].strip('/').split('/'):
        here = have + '/' + part if have else part
        if here in folders:
            have = here
            continue
        base = have + '/' if have else ''
        names = sorted({f[len(base) :].split('/')[0] for f in folders if f.startswith(base) and len(f) > len(base)})
        near = difflib.get_close_matches(part, names, n=1, cutoff=0.6)
        if not near:
            return have
        have = base + near[0]
    return have


def matching(root, commit, patterns):
    got = prepared(root, commit)
    if got is None:
        return None
    rows, split, folders = got
    out = {
        'lines': 0,
        'code_lines': 0,
        'files': 0,
        'areas': set(),
        'by_pattern': {},
        'unmatched': [],
        'closest': {},
        'skipped_files': 0,
        'skipped_lines': 0,
        'skipped_code_lines': 0,
        'skipped_estimated': False,
    }
    seen, once = set(), set()  # files counted, and contents counted: a copy and its original are read once, not twice
    for pat in patterns:
        n, lines, here = 0, 0, set()
        for (path, count, aid, why, size, kind, orig), parts in split:
            if glob_match(pat, parts):
                n += 1
                if (orig or path) not in here:  # a copy named alone counts in full; named beside its original, once
                    here.add(orig or path)
                    lines += count or 0
                if path not in seen:
                    seen.add(path)
                    out['files'] += 1
                    if (orig or path) not in once:
                        once.add(orig or path)
                        out['lines'] += count or 0
                        out['code_lines'] += (count or 0) if kind == 'code' and not why else 0
                    if aid != '-':
                        out['areas'].add(aid)
                    if why == 'submodule':  # its code is another project's: no size is known, and none is made up
                        out['submodules'] = out.get('submodules', 0) + 1
                    elif why:  # a file left out still counts at its full size when a task names it
                        out['skipped_files'] += 1
                        out['skipped_lines'] += size // 40 if count is None else count
                        out['skipped_code_lines'] += (size // 40 if count is None else count) if kind == 'code' else 0
                        out['skipped_estimated'] = out['skipped_estimated'] or count is None
        out['by_pattern'][pat] = {'files': n, 'lines': lines}
        if not n:
            out['unmatched'].append(pat)
            out['closest'][pat] = closest(pat, folders)
    out['areas'] = sorted(out['areas'])
    return out
