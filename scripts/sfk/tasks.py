"""Task manifests, landed work from `Task:` trailers on main and the PRD table built from both.

A task's rules live on main in `docs/tasks/<id>/task.json` beside its `contract.md`. The merge job reads them from
main only (`git show origin/main:...`), never from a pull request. A task is landed when a first-parent commit on
main carries the trailer `Task: <id>`; nothing else (a note, a file, a store row) makes it landed.
"""

import json
import re
from pathlib import Path

from .common import FactoryError, command_words, git

TASKS_DIR = 'docs/tasks'
KINDS = ('spec', 'interface', 'behaviour', 'fix')
FIELDS = {
    'id': str,
    'parent': str,
    'kind': str,
    'paths': list,
    'accept': str,
    'risk': list,
    'depends': list,
    'stubs': list,  # code the spec lands so its tests compile and fail by running; the build replaces it
    'retires': list,  # landed acceptance tests it retires, by path (a re-cut or a new task of a changed requirement)
    'wave_task': str,  # the wave file's task this task serves (`<wave>/<id>`), so a changed requirement finds it
    'full_area': bool,  # the task needs the whole project in its work area, not the part a very large project gives it
    'data_change': bool,  # the task changes data, so a failed release range is not rolled back by itself
}
REQUIRED = ('id', 'kind', 'paths', 'accept')
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$')


# the sections a risky task's contract must fill (the spec skill lists the same three)
RISKY_SECTIONS = ('Who can use it', 'What could go wrong', 'How it is undone')
# The design part of a contract: a section `Design` whose sub-sections list names, one `- <path>` or
# `- <path>::<symbol>` per line (the spec skill describes each; the merge job checks `Changes` and `Follows` against
# the code map).
DESIGN_PARTS = ('Changes', 'Adds', 'Follows', 'Data', 'Tests')
RESERVED = ('.s', '.0', '.r', '.p', '.l')  # the ids of a spec, interface, re-cut, plan and lessons change
TASK_LINE = re.compile(r'^Task:[ \t]*(\S+)[ \t]*$', re.M)
REVERT_LINE = re.compile(r'^Reverts:[ \t]*(\S+)[ \t]*$', re.M)  # a landing that takes a task out of the landed set


def path_problem(p):
    if isinstance(p, str) and re.search(r'[\x00-\x1f\x7f]', p):  # a line break would be two paths to the hook, one here
        return 'path %r holds a control character (a line break, a tab...)' % p
    if isinstance(p, str) and (p.startswith('/') or '..' in p.split('/')):
        return 'path %r must be relative to the repository and stay inside it' % p


def manifest_problems(m, task_dir=None):
    """Everything wrong with one manifest (a parsed JSON value). Empty means valid."""
    if not isinstance(m, dict):
        return ['task.json must hold a JSON object']
    out = []
    for k in sorted(set(m) - set(FIELDS)):
        out.append('unknown field %r' % k)
    for k in REQUIRED:
        if not m.get(k):
            out.append('%s is missing or empty' % k)
    for k, t in FIELDS.items():
        if k in m and not isinstance(m[k], t):
            out.append('%s must be a %s' % (k, {str: 'string', list: 'list', bool: 'true or false'}[t]))
    if out:
        return out
    if not ID_RE.match(m['id']) or m['id'].endswith(('.s', '.0', '.r', '.p', '.l')):
        out.append('id %r: letters, digits, ".", "_" or "-"; the suffixes .s, .0, .r, .p and .l are reserved' % m['id'])
    if task_dir is not None and Path(task_dir).name != m['id']:
        out.append('id %r does not match its folder %r' % (m['id'], Path(task_dir).name))
    if m['kind'] not in KINDS:
        out.append('kind must be one of %s' % ', '.join(KINDS))
    if m.get('parent') and not ID_RE.match(m['parent']):
        out.append('parent %r is not a task id' % m['parent'])
    for k in ('paths', 'risk', 'depends', 'retires', 'stubs'):
        if any(not isinstance(x, str) or not x.strip() for x in m.get(k, [])):
            out.append('%s must hold non-empty strings' % k)
    out += [x for x in map(path_problem, m['paths'] + m.get('stubs', [])) if x]
    try:
        command_words(m['accept'])
    except FactoryError as e:  # the judge and the grade read its words: a quote that is never closed cannot be read
        out.append('accept ' + str(e).split("' ", 1)[1])
    if m['id'] in m.get('depends', []) or m.get('parent') == m['id']:
        out.append('a task cannot depend on or be the parent of itself')
    return out


