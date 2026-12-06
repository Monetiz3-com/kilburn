"""Per-PR fragments, so two PRs that change different code never conflict.

A file every PR would edit (the changelog, a shared plan table) makes each merge put the other open PRs into conflict,
and fixing the conflict changes their heads, which voids their approvals. Instead each PR adds its own file under
`fragments.dir` (default `changes/`), named after its branch or task:

    ### Added
    - The thing this PR adds.

Each release route is a source-folder/output pair: `fragments.dir` -> `fragments.into` (default `changes/` ->
`CHANGELOG.md`) and each `fragments.rows` entry (default `docs/learnings/` -> `docs/LEARNINGS.md`, numbered `L<n>`).

`check` refuses:
- a PR that edits an output or a `fragments.shared` file, unless it is a release;
- a PR that changes or deletes a file already under a source folder (entries are add-only);
- a new numbered-row file that carries its own number.

A release changes nothing but outputs and deletions under their source folders. Each output changes if and only if
files of its own pair are deleted, and then equals exactly `render` of the output on the merge base with exactly those
deleted files as they were on the base. So a release cannot omit, alter, reorder or add an entry, or fold one into
another pair's output.

`render` folds `changes/*.md` into the `## [Unreleased]` section under their `###` headings, and appends one table
row per numbered-row file, numbered from the base's highest `<prefix><n>` in byte order of file names, then deletes
the files. `table` draws a markdown table from a folder of `key: value` files, one row per file."""

import re
from pathlib import Path

from sfk.common import FactoryError, git, tree_read, tree_write

KEEP = 'README.md'  # the folder's own explanation, never a fragment
DEFAULT_SECTION = 'Changed'
HEADING = re.compile(r'^###\s+(.+?)\s*$')
FIELD = re.compile(r'^([A-Za-z][\w -]*?):\s?(.*)$')


def settings(cfg):
    f = cfg.get('fragments') or {}
    shared = f.get('shared') or []
    if not isinstance(shared, list) or not all(isinstance(x, str) for x in shared):
        raise FactoryError('fragments.shared must be a list of paths')
    return (f.get('dir') or 'changes').strip('/'), f.get('into') or 'CHANGELOG.md', shared


def row_settings(cfg):
    """[(dir, into, prefix)] for the numbered-row folders."""
    rows = (cfg.get('fragments') or {}).get('rows') or []
    out = []
    for r in rows if isinstance(rows, list) else [None]:
        if not isinstance(r, dict) or not all(
            isinstance(r.get(k), str) and r.get(k) for k in ('dir', 'into', 'prefix')
        ):
            raise FactoryError('fragments.rows must be a list of {"dir", "into", "prefix"} objects')
        out.append((r['dir'].strip('/'), r['into'], r['prefix']))
    return out


def changed(root, base, head='HEAD'):
    """[(status, path)] for what `head` changes since its merge base with `base` (renames as a delete and an add)."""
    out = git(root, 'diff', '-z', '--name-status', '--no-renames', '%s...%s' % (base, head)).stdout
    parts = out.split('\0')  # NUL-framed and unquoted: any byte but NUL may be in a path (tab, newline, non-ASCII)
    if parts and parts[-1] == '':
        parts.pop()
    if len(parts) % 2:
        raise FactoryError('cannot read `git diff -z --name-status`: odd field count')
    return [(parts[i][:1], parts[i + 1]) for i in range(0, len(parts), 2)]


def _fragment(path, d):
    return path.startswith(d + '/') and path.endswith('.md') and path != '%s/%s' % (d, KEEP)


def pairs(cfg):
    """[(source dir, output, numbered-row prefix or None)]: every release route, changelog first."""
    d, into, _ = settings(cfg)
    return [(d, into, None)] + [(rd, ri, prefix) for rd, ri, prefix in row_settings(cfg)]


def expected(pair, before_out, deleted_texts):
    """What `render` makes of the base output and exactly these deleted base files (name order). Raises FactoryError
    for a file render would refuse."""
    _, _, prefix = pair
    if prefix is None:
        for t in deleted_texts:
            if not parse(t or ''):
                raise FactoryError('a fragment holds no entry, so it renders nothing')
        return fold(before_out or '## [Unreleased]\n', _merge_parsed(deleted_texts))
    return append_rows(before_out or '', list(deleted_texts), prefix)


