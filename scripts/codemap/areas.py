"""Areas: the nearest unit with its own build, test or package identity, found by rules and no model.

1. A folder holding a build manifest is an area root (nested ones nest; a file belongs to the deepest).
2. A workspace file (package.json workspaces, pnpm-workspace.yaml, Cargo workspace members, go.work, Maven modules,
   Gradle include) makes the folders it names roots too.
3. A file under no root goes to its top-level folder, and a file in no folder to `root`.
4. An area over MAX_LINES or MAX_FILES is split by its subfolders, again and again, until each part is small enough;
   a flat folder that cannot split stays whole and is flagged `oversize`.
5. Two or more siblings under SMALL lines merge into `<parent>/(small)`.
Manifests under test, fixture or example folders make no area. Sizes count code only (a folder of data or documents is
not "too big to read"). There is no cap on the number of areas and the size split is never dropped: a project with
thousands of areas is shown as a tree (its top-level folders, each opening into its areas) by the caller."""

import fnmatch
import json
import os
import re

from readers import sbt
from readers.langs import WORKSPACE_FILES, is_manifest

MAX_LINES, MAX_FILES, SMALL = 60000, 400, 500
NOT_AREAS = {
    'test',
    'tests',
    'testdata',
    'fixture',
    'fixtures',
    'example',
    'examples',
    'sample',
    'samples',
    '__tests__',
    'spec',
}


def _members(base, text, name):
    """The folders (patterns) a workspace file names, relative to its own folder."""
    found = []
    try:
        if name == 'package.json':
            ws = json.loads(text).get('workspaces') or []
            found = ws.get('packages', []) if isinstance(ws, dict) else ws
        elif name == 'pnpm-workspace.yaml':
            found = re.findall(r'^\s*-\s*[\'"]?([^\'"\s#]+)', text.split('packages:', 1)[-1], re.M)
        elif name == 'Cargo.toml' and '[workspace]' in text:
            found = re.findall(r'[\'"]([^\'"]+)[\'"]', re.search(r'members\s*=\s*\[(.*?)\]', text, re.S).group(1))
        elif name == 'go.work':
            found = re.findall(r'^\s*(?:use\s+)?\.?/?([\w./-]+)\s*$', text, re.M)
        elif name == 'pom.xml':
            found = re.findall(r'<module>([^<]+)</module>', text)
        elif name in ('build.sbt', 'Build.scala'):
            found = sbt.modules(text)
        elif name.startswith('settings.gradle'):
            found = [x.strip(':').replace(':', '/') for x in re.findall(r'[\'"](:[^\'"]+)[\'"]', text)]
    except (ValueError, AttributeError, TypeError):
        return []
    return [
        posix(os.path.normpath(os.path.join(base, f))) for f in found if isinstance(f, str) and not f.startswith('..')
    ]


def area_id(root):
    """An area's id: its folder with `/` as `__`, and every character a file name could not carry (a space, a tab, a new
    line, bytes that are not text) as `%xx`: one safe token for file names, index lines and the query."""
    return re.sub(
        r'[^\w.()~-]',
        lambda m: '%%%02x' % ord(m.group()) if ord(m.group()) < 256 else '%%u%04x' % ord(m.group()),
        root.replace('/', '__'),
    )


def posix(p):
    return '' if p in ('.', '') else p.replace(os.sep, '/')


def find_roots(paths, read):
    """The set of area root folders: manifests' folders, and what workspace files name that exists in the tree."""
    folders = set()
    for p in paths:
        d = os.path.dirname(p)
        while d and d not in folders:
            folders.add(d)
            d = os.path.dirname(d)
    roots = {os.path.dirname(p) for p in paths if is_manifest(p) and not NOT_AREAS & set(p.split('/')[:-1])}
    have = set(paths)
    for p in paths:  # sbt's own build definition: a `project` folder beside a build.sbt is an area of its own
        d = os.path.dirname(p)
        if os.path.basename(d) == 'project' and (p.endswith('.sbt') or p.endswith('/build.properties')):
            if os.path.join(os.path.dirname(d), 'build.sbt').lstrip('/') in have and not NOT_AREAS & set(d.split('/')):
                roots.add(d)
    for p in paths:
        name = os.path.basename(p)
        if name in WORKSPACE_FILES or (name == 'Build.scala' and p.rpartition('/')[0].endswith('project')):
            text = read(p) or ''
            for pat in _members(os.path.dirname(p), text, name):
                deep = '**' in pat  # a plain `*` stays inside one folder name
                roots.update(
                    f for f in folders if fnmatch.fnmatchcase(f, pat) and (deep or f.count('/') == pat.count('/'))
                )
    return roots