def lint_dir(task_dir, risky=False, design=True, design_lines=10, existing=False):
    """Problems of one docs/tasks/<id>/ folder: its manifest and its contract. `risky` says the task is risky by what
    main says (the card's risk label, the settings' risk paths): the sections are then required even when the manifest
    the spec itself wrote claims no risk. `design` (setting `spec_design`) says whether the design part is judged, and
    `existing` that the task changes files that are on main, so the part is required."""
    task_dir = Path(task_dir)
    p = task_dir / 'task.json'
    try:
        m = json.loads(p.read_text(encoding='utf-8'))
    except OSError as e:
        return ['%s: cannot read (%s)' % (p, e.strerror or e)]
    except ValueError as e:
        return ['%s: not valid JSON (%s)' % (p, e)]
    out = ['%s: %s' % (p, x) for x in manifest_problems(m, task_dir)]
    c = task_dir / 'contract.md'
    if not c.is_file() or not c.read_text(encoding='utf-8').strip():
        out.append('%s: missing or empty (every task states its contract)' % c)
    elif risky or (isinstance(m, dict) and m.get('risk')):  # a risky task is specified in full
        out += ['%s: %s' % (c, x) for x in risky_section_problems(c.read_text(encoding='utf-8'))]
    if c.is_file():
        out += [
            '%s: %s' % (c, x) for x in design_problems(c.read_text(encoding='utf-8'), design, design_lines, existing)
        ]
        from plandecide import decider

        out += [
            '%s:%s' % (c, x) for x in decider.spec_problems(c.read_text(encoding='utf-8'), task_dir)
        ]  # its `## Acceptance` lines
    return out


DESIGN_NAME = re.compile(
    r'[-*]\s+`?([^`\s]{1,200})`?$'
)  # one line of a design list: "- <path>" or "- <path>::<symbol>"


def design_lines_of(text):
    """{part: [its non-empty lines]} for the sub-sections of the section headed `Design` that are design parts, and
    under the key None every line of that section that is in none of them (text before the first list, a sub-heading
    that is not a part, what stands under it). {} when the contract has no such section. The section ends at the next
    heading that is not deeper than its own; the inside of a code fence is text, never a heading."""
    out, depth, part, fenced = {}, 0, None, False
    for line in text.splitlines():
        h = None if fenced else re.match(r'(#+)\s*(.*?)\s*#*\s*$', line)
        fenced = fenced != line.lstrip().startswith('```')
        if h:
            level, name = len(h.group(1)), h.group(2).lower()
            depth = 0 if depth and level <= depth else depth
            if not depth and name == 'design':
                depth = level
                continue
            part = next((x for x in DESIGN_PARTS if x.lower() == name), None) if depth else None
            if depth and level > depth and part is None:
                out.setdefault(None, []).append(line.strip())
            elif part:
                out.setdefault(part, [])
        elif depth and line.strip():
            out.setdefault(part, []).append(line.strip())
    return out


def design_names(text):
    """{part: [names]} of a contract's design part. A name is the text after the dash, trimmed, with no backticks; a
    part that is absent is absent from the result, and `- none` gives an empty list."""
    found = {}
    for part, lines in design_lines_of(text).items():
        hits = [DESIGN_NAME.match(x) for x in lines]
        if part:
            found[part] = [m.group(1) for m in hits if m and m.group(1).lower().rstrip('.') != 'none']
    return found


