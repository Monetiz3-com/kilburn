"""The kit's use of the code map (`scripts/codemap/`, the reader; its interface is `scripts/codemap/INTERFACE.md`).
The reader computes the map of one commit, never lands it on main, and keeps it in the factory's own ignored folder;
this module only asks it for the map of main's head. It writes no map data. With the setting `map` off (or `auto` on
a new project whose main holds no source yet), or with the reader missing or failing, nothing here changes what the
kit does: the answer is None."""

import difflib
import importlib
import json
import os
import re
from pathlib import Path

from . import gateprofile, scope, tasks
from .common import git


def on(cfg, root=None):
    """`map`: 'on', 'off', or 'auto' (the default: on for an adopted project, where the code is already large, and for
    any project whose main holds source code the reader reads, so later waves are held against what earlier ones
    built)."""
    m = cfg.get('map', 'auto')
    return m == 'on' or (m == 'auto' and (cfg.get('project') == 'existing' or holds_code(root, cfg)))


def required(cfg):
    """True when a map that cannot be built is a problem of its own: `map` on, or `auto` on an adopted project (where
    the map is on by default). On a new project `auto` is on only while it can answer."""
    return cfg.get('map', 'auto') == 'on' or (cfg.get('map', 'auto') == 'auto' and cfg.get('project') == 'existing')


def holds_code(root, cfg):
    """True when main's head holds a source file in a language the reader READS (one `git ls-tree`, which a pass
    asks git for once, and no map built, so the page may ask). A Dockerfile, a Makefile or shell scripts alone do not
    switch the map on: the reader only counts those."""
    if root is None:
        return False
    r = git(root, 'ls-tree', '-r', '-z', '--name-only', 'refs/remotes/origin/' + cfg['main'], check=False)
    return r.returncode == 0 and any(reads_code(x) for x in r.stdout.split('\0') if x)


def home(root):
    """The project's own checkout when `root` is a temporary worktree of it (the queue and the grade check a plan in
    one): the reader keeps its map there, so a check reuses it instead of building a cold one."""
    r = git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir', check=False)
    d = Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    return d.parent if d and d.name == '.git' else Path(root)


def ask(root, ref, name, *args):
    """The reader's `name(root, commit, *args)` for the commit `ref` names (the reader builds or reuses its map), or
    None when the reader is absent or cannot answer."""
    try:
        import codemap

        root = str(home(root))
        ask_in = codemap if hasattr(codemap, name) else importlib.import_module('mapquery.' + name)  # find, classes
        return getattr(ask_in, name)(root, codemap.ensure(root, ref), *args)
    except Exception:  # noqa: BLE001  (an absent or failing reader is "no map", never a crash of the kit)
        return None


def reach_problems(path, n, name, t, r, notes):
    """The reach rule: a task that changes files other areas import (or that the reader cannot tell about) carries a
    `reach` claim, {"areas": [the outside areas another task or the later list covers], "unchanged_because": "why they
    are not affected"}, with every outside area in `areas` or a reason. Reach is evidence, never proof: static imports
    only, so the claim's words decide nothing here, and the reviewer is given the computed list to check it against the
    real change. Where the reader cannot tell, the task is never passed as having no importers."""
    if r is None:
        return []
    # a file not made yet has no importers to tell of
    skip = set(r.get('unmatched') or []) | set(t.get('creates') or [])
    if str(t.get('regenerates') or '').strip():  # the command makes the generated file: its importers are not asked
        skip |= set(r.get('left_out') or [])
    out, cannot, claim = [], [p for p in r.get('cannot_tell') or [] if p not in skip], t.get('reach')
    outside = sorted(a for a in r.get('outside') or {} if a)
    if claim is not None and not (
        isinstance(claim, dict)
        and isinstance(claim.get('areas', []), list)
        and all(isinstance(a, str) for a in claim.get('areas', []))
        and isinstance(claim.get('unchanged_because', ''), str)
    ):
        return ['%s:%d: %s: "reach" is {"areas": [area ids], "unchanged_because": "a reason"}' % (path, n, name)]
    if outside or cannot:
        notes.append(
            '%s: %d file(s) in other areas (%s) import these%s (%s)'
            % (
                name,
                sum((r.get('outside') or {}).values()),
                ', '.join(plain(a) for a in outside) or 'none named',
                ' and the reader cannot tell for some' * bool(cannot),
                r['how'],
            )
        )
        listed, why = set((claim or {}).get('areas', [])), ((claim or {}).get('unchanged_because') or '').strip()
        if not (why or (not cannot and set(outside) <= listed)):
            out.append(
                '%s:%d: %s changes files that %s. Say in "reach" which of those areas another task covers, or why they '
                'are not affected; the reviewer checks it against the real change'
                % (
                    path,
                    n,
                    name,
                    'the reader cannot tell who uses'
                    if cannot and not outside
                    else 'files in areas %s import' % ', '.join(plain(a) for a in outside),
                )
            )
    return out