def assign(paths, lines, roots):
    """{area root: [path index]}: each path to its deepest root, else its top-level folder, else ''."""
    out = {}
    for i, p in enumerate(paths):
        d = os.path.dirname(p)
        while d and d not in roots:
            d = os.path.dirname(d)
        if not d and '' not in roots:
            d = p.split('/')[0] if '/' in p else ''
        out.setdefault(d, []).append(i)
    return out


def too_big(members, code, files):
    return sum(code[i] for i in members) > MAX_LINES or sum(files[i] for i in members) > MAX_FILES


def split(root, members, paths, code, files):
    """Rule 4: [(root, members, oversize)] after splitting by subfolders until each part is small enough (by the lines
    of code, `code[i]`, and the number of code files, `files[i]` being 1 for a code file or a copy of one)."""
    if not too_big(members, code, files):
        return [(root, members, False)]
    cut = len(root) + 1 if root else 0
    direct, subs = [], {}
    for i in members:
        rest = paths[i][cut:]
        (subs.setdefault(rest.split('/')[0], []) if '/' in rest else direct).append(i)
    if not subs:
        return [(root, members, True)]
    out = [(root, direct, too_big(direct, code, files))] if direct else []
    for name in sorted(subs):
        out += split((root + '/' if root else '') + name, subs[name], paths, code, files)
    return out


def copies_areas(parts, only, files):
    """Folders that hold nothing but copies of other files, joined by parent folder into areas `<parent>/(copies)`,
    `(copies-2)`, ... of at most MAX_FILES files each (a thousand such folders are a few areas, never one huge one)."""
    by_parent, out = {}, []
    for n in sorted(only, key=lambda n: parts[n][0]):
        by_parent.setdefault(os.path.dirname(parts[n][0]), []).append(n)
    for parent, group in sorted(by_parent.items()):
        bucket, k = [], 1
        for n in group + [None]:
            if n is None or (bucket and len(bucket) + len(parts[n][1]) > MAX_FILES):
                out.append(
                    (
                        (parent + '/' if parent else '') + ('(copies)' if k == 1 else '(copies-%d)' % k),
                        bucket,
                        sum(files[i] for i in bucket) > MAX_FILES,  # one folder too big to split is flagged, not hidden
                        [],
                    )
                )
                bucket, k = [], k + 1
            if n is not None:
                bucket += parts[n][1]
    return [a for a in out if a[1]]


def discover(paths, lines, code, files, is_copy, read):
    """[(id, root, members, oversize, merged roots)] sorted by id. `lines[i]` counts every line of file i, `code[i]`
    only a code file's (0 for a document or data file); both are 0 for a copy of another file, which still counts as a
    file in `files` (`files[i]`: 1 for a code file or a copy of one), so a folder of copies is split like any other."""
    parts = []
    for root, members in assign(paths, lines, find_roots(paths, read)).items():
        parts += split(root, members, paths, code, files)
    only = {n for n, (_, members, _) in enumerate(parts) if members and all(is_copy[i] for i in members)}
    areas, merged = copies_areas(parts, only, files), set(only)  # folders made only of copies: areas that say so
    small = {}
    for n, (root, members, _) in enumerate(parts):
        if n not in only and root and sum(lines[i] for i in members) < SMALL:
            small.setdefault(os.path.dirname(root), []).append(n)
    for parent, group in sorted(small.items()):  # joined, but never into an area over the limits
        chunk, k = [], 1
        for n in group + [None]:
            if n is None or (chunk and too_big([i for c in chunk + [n] for i in parts[c][1]], code, files)):
                if len(chunk) >= 2:
                    merged.update(chunk)
                    name = (parent + '/' if parent else '') + ('(small)' if k == 1 else '(small-%d)' % k)
                    roots = sorted(parts[c][0] or 'root' for c in chunk)
                    areas.append((name, [i for c in chunk for i in parts[c][1]], False, roots))
                    k += 1
                chunk = []
            if n is not None:
                chunk.append(n)
    areas += [(r or 'root', m, o, []) for n, (r, m, o) in enumerate(parts) if n not in merged]
    seen, out = {}, []
    for root, members, over, roots in sorted(
        areas, key=lambda a: [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', a[0])]
    ):
        aid = area_id(root)
        seen[aid] = seen.get(aid, 0) + 1
        out.append((aid if seen[aid] == 1 else '%s~%d' % (aid, seen[aid]), root, sorted(members), over, roots))
    return out