def design_problems(text, on=True, limit=10, needed=False):
    """What is wrong with the design part of a contract, as sentences. Off (`on` false): not looked at. A part that is
    there must hold the five lists and nothing else, each name on a line of its own and short (`limit` names to a list,
    four times that in all). `needed` (the task changes files that exist on main): the part must be there, all five
    lists, even if only `- none`."""
    lines = design_lines_of(text)
    if not on or not lines and not needed:
        return []
    if needed and not lines:
        return [
            'the contract has no design part, and the task changes files that exist on main: add a section "Design" '
            'with the lists %s (write "- none" for nothing)' % ', '.join(DESIGN_PARTS)
        ]
    out = []
    if needed:
        out = [
            'the design part must have the list "%s" (write "- none" for nothing)' % x
            for x in DESIGN_PARTS
            if x not in lines
        ]
    if lines.get(None):
        out.append('the design part holds only the lists %s, not %r' % (', '.join(DESIGN_PARTS), lines[None][0]))
    names = design_names(text)
    for part in DESIGN_PARTS:
        bad = [x for x in lines.get(part, []) if not DESIGN_NAME.match(x)]
        if bad:
            out.append(
                'design list "%s": one name per line as "- <path>" or "- <path>::<symbol>", not %r' % (part, bad[0])
            )
        if part in lines and not lines[part]:
            out.append('design list "%s" is empty (write "- none" for nothing)' % part)
        if len(names.get(part, [])) > limit:
            out.append('design list "%s" holds %d names, at most %d' % (part, len(names[part]), limit))
    if sum(map(len, names.values())) > 4 * limit:
        out.append('the design part holds %d names, at most %d' % (sum(map(len, names.values())), 4 * limit))
    return out


def risky_section_problems(text):
    """Each section a risky contract must fill that is missing or empty, as a sentence."""
    bodies, current = {}, None
    for line in text.splitlines():
        if line.startswith('#'):
            current = line.lstrip('#').strip().lower()
            bodies.setdefault(current, [])
        elif current is not None and line.strip():
            bodies[current].append(line.strip())
    return [
        'a risky task must fill the section "%s" (missing or empty)' % name
        for name in RISKY_SECTIONS
        if not bodies.get(name.lower())
    ]


def design_rules(cfg):
    """(whether the design part is judged, how many names it may hold) as the settings say (`spec_design`,
    `design_lines`): the one reading, for the merge job and for `task-lint`."""
    return cfg.get('spec_design', 'on') == 'on', cfg.get('design_lines', 10)


def lint(root, args=(), out=print, cfg=None):
    """`task-lint`: returns the number of problems found."""
    design, lines = design_rules(cfg or {})
    base = Path(root) / TASKS_DIR
    dirs = [Path(a) if Path(a).is_dir() else Path(a).parent for a in args] or (
        sorted(d for d in base.iterdir() if d.is_dir()) if base.is_dir() else []
    )
    bad = []
    for d in dirs:
        bad += lint_dir(d, design=design, design_lines=lines)
    for b in bad:
        out('PROBLEM ' + b)
    out('task-lint: %d task(s), %d problem(s)' % (len(dirs), len(bad)))
    return len(bad)


# --- reading from main


def show(root, ref, path):
    r = git(root, 'show', '%s:%s' % (ref, path), check=False)
    return r.stdout if r.returncode == 0 else None


def manifests_at(root, ref):
    """Every valid manifest on `ref`, by id. An invalid manifest on main is a refusal, never skipped silently."""
    r = git(root, 'ls-tree', '-r', '--name-only', ref, '--', TASKS_DIR + '/', check=False)
    out = {}
    for path in r.stdout.splitlines():
        parts = path.split('/')
        if len(parts) != 4 or parts[3] != 'task.json':
            continue
        try:
            m = json.loads(show(root, ref, path) or '')
        except ValueError:
            raise FactoryError('%s on %s is not valid JSON' % (path, ref)) from None
        bad = manifest_problems(m, parts[2])
        if bad:
            raise FactoryError('%s on %s: %s' % (path, ref, '; '.join(bad)))
        out[m['id']] = dict({'parent': '', 'risk': [], 'depends': []}, **m)
    return out


AS_IS = '.factory/as-is.json'  # the record of what a project was when the factory came to it