def problems(rows, cfg, before=None, after=None):
    """Why this change may not land, or [] when it may. `rows` is [(status, path)]; `before(path)` and `after(path)`
    read a file at the merge base and at the head (None when absent). Pure: tests pass all three."""
    _, _, shared = settings(cfg)
    routes = pairs(cfg)
    before = before or (lambda _p: None)
    after = after or (lambda _p: None)
    outputs = {o for _, o, _ in routes}
    src = [(s, p, r) for s, p in rows for r in routes if _fragment(p, r[0])]
    touched = {p for _, p in rows}
    if src and all(s == 'D' for s, _, _ in src):  # a release: only deletions under the source folders
        out = [
            'a release PR changes only configured outputs and deletes their source files; %s is neither' % p
            for p in sorted(touched)
            if p not in outputs and not any(_fragment(p, r[0]) for r in routes)
        ]
        for r in routes:
            d, o, _ = r
            gone = sorted((p for _, p, x in src if x == r), key=lambda p: p.encode())
            if not gone and o not in touched:
                continue
            if not gone:
                out.append('%s changed but no file under %s/ was deleted; only a release renders into it' % (o, d))
                continue
            if o not in touched:
                out.append(
                    '%d file(s) deleted from %s/ but %s is unchanged; a release renders them into it'
                    % (len(gone), d, o)
                )
                continue
            try:
                want = expected(r, before(o), [before(p) for p in gone])
            except FactoryError as e:
                out.append('%s: %s' % (o, e))
                continue
            if after(o) != want:
                out.append(
                    '%s is not exactly the render of the %d file(s) deleted from %s/ (nothing may be omitted, '
                    'altered, reordered or added): run `factory fragments render` on the base' % (o, len(gone), d)
                )
        return out
    out = [
        '%s is shared by every PR; add your entry as a new file under %s/ instead (one file per PR). Only a '
        'release PR (`factory fragments render`) edits it.' % (p, _route_for(p, routes))
        for p in sorted(touched & (set(shared) | outputs))
    ]
    for s, p, r in src:
        if s != 'A':
            out.append('%s is already on main; entries are add-only, so a PR may not change or delete it' % p)
        elif r[2] and _numbered(after(p), p, r[2]):
            out.append('%s carries a number; a new row is unnumbered and `render` numbers it' % p)
        elif r[2]:
            out += ['%s: %s' % (p, why) for why in row_problems(after(p), columns(before(r[1]), r[2]))]
        elif not parse(after(p) or ''):
            out.append('%s holds no entry, so it would render nothing' % p)
    return out


def _route_for(path, routes):
    return next((d for d, o, _ in routes if o == path), routes[0][0])


def _numbered(text, path, prefix):
    pat = re.compile(r'^%s\d+\b' % re.escape(prefix))
    return bool(pat.match(Path(path).name)) or any(pat.match(v) for v in read_row(text or '').values())


def _show(root, rev, path):
    r = git(root, 'show', '%s:%s' % (rev, path), check=False)
    return r.stdout if r.returncode == 0 else None


def check(root, cfg, base, head='HEAD'):
    mb = git(root, 'merge-base', base, head).stdout.strip()
    return problems(changed(root, base, head), cfg, lambda p: _show(root, mb, p), lambda p: _show(root, head, p))


def files(root, d):
    folder = Path(root) / d
    if not folder.is_dir():
        return []
    return sorted((p for p in folder.glob('*.md') if p.name != KEEP), key=lambda p: p.name.encode())


def parse(text):
    """{heading: [lines]} in first-seen order; text before any heading goes under Changed."""
    out, cur = {}, DEFAULT_SECTION
    for ln in text.splitlines():
        m = HEADING.match(ln)
        if m:
            cur = m.group(1)
            continue
        if ln.strip() or out.get(cur):
            out.setdefault(cur, []).append(ln.rstrip())
    return {k: _trim(v) for k, v in out.items() if _trim(v)}


def _trim(lines):
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def fold(changelog, sections):
    """`changelog` with `sections` appended inside its `## [Unreleased]` section, each under its `###` heading."""
    lines = changelog.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip().lower().startswith('## [unreleased]'))
    except StopIteration:
        raise FactoryError('the changelog has no "## [Unreleased]" section to fold fragments into') from None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith('## ')), len(lines))
    body = lines[start + 1 : end]
    for name, add in sections.items():
        at = next((i for i, ln in enumerate(body) if HEADING.match(ln) and HEADING.match(ln).group(1) == name), None)
        if at is None:
            body = _trim(body) + ['', '### ' + name] + add + ['']
            continue
        stop = next((i for i in range(at + 1, len(body)) if body[i].startswith('#')), len(body))
        while stop > at + 1 and not body[stop - 1].strip():
            stop -= 1
        body = body[:stop] + add + body[stop:]
    if body and body[-1].strip():
        body.append('')
    return '\n'.join(lines[: start + 1] + body + lines[end:]) + '\n'