def made(root, ref, p, new):
    """(the deepest folder of `p` that really exists on `ref`, the new folders the path makes, the existing folder
    beside the first of them that it looks like, or None). A new folder is never a look-alike when the task lists the
    folder itself under `creates`: it is then meant."""
    dirs = p.split('*')[0].split('/')[:-1]
    i = len(dirs)
    while i and not (ask(root, ref, 'matching', ['/'.join(dirs[:i]) + '/']) or {}).get('files'):
        i -= 1
    deepest, fresh = '/'.join(dirs[:i]), dirs[i:]
    if not fresh:
        return deepest, fresh, None
    kids = git(root, 'ls-tree', '-z', '-d', '--name-only', ref, *([deepest + '/'] if deepest else []), check=False)
    like = next(
        (k for k in map(os.path.basename, kids.stdout.split('\0')) if k != fresh[0] and near(k, fresh[0])), None
    )
    return deepest, fresh, None if '/'.join(filter(None, (deepest, fresh[0]))) in {x.rstrip('/') for x in new} else like


def near(a, b):
    """Two folder names that look alike: a typo of one another, not two names."""
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


def plan_problems(root, ref, cfg, parsed, texts, line_of, notes, reach=True):
    """The plan check's rules about the code, for the map of main's head. A path that matches no file is refused,
    unless the task lists it in `creates` (a list of paths it also names in `paths`): the note then names the nearest
    folder that exists, so a mistyped folder shows, and nobody is asked who uses a file that is not there yet. The
    lines a task covers count a skipped file (generated, vendored, oversize) at its full size; they and the areas go
    to `notes`, and are a problem above `map_task_lines` (lines of code: documents and data do not count). A task the
    reader cannot answer for hides no other task's problem; with `map` on it is a problem of its own (fail closed).
    `reach` off leaves out the reach rule (a spec's manifest has no claim of its own: the plan's task made it)."""
    out, failed, most = [], False, cfg.get('map_task_lines') or 0
    shut = scope.closed_paths(root, ref, cfg)
    for path, w in parsed.items():
        for t in (w.get('tasks') or []) if isinstance(w, dict) else []:
            if not isinstance(t, dict) or not t.get('paths') or not isinstance(t['paths'], list):
                continue
            n, name, new = line_of(texts[path], t.get('id')), 'task %s' % t.get('id'), t.get('creates', [])
            if not isinstance(new, list) or any(not isinstance(p, str) or p not in t['paths'] for p in new):
                out.append('%s:%d: %s: "creates" is a list of paths the task also names in "paths"' % (path, n, name))
                new = []
            m = ask(root, ref, 'matching', t['paths'])
            if m is None:
                failed = True
                continue
            for p in m['unmatched']:
                near = (m.get('closest') or {}).get(p)
                if p in new:
                    deepest, fresh, like = made(root, ref, p, new)
                    where = 'inside %s' % (deepest or 'the top folder') + (
                        '; makes new folder %s' % '/'.join(fresh)
                    ) * bool(fresh)
                    if like:
                        out.append(
                            '%s:%d: %s: "%s": the new folder %s looks like %s: fix the path, or list %s/ itself under '
                            '"creates" if a new folder of that name is meant'
                            % (path, n, name, p, fresh[0], like, '/'.join([x for x in (deepest, fresh[0]) if x]))
                        )
                    else:
                        notes.append('%s: "%s" matches nothing yet (it will be created %s)' % (name, p, where))
                    continue
                gone = git(root, 'log', '--first-parent', '--format=%h %cs %s', '-1', ref, '--', p, check=False).stdout
                near = (near and ' (the closest folder is %s)' % near or '') + (
                    '; the last commit to touch it was %s' % plain(gone.strip(), 120) if gone.strip() else ''
                )
                lead = git(root, 'rev-list', '--count', ref + '..' + cfg['main'], check=False).stdout.strip()
                if lead not in ('', '0'):
                    near += (
                        ' (local %s is ahead of origin: push first if the file is in what origin lacks)' % cfg['main']
                    )
                out.append(
                    '%s:%d: %s: "%s" matches no file%s. If the task creates it, list it under "creates" too'
                    % (path, n, name, p, near)
                )
            there = [p for p in t['paths'] if p not in new or p not in m['unmatched']]
            out += reach_problems(path, n, name, t, ask(root, ref, 'reach', there), notes) if there and reach else []
            code = m['code_lines'] + m['skipped_code_lines']  # skipped code counts at full size, skipped data does not
            made_of = ask(root, ref, 'classes', t['paths'], 100000)  # (every file: one in the tail may be generated)
            out += scope.task_problems('%s:%d: %s' % (path, n, name), t, m, cfg, shut, made_of)
            tools = {
                gateprofile.settings_of(cfg, re.split(r'[*?\[]', p)[0] + 'x')['gate_profile'] or 'python-unittest'
                for p in t['paths']
            }
            if len(tools) > 1:  # the gate of a path is read from its folder; one spec has one judging tool
                notes.append(
                    '%s: its paths fall under gates with different test tools (%s): cut it by gate'
                    % (name, ', '.join(sorted(tools)))
                )
            lines, areas = format(code, ','), len(m['areas'])
            notes.append('%s covers %s lines of existing code in %d area(s)' % (name, lines, areas))
            if most and code > most:
                out.append(
                    '%s:%d: %s may change %s lines of existing code across %d area(s). One builder can read about %s. '
                    'Name the files it needs, or cut it by area' % (path, n, name, lines, areas, format(most, ','))
                )
    if failed and required(cfg):
        out.append('docs/plan:1: the code map could not be built, so some tasks were not held against the code')
    return out