def arrival(root, ref):
    """The commit on `ref` where the factory arrived: the one that added the as-is record, else the first that added the
    settings, '' when neither is on `ref`. What is at or before it is the old process's: no `Task:` trailer there is a
    landing the factory made."""
    args = ['log', ref, '--first-parent', '--diff-filter=A', '--format=%x00%H', '--name-only', '--']
    out = git(root, *args, AS_IS, '.factory/config.json', check=False).stdout
    first = {p: b.split()[0] for b in out.split('\x00')[1:] for p in b.split()[1:]}  # newest first: the oldest wins
    return first.get(AS_IS) or first.get('.factory/config.json') or ''


def landed(root, ref):
    """{task id: sha} from `Task:` trailers on the first-parent history of `ref` (the oldest landing wins). A trailer
    is a landing of the factory's only after the factory arrived (`arrival`) and only for a task it planned (its
    manifest was on main before the commit) or for a spec, interface, re-cut, plan or lessons change, which have no
    manifest of their own: the old process's trailers, before or after, are not. A later commit whose trailer says
    `Reverts: <task>` takes that task out again."""
    args = ['log', ref, '--first-parent', '-m', '--reverse', '--name-status']
    log = git(root, *args, '--format=%x01%H%x00%B%x02').stdout
    out, old, planned = {}, arrival(root, ref), set()
    only_planned = bool(old)  # a history the factory never came to is its own: every trailer counts
    for entry in log.split('\x01')[1:]:
        head, _, names = entry.partition('\x02')
        sha, body = head.split('\x00', 1)
        if old:  # the commits up to the factory's arrival are the old process's: none is a landing
            old = '' if sha == old else old
        else:
            trailer = body.strip().split('\n\n')[-1]  # the trailer block is the last paragraph
            for tid in TASK_LINE.findall(trailer):
                if tid.endswith(RESERVED) or tid in planned or not only_planned:
                    out.setdefault(tid, sha)
            for tid in REVERT_LINE.findall(trailer):  # main took the task back: it is not landed, and may land again
                out.pop(tid, None)
        for line in names.splitlines():  # a manifest added is a task planned, one removed is not
            mark, _, name = line.partition('\t')
            if re.fullmatch(TASKS_DIR + r'/[^/]+/task\.json', name) and mark in 'AD':
                (planned.add if mark == 'A' else planned.discard)(name.split('/')[2])
    return out


def reverted(root, ref):
    """The task ids a `Reverts:` trailer on the first-parent history of `ref` took back (the same trailer reading as
    `landed`; a line in the body of a message is not a trailer)."""
    log = git(root, 'log', ref, '--first-parent', '--format=%B%x01').stdout
    return {t for entry in log.split('\x01') for t in REVERT_LINE.findall(entry.strip().split('\n\n')[-1])}


def prd_table(root, ref):
    """A markdown table of every task on `ref`, its state from trailers alone."""
    ms, done = manifests_at(root, ref), landed(root, ref)
    rows = ['| Task | Parent | Kind | Risk | State | Landed in |', '|---|---|---|---|---|---|']
    for tid in sorted(set(ms) | {t for t in done if not t.endswith(('.s', '.r', '.p', '.l'))}):
        m = ms.get(tid, {})
        rows.append(
            '| %s | %s | %s | %s | %s | %s |'
            % (
                tid,
                m.get('parent') or '-',
                m.get('kind', '-'),
                ', '.join(m.get('risk') or []) or '-',
                'landed' if tid in done else 'open',
                done[tid][:12] if tid in done else '-',
            )
        )
    return '\n'.join(rows) + '\n'


def check_table(text, table):
    """True when `text` holds exactly the generated table between `<!-- prd-table -->` markers (or is it)."""
    m = re.search(r'<!-- prd-table -->\n(.*?)<!-- /prd-table -->', text, re.S)
    return (m.group(1) if m else text) == table


UNPROVEN = re.compile(r'(?im)^Unproven:[ \t]*(.*(?:\n(?![A-Za-z][\w ]*:|\s*$).*)*)')


def unproven_of(body):
    """What a builder's pull request says remains unproven ('' when it says nothing): the text of its one
    `Unproven:` section, to the next blank line."""
    m = UNPROVEN.search(body or '')
    return ' '.join(m.group(1).split()) if m else ''