def _merge_parsed(texts):
    merged = {}
    for t in texts:
        for name, add in parse(t or '').items():
            merged.setdefault(name, []).extend(add)
    return merged


def columns(text, prefix):
    """The value columns of the table holding `<prefix>NN` rows: its header without the id column."""
    lines = (text or '').splitlines()
    pat = re.compile(r'^\|\s*%s\d+\s*\|' % re.escape(prefix))
    first = next((i for i, ln in enumerate(lines) if pat.match(ln)), None)
    if first is None or first < 2 or not lines[first - 1].startswith('|-'):
        return None
    return [c.strip() for c in lines[first - 2].strip().strip('|').split('|')][1:]


def row_problems(text, cols):
    """Why a numbered-row file does not bind exactly one single-line value to each column; [] when it does."""
    if not cols:
        return ['the output has no table of numbered rows to add to']
    seen, out = {}, []
    for ln in (text or '').splitlines():
        if not ln.strip():
            continue
        m = FIELD.match(ln)
        if not m or ln.startswith(' '):
            out.append('line %r is not `Field: value` on one line' % ln[:60])
            continue
        key, val = m.group(1).strip(), m.group(2)
        if key not in cols:
            out.append('unknown field %r (the table has %s)' % (key, ', '.join(cols)))
        elif key in seen:
            out.append('duplicate field %r' % key)
        elif not val or val != val.strip() or '|' in val:
            out.append('field %r must be non-empty, without edge spaces or `|`, to keep its text exact' % key)
        seen.setdefault(key, val)
    out += ['missing field %r' % k for k in cols if k not in seen]
    return out


def bind_row(text, cols):
    bad = row_problems(text, cols)
    if bad:
        raise FactoryError('; '.join(bad))
    vals = {FIELD.match(ln).group(1).strip(): FIELD.match(ln).group(2) for ln in text.splitlines() if ln.strip()}
    return [vals[k] for k in cols]


def append_rows(text, texts, prefix):
    """`text` with one `| <prefix>NN | value | ... |` line per row file, after its last numbered row, numbered on,
    each value bound to its column by name. Raises FactoryError, before any change, for a file that does not bind."""
    if not texts:
        return text
    cols = columns(text, prefix)
    rows = [bind_row(t, cols) for t in texts]
    lines = text.splitlines()
    pat = re.compile(r'^\|\s*%s(\d+)\s*\|' % re.escape(prefix))
    at = [i for i, ln in enumerate(lines) if pat.match(ln)]
    n = max(int(pat.match(lines[i]).group(1)) for i in at)
    width = len(pat.match(lines[at[-1]]).group(1))
    new = ['| %s%0*d | %s |' % (prefix, width, n + k + 1, ' | '.join(r)) for k, r in enumerate(rows)]
    return '\n'.join(lines[: at[-1] + 1] + new + lines[at[-1] + 1 :]) + '\n'


def render(root, cfg, out=print):
    """Fold every fragment into its output and delete the fragments. Every output is computed first; a file that
    does not render refuses the whole render before any output is written or any file deleted."""
    plan = []
    for pair in pairs(cfg):
        d, o, _ = pair
        found = files(root, d)
        if not found:
            continue
        target = Path(root) / o
        base = tree_read(root, o) if target.exists() else None
        try:
            new = expected(pair, base, [tree_read(root, f.relative_to(root)) for f in found])
        except FactoryError as e:
            raise FactoryError('render refused, nothing changed: %s: %s' % (o, e)) from None
        plan.append((d, target, new, found))
    for d, target, new, found in plan:
        tree_write(root, target.relative_to(root), new)
        for f in found:
            f.unlink()
        out('fragments: rendered %d file(s) from %s/ into %s' % (len(found), d, target.name))
    if not plan:
        out('fragments: nothing to render')
    return sum(len(f) for *_, f in plan)


def read_row(text):
    row, last = {}, None
    for ln in text.splitlines():
        m = FIELD.match(ln)
        if m and not ln.startswith(' '):
            last = m.group(1).strip()
            row[last] = m.group(2).strip()
        elif last and ln.strip():
            row[last] += ' ' + ln.strip()
    return row


def table(root, d):
    """A markdown table, one row per `key: value` file in `d` (by file name), columns in first-seen order."""
    rows = [read_row(f.read_text(encoding='utf-8')) for f in files(root, d)]
    if not rows:
        raise FactoryError('no rows in %s/' % d)
    cols = []
    for r in rows:
        cols += [k for k in r if k not in cols]
    cell = lambda v: (v or '').replace('|', '\\|')  # noqa: E731
    lines = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    lines += ['| ' + ' | '.join(cell(r.get(c)) for c in cols) + ' |' for r in rows]
    return '\n'.join(lines) + '\n'