def nearest(word, options):
    """The real name nearest to `word` among `options` (a word the spec got wrong), or ''."""
    hit = difflib.get_close_matches(word, list(options)[:5000], 1, 0.6)
    return hit[0] if hit else ''


def design_problems(root, ref, cfg, text, notes, keys=None):
    """What a contract's design part says about code that is not there, for main's map: each name under `Changes` and
    `Follows` (`path` or `path::symbol`; `Adds` is never looked at, it names what does not exist yet) must be a file on
    main and, when a symbol is given, a name in that file's record; a refusal names the nearest real one. A file the
    reader only counts has no names to check: that is a note ("cannot tell"), never a refusal. With `map` on and no
    map the contract is refused (fail closed); with it off or `auto` and no map, nothing is said. `keys`, when given,
    gets one stable name for each refusal (the part and the cited name as written), for what must not change when the
    sentence does (the nearest name moves with the code)."""
    if not on(cfg, root):
        return []
    out, failed = [], False

    def bad(part, raw, sentence):
        out.append(sentence)
        if keys is not None:
            keys.append('%s %s' % (part, raw))

    for part, cited in tasks.design_names(text).items():
        for raw in cited if part in ('Changes', 'Follows') else []:
            path, _, sym = raw.partition('::')
            path, sym = path.strip(), sym.strip()
            m = ask(root, ref, 'matching', [path])
            if m is None:
                failed = True
            elif m['unmatched']:
                near = (m.get('closest') or {}).get(path)
                a = (
                    [
                        ask(root, ref, 'area', x) or {}
                        for x in (ask(root, ref, 'matching', [near + '/']) or {}).get('areas', [])
                    ]
                    if near
                    else []
                )
                like = nearest(path, [f.get('path') for x in a for f in x.get('files') or []])
                bad(
                    part,
                    raw,
                    '%s: "%s" is not a file on main%s'
                    % (part, plain(path, None), '; the nearest is "%s"' % plain(like, None) if like else ''),
                )
            else:
                rec = ask(root, ref, 'file_record', path) or {}
                names = [y.get('name') for y in rec.get('symbols') or []]
                if not rec and ask(root, ref, 'top') is None:  # the map failed between two questions: not a folder
                    failed = True
                elif not rec:
                    bad(part, raw, '%s: "%s" is a folder, not a file' % (part, plain(path, None)))
                elif sym and rec.get('how') == 'size' and not names:
                    notes.append(
                        '%s: cannot tell whether "%s" is in %s: its language is counted, not read'
                        % (part, plain(sym), plain(path, None))
                    )
                elif sym:
                    from plandecide import namelookup

                    answer, how = namelookup.resolve(rec, lambda p: tasks.show(root, ref, p), sym, path)
                    if answer == 'unread':
                        notes.append(
                            '%s: cannot tell whether "%s" is in %s: the file could not be read'
                            % (part, plain(sym), plain(path, None))
                        )
                    elif answer == 'absent':
                        like = nearest(sym, names)
                        bad(
                            part,
                            raw,
                            '%s: "%s" has no "%s"%s%s'
                            % (
                                part,
                                plain(path, None),
                                plain(sym),
                                '; the nearest is "%s"' % plain(like) if like else '',
                                '' if how == 'words' else '; it is named only in a comment or a string, or not at all',
                            ),
                        )
                    elif how != 'map':
                        notes.append('%s: "%s" in %s %s' % (part, plain(sym), plain(path, None), namelookup.SAID[how]))
    if failed and required(cfg):
        out.append('the code map could not be built, so the names the contract cites were not held against the code')
    return out


def landing(root, ref, taskid, newest=False):
    """The commit on `ref`'s first-parent history where `Task: <taskid>` landed (the oldest; the newest when asked)."""
    from freshstart.surfacenames import (
        ere,
    )  # at the call: the one escape of a POSIX pattern (a Mac's regex is not glibc's)

    r = git(root, 'log', '--first-parent', '--format=%H', '-E', '--grep=^Task: %s$' % ere(taskid), ref, check=False)
    shas = r.stdout.split()
    return (shas[0] if newest else shas[-1]) if shas else ''


def manifest(root, ref, tid):
    """The task's manifest as `ref` holds it (a dict), or {}."""
    try:
        m = json.loads(tasks.show(root, ref, 'docs/tasks/%s/task.json' % tid) or '{}')
    except ValueError:
        return {}
    return m if isinstance(m, dict) else {}


def removed(root, ref, spec, paths):
    """{path: 'path: removed by <sha> on <date> (<subject>)'} for each exact path that the spec's commit had and `ref`
    no longer has; a folder or a glob is not looked at (a folder emptied is a change, which `since` lists)."""
    out = {}
    for p in paths:
        if not isinstance(p, str) or not p or '*' in p or p.endswith('/'):
            continue
        if git(root, 'cat-file', '-e', '%s:%s' % (spec, p), check=False).returncode != 0:
            continue
        if git(root, 'cat-file', '-e', '%s:%s' % (ref, p), check=False).returncode == 0:
            continue
        line = git(root, 'log', '--first-parent', '--format=%h %cs %s', '-1', ref, '--', p, check=False).stdout.strip()
        sha, _, rest = line.partition(' ')
        day, _, subject = rest.partition(' ')
        out[p] = (
            '%s: removed by %s on %s (%s)' % (plain(p, None), sha, day, plain(subject, 100)) if sha else plain(p, None)
        )
    return out


def gone_names(root, cfg, tid):
    """What a landed spec of a task not yet built names that main no longer has: a path of its manifest that a later
    commit removed (the commit and day are named), a file or name its contract cites under Changes and Follows that is
    not on main now. [] for a task whose spec is not on main, or already built, or with no map to ask. Computed on
    every pass; the card is sent back to the spec step for these (and for nothing a changed file alone shows)."""
    ref = 'refs/remotes/origin/' + cfg['main']
    spec = landing(root, ref, tid + '.s')
    if not spec or landing(root, ref, tid) or not on(cfg, root) or ask(root, ref, 'top') is None:
        return []
    paths = manifest(root, ref, tid).get('paths')
    text = tasks.show(root, ref, 'docs/tasks/%s/contract.md' % tid) or ''
    keys = []
    design_problems(root, ref, cfg, text, [], keys)  # keys: the names as written, not the sentences about them
    gone = removed(root, ref, spec, paths if isinstance(paths, list) else [])
    return [plain('%s was removed' % p, 200) for p in gone] + [plain(k, 200) for k in keys]


PATHS_LINE = re.compile(r'^Paths it may change: (.*)$', re.M)


def plain(text, n=100):
    """A name from the code as one safe line of words: nothing outside printable ASCII, no backtick, at most `n`
    characters (a path is never cut: `n` is None for one)."""
    return re.sub(r'[^ -~]|`', '?', str(text))[:n]


def run(root, argv, main='main'):
    """`factory map ...` (argv = what follows `map`): the reader's own command line, which maps the project's `main`
    branch (the setting) when no `--commit` is given; returns the exit code."""
    from codemap import cli

    return cli.main(argv, root, main)


def reads_code(path):
    """True when `path` is source in a language the reader reads (a parser or a table of rules), not only counts."""
    try:
        import readers
        from readers import langs

        lang, kind = langs.classify(path or '')
        return kind == 'code' and readers.is_read(lang)
    except Exception:  # noqa: BLE001  (no reader table: nothing is called read)
        return False
