"""`factory plan check`: the plan files are finished before anything is built from them.

Three kinds of file: the requirement (`docs/plan/requirement.md`), the Master PRD (one line per requirement, each
with a stable id `R-<n>`) and one `docs/plan/wave-<n>.json` per wave. A wave file is a JSON object:
`{"wave": 1, "requirements": ["R-1"], "tasks": [{id, title, goal, acceptance, paths, risk, depends, requirements}]}`.
Every problem is one line `file:line: what is wrong`. An id is retired, never deleted: a retired requirement stays on
its line, marked `(retired)`.
"""

import json
import re
import unicodedata
from pathlib import Path

from chatstart import problemgroups
from freshstart import planmeaning
from planning import trace_words
from planning.formatting import format_file
from setupguard.guard import MASTER_TAKEN

from . import codemap, functional, queue, tasks, trace, words
from .adapters import INSTALL_TARGETS
from .common import DEFAULTS, NOTES_FILE, FactoryError, git, glob_re, push_to, tree_path
from .pack import ROOT as PACK_ROOT

REQUIREMENT = 'docs/plan/requirement.md'
PRD = 'docs/program/PRD.md'
WAVE_DIR = 'docs/plan'  # the `wave_dir` setting overrides it; the queue reads the same setting
MAX_ACCEPT = 7
SECTIONS = ('Architecture', 'Outside services')  # the plan names these, filled
OWNER_MARKS = ('<!-- factory-owner:begin -->', '<!-- factory-owner:end -->')
REQ_ID = r'R-\d+'
REQ_LINE = re.compile(r'^\s*(?:[-*|]\s*)?\**(%s)\b(.*)$' % REQ_ID)


DEFAULT_LINE = REQ_LINE.pattern


def unseen(line):
    """The sentence that refuses an acceptance line nobody could see happen, or ''. The words are read as tokens, never
    by a pattern that could backtrack, and only after the line is known to be short."""
    if len(line) > planmeaning.MOST_LINE:
        return 'is too long to be read: cut it into shorter lines'
    text = planmeaning.plain(line)
    letters = [c for c in text if c.isalpha()]
    if letters and sum(c.isascii() for c in letters) * 2 < len(letters):
        planmeaning.UNREAD.append(line)
        return ''  # a person reads this line
    low = planmeaning.NOT_NUMBER.sub(' ', text.lower())
    if any(c.isdigit() for c in low) or planmeaning.SEEABLE.search(low):
        return ''
    for t in re.findall(r'\w+', low):
        if (
            t in planmeaning.WORDS
            or t.startswith(tuple(planmeaning.STEMS))
            or t[2:].startswith(tuple(planmeaning.STEMS))
            or (len(t) > 4 and t.endswith('ed'))
        ):
            return ''
    return 'has no number and no word like shows, returns or refuses: %r' % text[:60]


def unmarked(task, risk_paths):
    """The sentence that refuses a task which changes (or makes) a risky path without the risk label of the glob that
    matched it, or ''. Case and the direction of a slash do not matter; a bare folder counts."""
    have = (
        {r.lower() for r in task.get('risk') or [] if isinstance(r, str)}
        if isinstance(task.get('risk'), list)
        else set()
    )
    for key in ('paths', 'creates'):
        for p in task.get(key) if isinstance(task.get(key), list) else []:
            q = p.replace('\\', '/').lower() if isinstance(p, str) else ''
            for g, label in risk_paths.items():
                hit = q and (glob_re(g.lower()).match(q) or glob_re(g.lower()).match(q.rstrip('/') + '/x'))
                if hit and 'risk/%s' % label not in have:
                    return 'changes %s, which the kit classes as risky: add "risk/%s" to its "risk" list' % (p, label)
    return ''


def master_collision(root):
    """The one sentence for a project that already has its own file where the factory keeps its master requirements
    document, or '': the same words in the wizard's check, the plan's problems and the requirement-ids refusal."""
    path = Path(root) / PRD
    text = path.read_text(errors='replace') if path.is_file() else None
    if text is None or (REQ_BEGIN in text and REQ_END in text):
        return ''
    return MASTER_TAKEN % (PRD, REQ_BEGIN, REQ_END)


def pattern_unmatched(text, most=None):
    """The refusal of an owner's id pattern that matches no line of `text`, or more than `most` (the project's
    `plan_requirements_max`): '' otherwise. Nothing is kept."""
    if REQ_LINE.pattern == DEFAULT_LINE:
        return ''
    n, most = sum(bool(REQ_LINE.match(ln)) for _, ln in lines_of(text)), most or DEFAULTS['plan_requirements_max']
    if n > most:
        return (
            'your pattern matched %d lines, more than the %d requirements a plan holds: I keep nothing and say so'
            % (n, most)
        )
    return '' if n else 'your pattern matched no requirement: I keep nothing and say so'


def use_id_pattern(pattern):
    """Let a project keep its own requirement ids (`id_pattern`: a regex one whole id matches). Empty: R-<n>."""
    global REQ_LINE
    try:
        REQ_LINE = re.compile(r'^\s*(?:[-*|]\s*)?\**(%s)\b(.*)$' % (pattern or REQ_ID))
    except re.error as e:
        raise FactoryError('id_pattern is not a regular expression: %s' % e) from None


UNFINISHED = re.compile(
    r'\b(?:TBD|TODO|FIXME|XXX)\b|\?\?\?|<(?!name>)[^<>\n]*\b(?:fill|describe|write|name)\b[^<>\n]*>'
)
HEADING = re.compile(r'^ {0,3}#+\s*(.*?)\s*$')
UNDERLINE = re.compile(r'^ {0,3}(?:=+|-+)\s*$')  # under a line of text: that line is a heading
NO_QUESTION = re.compile(r'^[-*\s]*(?:none|no open questions?)\.?\s*$', re.I)


def lines_of(text):
    return list(enumerate(text.splitlines(), 1))


def unfinished(path, text):
    found = ((n, UNFINISHED.search(x)) for n, x in lines_of(text))
    return ['%s:%d: unfinished marker %r' % (path, n, m.group(0)) for n, m in found if m]


def open_questions(path, text):
    """Anything under an "Open questions" heading that is not "None"."""
    out, inside, rows = [], False, lines_of(text)
    for i, (n, line) in enumerate(rows):
        h = HEADING.match(line)
        under = line.strip() and i + 1 < len(rows) and UNDERLINE.match(rows[i + 1][1])  # a setext heading
        if h or under:
            inside = (h.group(1) if h else line.strip()).lower().startswith('open question')
        elif inside and line.strip() and not NO_QUESTION.match(line) and not UNDERLINE.match(line):
            out.append('%s:%d: open question: %s' % (path, n, line.strip()))
    return out


REQ_BEGIN, REQ_END = '<!-- factory-requirements:begin -->', '<!-- factory-requirements:end -->'


def inside_requirements(text):
    """[(line number, line)] of what lies between the factory's own markers in a PRD, and only that: a project's own
    numbered lists elsewhere in the document are never read as requirements."""
    out, inside = [], False
    for n, line in lines_of(text):
        if line.strip() == REQ_BEGIN:
            inside = True
        elif line.strip() == REQ_END:
            inside = False
        elif inside:
            out.append((n, line))
    return out


def requirement_lines(text):
    """[(id, line number, retired)] for each requirement line inside the factory's marked section of the PRD."""
    out, later = [], False
    for n, line in inside_requirements(text):
        h = HEADING.match(line)
        if h:
            later = h.group(1).lower().startswith('later')  # that list names requirements, it does not define them
        m = None if later else REQ_LINE.match(line)
        if m:
            out.append((m.group(1), n, 'retired' in m.group(2).lower().split(':')[0]))
    return out


def section(text, name):
    """[(line number, line)] of the non-empty lines under the heading `## name` (any depth), or None when the heading
    is missing."""
    out, inside, found = [], False, False
    for n, line in lines_of(text):
        h = HEADING.match(line)
        if h:
            inside = h.group(1).lower().startswith(name.lower())
            found = found or inside
        elif inside and line.strip():
            out.append((n, line.strip()))
    return out if found else None


def later_list(text):
    """{requirement id: (line number, reason)} from the `## Later` section: lines `- R-3: why it waits`."""
    found = ((n, REQ_LINE.match(line)) for n, line in section(text, 'Later') or [])
    return {m.group(1): (n, m.group(2).lstrip(': \t').strip()) for n, m in found if m}


def coverage_problems(prd, reqs, parsed):
    """Every requirement that is not retired is served by a task in some wave file, or is on the later list with a
    reason; the later list names no requirement that does not exist."""
    out = []
    served = set()
    for w in parsed.values():
        for t in (w.get('tasks') or []) if isinstance(w, dict) else []:
            if isinstance(t, dict) and isinstance(t.get('requirements'), list):
                served |= {r for r in t['requirements'] if isinstance(r, str)}
    later = later_list(prd)
    ids = {r for r, _, _ in reqs}
    for rid, n, retired in reqs:
        if retired or rid in served:
            continue
        if rid not in later:
            out.append('%s:%d: requirement %s has no task and is not on the later list' % (PRD, n, rid))
        elif not later[rid][1]:
            out.append('%s:%d: requirement %s is on the later list with no reason' % (PRD, later[rid][0], rid))
    for rid, (n, _) in later.items():
        if rid not in ids:
            out.append('%s:%d: the later list names unknown requirement %s' % (PRD, n, rid))
    return out


def section_problems(prd):
    out = []
    for name in SECTIONS:
        body = section(prd, name)
        if not body or all(NO_QUESTION.match(x) and name == 'Architecture' for _, x in body):
            out.append(
                '%s:1: the "%s" section is missing or empty: write it under a heading "## %s" in the file, anywhere '
                'outside the two marker lines (the requirement lines are the only ones between them)'
                % (PRD, name, name)
            )
    return out


def readme_problems(root, ref=None):
    p = Path(root) / 'README.md'
    text = tasks.show(root, ref, 'README.md') or '' if ref else p.read_text() if p.is_file() else ''
    begin, end = OWNER_MARKS
    if begin in text and end in text:  # the owner section is the kit's, not the project's own words
        text = text.split(begin)[0] + text.split(end, 1)[1]
    words = [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith('#')]
    return [] if words else ['README.md:1: the README says nothing about the product yet']


PLAN_OWNED = ('docs/plan/', 'docs/tasks/', 'docs/program/', '.github/')


def folded(paths):
    """[(name, the name it clashes with)] among these paths and the folders above them: names of any level that differ
    only by case or accent form, of which a Mac keeps one. Too many, never too few: casefold joins 'ß' and 'ss'."""
    seen, out = {}, []
    for name in sorted({'/'.join(p.split('/')[:i]) for p in paths for i in range(1, p.count('/') + 2)}):
        other = seen.setdefault(unicodedata.normalize('NFC', name).casefold(), name)
        out += [(name, other)] * (other != name)
    return out


def case_clashes(root):
    """[(path, the name it clashes with, whether the plan's own files are involved)] in the tree as git holds it, never
    as the disk does: a Mac's disk keeps one of two such names and would show none."""
    names = git(root, 'ls-files', '-z', check=False).stdout.split('\0')
    return [
        (path, other, any(x.lower().startswith(PLAN_OWNED) or x.lower() == 'readme.md' for x in (path, other)))
        for path, other in folded(n for n in names if not {'.factory', 'node_modules'} & set(n.split('/')))
    ]


def case_problems(root):
    """The clashes that involve the plan's own files: those the factory cannot work with. The project's own are told
    as information (`case_note`), never as the factory's fault."""
    return [
        '%s:1: %s differs from %s only by letter case or accent form, and a Mac keeps just one' % (path, path, other)
        for path, other, own in case_clashes(root)
        if own
    ]


def case_note(root):
    """One line about the project's own names that clash by case, with their count ('' when there are none)."""
    n = sum(1 for _, _, own in case_clashes(root) if not own)
    return (
        words.say(
            'The project has %d name%s that differ%s from another only by letter case or accent form'
            % (n, 's'[: n != 1], 's'[: n == 1]),
            "A Mac keeps just one of each, but they are the project's own files and the factory does not need them",
            'Nothing to do for the factory; the project may want to rename them',
        )
        if n
        else ''
    )


def prd_problems(root, text, ref):
    out, seen = [], {}
    if why := master_collision(root):  # the same sentence set-up and `plan ids` say
        out.append('%s:1: %s' % (PRD, why))
    for rid, n, _ in requirement_lines(text):
        if rid in seen:
            out.append('%s:%d: requirement %s is used twice (first on line %d)' % (PRD, n, rid, seen[rid]))
        seen.setdefault(rid, n)
    shown = git(root, 'show', '%s:%s' % (ref, PRD), check=False)  # the PRD on `ref`: {requirement id: its line}
    was = {i: n for i, n, _ in requirement_lines(shown.stdout)} if ref and shown.returncode == 0 else {}
    for rid in sorted(set(was) - set(seen)):
        out.append(
            '%s:%d: requirement %s was on line %d on main and is gone (retire it, never delete it)'
            % (PRD, was[rid], rid, was[rid])
        )
    return out


def line_of(text, task_id):
    """The line where a task starts in a wave file, so a problem can name it."""
    for n, line in lines_of(text):
        if re.search(r'"id"\s*:\s*%s' % re.escape(json.dumps(task_id)), line):
            return n
    return 1


def task_problems(path, text, t, known, retired, max_lines=400):
    """What `factory queue` does not check: the acceptance lines and the requirements a task serves."""
    n, name = line_of(text, t.get('id')), 'task %s' % t.get('id')
    out = []
    accept = t.get('acceptance')
    if isinstance(accept, list):
        if not 1 <= len(accept) <= MAX_ACCEPT:
            out.append('%s:%d: %s needs 1 to %d acceptance lines' % (path, n, name, MAX_ACCEPT))
        for i, line in enumerate(accept, 1):
            if not isinstance(line, str) or not line.strip():
                out.append('%s:%d: %s has an empty acceptance line (line %d of its list)' % (path, n, name, i))
            elif why := unseen(line):
                out.append('%s:%d: %s: acceptance line %d %s' % (path, n, name, i, why))
    for key, what in (('must_not', 'what it must not change'), ('undo', 'how it is undone')):
        if not isinstance(t.get(key), str) or not t[key].strip():
            out.append('%s:%d: %s has no "%s" line (%s)' % (path, n, name, key, what))
    size = t.get('size')
    if isinstance(size, bool) or not isinstance(size, int) or size < 1:
        out.append('%s:%d: %s has no "size" (its predicted changed lines, a number)' % (path, n, name))
    elif size > max_lines:
        out.append('%s:%d: %s is sized at %d lines, above the limit of %d' % (path, n, name, size, max_lines))
    out += ['%s:%d: %s: %s' % (path, n, name, x) for x in map(tasks.path_problem, t.get('paths') or []) if x]
    reqs = t.get('requirements')
    if not reqs or not isinstance(reqs, list):
        out.append('%s:%d: %s names no requirement' % (path, n, name))
        return out
    for r in reqs:
        if r in retired:
            out.append('%s:%d: %s names retired requirement %s' % (path, n, name, r))
        elif r not in known:
            out.append('%s:%d: %s names unknown requirement %s' % (path, n, name, r))
    return out


def wave_problems(path, text, w, known, retired, wave_size, max_lines=400, first_of_new=False, limited=False):
    from .tasks import path_problem  # `tasks` is the wave's list here

    tasks = w.get('tasks')
    if not isinstance(tasks, list) or any(not isinstance(t, dict) for t in tasks):
        return ['%s:1: a wave file holds an object with a "tasks" list of objects' % path]
    out = []
    if len(tasks) > wave_size:
        out.append(
            '%s:%d: %d tasks is more than the wave size %d (the first one over is task %s)'
            % (path, line_of(text, tasks[wave_size].get('id')), len(tasks), wave_size, tasks[wave_size].get('id'))
        )
    if first_of_new and len(tasks) != 1:
        out.append('%s:1: the first wave of a new project holds one task, and this one holds %d' % (path, len(tasks)))
    if limited:  # once the first wave has landed, a later wave carries its own limits and the number it should move
        out += limit_problems(path, w)
    # an adopted project is planned one area at a time: every task is inside the wave's area; a wave may name several
    # (`areas`, a list; `area` is a list of one) and a task is inside when each of its paths is inside one of them
    named = w.get('areas', w.get('area'))
    areas = [named] if isinstance(named, str) else named
    if areas is not None and (
        not isinstance(areas, list) or not areas or any(not isinstance(a, str) or path_problem(a) for a in areas)
    ):
        out.append(
            '%s:1: the wave\'s "area" (or each of its "areas") is a folder inside the project, written as a path' % path
        )
        areas = None
    served = set()
    for t in tasks:
        out += task_problems(path, text, t, known, retired, max_lines)
        for p in [p for p in t.get('paths') or [] if areas and isinstance(p, str)]:
            if not any((p + '/').startswith(a.rstrip('/') + '/') for a in areas):
                out.append(
                    "%s:%d: task %s changes %s, outside the wave's area %s"
                    % (path, line_of(text, t.get('id')), t.get('id'), p, ', '.join(areas))
                )
        served |= {r for r in t.get('requirements') or [] if isinstance(r, str)}
    wanted = w.get('requirements')
    if not wanted or not isinstance(wanted, list):
        out.append('%s:1: the wave names no requirements, so nothing says what it must cover' % path)
    for r in wanted if isinstance(wanted, list) else []:
        if r in retired:
            out.append('%s:1: wave names retired requirement %s' % (path, r))
        elif r not in known:
            out.append('%s:1: wave names unknown requirement %s' % (path, r))
        elif r not in served:
            out.append('%s:1: requirement %s is in this wave and no task serves it' % (path, r))
    return out


def limit_problems(path, w):
    """A wave after the first landing names its limits (new files, new outside packages) and its measure."""
    out = []
    limits = w.get('limits')
    if not isinstance(limits, dict) or not all(
        isinstance(limits.get(k), int) and not isinstance(limits.get(k), bool) and limits[k] >= 0
        for k in ('new_files', 'new_packages')
    ):
        out.append('%s:1: the wave has no "limits" with whole numbers "new_files" and "new_packages"' % path)
    measure = w.get('measure')
    if not isinstance(measure, dict) or not all(
        isinstance(measure.get(k), str) and measure[k].strip() for k in ('name', 'command', 'target')
    ):
        out.append('%s:1: the wave has no "measure" with a "name", the "command" that prints it and a "target"' % path)
    return out


def nth_task_line(text, n):
    """The line of the n-th task of a wave file (1 when it cannot be told)."""
    starts = [i for i, x in lines_of(text) if re.search(r'"id"\s*:', x)]
    return starts[n - 1] if 0 < n <= len(starts) else 1


def queue_problems(waves, texts, risk_labels, wave_dir):
    """What `factory queue` would refuse, by its own rule, as file:line: problem."""
    _, found = queue.validate({p: texts[p] for p in waves}, {'risk_labels': risk_labels}, wave_dir.rstrip('/') + '/')
    out = []
    for problem in found:
        path = next((p for p in waves if problem.startswith(p)), '')
        where = problem.partition(': ')[0]
        who, nth = re.search(r"\('([^']*)'\)", where), re.search(r' task (\d+)', where)
        text = texts.get(path, '')
        line = line_of(text, who.group(1)) if who else nth_task_line(text, int(nth.group(1))) if nth else 1
        out.append('%s:%d: %s' % (path, line, problem[len(path) :].lstrip(': ')))
    return out


def requirement_texts(text):
    """{id: the requirement's line, trimmed} for each requirement line of a Master PRD."""
    return {m.group(1): line.strip() for _, line in inside_requirements(text) for m in [REQ_LINE.match(line)] if m}


def edited_prd(prd, proposal, rid, why):
    """The PRD with an inbox proposal in it: the line of requirement `rid` changed (a `(spec: ...)` marker it carries
    stays), or a new line at the end of the requirements and its entry (`why` it waits) on the later list."""
    lines, new = prd.split('\n'), '- %s: %s' % (rid, proposal['text'].strip())
    end = next((i for i, x in enumerate(lines) if x.strip() == REQ_END), None)
    if end is None:
        raise FactoryError('the plan has no requirements section')
    if proposal['kind'] == 'clarification':
        at = next((n - 1 for n, x in inside_requirements(prd) if (m := REQ_LINE.match(x)) and m.group(1) == rid), None)
        if at is None:
            raise FactoryError('the requirement is not in the plan')
        spec = re.search(r'\s*\(spec:[^)]*\)\s*$', lines[at])
        lines[at] = new + (spec.group(0).rstrip() if spec else '')
        return '\n'.join(lines)
    lines.insert(end, new)
    later = next((i for i, x in enumerate(lines) if re.match(r'##\s+later\b', x, re.I)), None)
    if later is None:
        return '\n'.join(lines + ['', '## Later', '- %s: %s' % (rid, why)])
    stop = next((i for i in range(later + 1, len(lines)) if lines[i].startswith('## ')), len(lines))
    kept = [x for x in lines[later + 1 : stop] if x.strip() and x.strip().lower() != 'none.']
    lines[later + 1 : stop] = kept + ['- %s: %s' % (rid, why)] + [''] * (stop < len(lines))
    return '\n'.join(lines)


def next_requirement_id(root, prd):
    """The next free requirement id (R-<n>): after every id in the PRD and in the functional specifications' files."""
    from planning import requirement_ids

    return 'R-%d' % (requirement_ids.used(prd, list(requirement_ids.sidecars_of(root).values())) + 1)


def changed_requirements(root, ref, text=None):
    """{id: 'changed' | 'retired'} for each requirement whose line differs from the PRD on `ref` (main). A requirement
    that is new is not a change: nothing was built from it. `text` is the PRD to compare (default: the one under
    root)."""
    if text is None:
        p = Path(root) / PRD
        text = p.read_text() if p.is_file() else ''
    old = git(root, 'show', '%s:%s' % (ref, PRD), check=False)
    if old.returncode != 0:
        return {}
    before, after = requirement_texts(old.stdout), requirement_texts(text)
    gone = {r for r, _, retired in requirement_lines(old.stdout) if retired}
    out = {}
    for rid, line in after.items():
        if rid in before and line != before[rid]:
            out[rid] = 'retired' if 'retired' in line.lower().split(':')[0] and rid not in gone else 'changed'
    return out


def landed_wave_keys(root, ref):
    """The wave tasks that landed: each landed manifest on `ref` names its wave task under "wave_task"."""
    landed = tasks.landed(root, ref)
    return {m['wave_task'] for tid, m in tasks.manifests_at(root, ref).items() if tid in landed and m.get('wave_task')}


TASK_FIELDS = ('goal', 'acceptance', 'paths')  # what a task is built to: a change to any of them reaches its card


def requirement_signature(root, ref, cfg, key):
    """{requirement id: a short hash of its line on `ref`} for the requirements the wave task `key` serves, as the
    plan on main says now ('retired' once it is retired, 'gone' when its line is missing). None when the task is not
    in a wave file on `ref`. A card keeps the signature it was built under; a different one means the change landed."""
    import hashlib

    base = cfg.get('wave_dir', WAVE_DIR).rstrip('/') + '/'
    names = [
        x
        for x in git(root, 'ls-tree', '-r', '--name-only', ref, '--', base).stdout.splitlines()
        if queue.is_wave_file(x)
    ]
    texts = {x: tasks.show(root, ref, x) or '' for x in names}
    found, _ = queue.validate(texts, {'risk_labels': cfg.get('risk_labels') or DEFAULTS['risk_labels']}, base)
    mine = next((t for t in found if t['key'] == key), None)
    if mine is None:
        return None
    prd = tasks.show(root, ref, PRD) or ''
    lines, retired = requirement_texts(prd), {r for r, _, gone in requirement_lines(prd) if gone}
    sig = {
        r: 'retired' if r in retired else hashlib.sha1(lines[r].encode()).hexdigest()[:10] if r in lines else 'gone'
        for r in mine.get('requirements') or []
        if isinstance(r, str)
    }
    for field in TASK_FIELDS:  # the task's own words are tracked like its requirements
        sig['task:' + field] = hashlib.sha1(json.dumps(mine.get(field), sort_keys=True).encode()).hexdigest()[:10]
    return sig


def serving(wave_tasks, rid):
    return [t for t in wave_tasks if rid in (t.get('requirements') or [])]


def follow_up_problems(root, ref, prd_text, texts, risk_labels, wave_dir):
    """A changed requirement that a landed task served needs a task that is not landed and names it: a landed task
    is never reopened, its follow-up is. One problem per requirement, at its line in the Master PRD."""
    changed = {r for r, how in changed_requirements(root, ref, prd_text).items() if how == 'changed'}
    if not changed:
        return []
    try:
        done = landed_wave_keys(root, ref)
    except FactoryError:
        return []  # a bad manifest on main is reported where it is read
    found, _ = queue.validate(
        texts, {'risk_labels': risk_labels or DEFAULTS['risk_labels']}, wave_dir.rstrip('/') + '/'
    )
    lines = {rid: n for rid, n, _ in requirement_lines(prd_text)}
    out = []
    for rid in sorted(changed):
        served = serving(found, rid)
        landed_ones = [t['key'] for t in served if t['key'] in done]
        if landed_ones and not [t for t in served if t['key'] not in done]:
            out.append(
                '%s:%d: requirement %s changed and landed task %s served it: add a task that names %s (the landed '
                'task is not reopened)' % (PRD, lines.get(rid, 1), rid, ', '.join(landed_ones), rid)
            )
    return out


def impact(root, cfg, gh=None, out=print):
    """`factory change impact`: for each changed or retired requirement of the plan under `root` against main, the
    tasks that serve it, and for each its card, spec, acceptance tests and approvals. Returns the lines."""
    ref = 'refs/remotes/origin/' + cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2), check=False)
    changed = changed_requirements(root, ref)
    base = cfg.get('wave_dir', WAVE_DIR).rstrip('/') + '/'
    texts = {
        str(p.relative_to(root)): p.read_text()
        for p in sorted((Path(root) / base).glob('*.json'))
        if queue.is_wave_file(p.name)
    }
    found, _ = queue.validate(texts, {'risk_labels': cfg.get('risk_labels') or DEFAULTS['risk_labels']}, base)
    cards = queue.opened(gh, cfg) if gh is not None else {}
    done = landed_wave_keys(root, ref)
    lines = []
    for rid in sorted(changed):
        lines.append('%s %s' % (rid, changed[rid]))
        for t in serving(found, rid):
            card = cards.get(t['key'])
            n = card['number'] if card else None
            state = 'landed' if t['key'] in done else 'open card #%s' % n if card else 'no card yet'
            row = '  task %s (%s)' % (t['key'], state)
            if n and t['key'] not in done:
                row += ': spec docs/tasks/%s/, acceptance tests under %s/%s/%s' % (
                    n,
                    cfg['acceptance_paths'][0].removesuffix('/**'),  # where the project keeps them (its setting)
                    n,
                    approvals_of(gh, cfg, card),
                )
            lines.append(row)
    if not lines:
        lines.append('no requirement changed or retired against %s' % cfg['main'])
    for line in lines:
        out(line)
    return lines


def approvals_of(gh, cfg, card):
    """', approvals: <account> approved ...' for the card's spec or build pull request, or ', no approvals'."""
    from . import flow

    n = card['number']
    f = flow.facts(gh, cfg, gh.issue(n), cfg['accounts'].get('runner') or '')
    got = sorted(
        '%s %s' % (who, how)
        for who, how in dict(f['reviews'], **{k + ' (check)': v for k, v in f['check_reviews'].items()}).items()
    )
    return ', approvals: ' + ', '.join(got) if got else ', no approvals'


def check(
    root,
    ref=None,
    wave_size=5,
    wave_dir=WAVE_DIR,
    risk_labels=None,
    project=None,
    max_task_lines=400,
    cfg=None,
    notes=None,
):
    """Every problem with the plan files under `root`. `ref` is main, to find ids that were on it and are gone. With
    `cfg` (the settings) and the map on, the tasks are held against the code too; what that counts goes to `notes`."""
    root, out = Path(root), []
    texts = {}
    for path in (REQUIREMENT, PRD):
        p = root / path
        if p.is_file():
            texts[path] = p.read_text()
        else:
            out.append('%s:1: missing' % path)
    waves = [w for w in sorted((root / wave_dir).glob('*.json')) if queue.is_wave_file(w.name)]
    if not waves:
        out.append('%s/wave-<n>.json:1: no wave file' % wave_dir)
    for p in waves:
        texts[str(p.relative_to(root))] = p.read_text()
    for path, text in texts.items():
        out += unfinished(path, text)
        if path.endswith('.md'):
            out += open_questions(path, text)
    prd = texts.get(PRD)
    reqs = requirement_lines(prd) if prd is not None else []
    if prd is not None:
        out += prd_problems(root, prd, ref) + section_problems(prd)
    out += readme_problems(root) + case_problems(root) + functional.problems(root)
    known = {r for r, _, retired in reqs if not retired}
    retired = {r for r, _, gone in reqs if gone}
    parsed = {}
    for path, text in texts.items():
        if not path.endswith('.json'):
            continue
        try:
            parsed[path] = json.loads(text)
        except ValueError as e:
            out.append('%s:%d: not valid JSON (%s)' % (path, getattr(e, 'lineno', 1), e))
    order = queue.wave_order(parsed)  # the order the queue reads the wave files in
    for p, w in parsed.items():  # a risky path with no risk mark on its task
        for t in (w.get('tasks') if isinstance(w, dict) else 0) or []:
            if isinstance(t, dict) and (why := unmarked(t, (cfg or DEFAULTS)['risk_paths'])):
                out.append('%s:%d: task %s %s' % (p, line_of(texts[p], t.get('id')), t.get('id'), why))
    started = False  # has anything landed on main from the plan yet?
    if ref:
        try:
            started = any(
                not t.endswith(tasks.RESERVED) for t in tasks.landed(root, ref)
            )  # a build, not a plan or spec
        except FactoryError:
            started = False
    for path, w in parsed.items():
        if isinstance(w, dict) and (isinstance(w.get('wave'), bool) or not isinstance(w.get('wave'), int)):
            out.append('%s:1: the "wave" number is missing or is not a whole number' % path)
        else:
            named = re.findall(r'\d+', Path(path).name)
            if isinstance(w, dict) and named and int(named[0]) != w.get('wave'):
                out.append(
                    '%s:1: the file name says %s and the "wave" field says %s' % (path, int(named[0]), w.get('wave'))
                )
        first = project == 'new' and isinstance(w, dict) and bool(order) and path == order[0]
        limited = started and bool(order) and path != order[0]
        out += (
            wave_problems(path, texts[path], w, known, retired, wave_size, max_task_lines, first, limited)
            if isinstance(w, dict)
            else ['%s:1: a wave file holds an object with a "tasks" list of objects' % path]
        )
    if prd is not None:
        out += coverage_problems(prd, reqs, parsed)
    good = [  # only a wave `wave_problems` accepted in form goes to the queue's rule: it reads each task as an object
        p
        for p, w in parsed.items()
        if isinstance(w, dict) and isinstance(w.get('tasks'), list) and all(isinstance(t, dict) for t in w['tasks'])
    ]
    out += queue_problems(good, texts, risk_labels or DEFAULTS['risk_labels'], wave_dir)
    if ref and cfg is not None and codemap.on(cfg, root):
        out += codemap.plan_problems(root, ref, cfg, parsed, texts, line_of, [] if notes is None else notes)
    if prd is not None:
        out += trace.problems(
            root, ref, wave_dir, requirement_texts(prd), retired, parsed, texts, notes if notes is not None else [], cfg
        )
    if prd is not None and ref:
        out += follow_up_problems(root, ref, prd, {p: texts[p] for p in good}, risk_labels, wave_dir)
    return problemgroups.merged(out)


FROZEN = 'a document you asked the factory never to touch, so a plan may not change it'


def frozen_problems(root, ref, cfg):
    """One problem for each document the owner froze that differs from `ref`."""
    from .mergejob import matches

    frozen = list(cfg.get('frozen_docs') or [])
    diff = git(root, 'diff', '--no-renames', '--name-only', ref, check=False) if frozen and ref else None
    changed = diff.stdout.split() if diff else []
    return ['%s:1: this is %s' % (f, FROZEN) for f in changed if matches(f, frozen)]


def check_cfg(root, ref, cfg, notes=None):
    """`check` with every setting it reads taken from `cfg`, the one way in: the command line, the merge job's grade of
    a plan and the queue all call it, so the first-wave rule and the size limits hold on every path."""
    return frozen_problems(root, ref, cfg) + check(
        root,
        ref,
        cfg.get('wave_size', 5),
        cfg.get('wave_dir', WAVE_DIR),
        cfg.get('risk_labels'),
        cfg.get('project'),
        cfg.get('task_lines_max', 400),
        cfg,
        notes,
    )


def run(root, cfg, out=print):
    """`factory plan check`: returns the number of problems."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2), check=False)
    notes = []
    bad = check_cfg(root, 'refs/remotes/origin/' + cfg['main'], cfg, notes)
    for line in problemgroups.report(bad):
        out(line)
    note = case_note(root)
    if note:
        out('info    ' + note)
    for note in notes:
        out('plan check: ' + note)
    out('plan check: %s' % ('%d problem(s)' % len(bad) if bad else 'ok'))
    return len(bad)


def requirement_progress(root, cfg, gh, landed):
    """(done, total, label) for the page: the requirements served by a landed task over the requirements that are not
    retired. None when the plan has no requirement lines yet (the page then counts cards)."""
    ref = 'refs/remotes/origin/' + cfg['main']
    prd = tasks.show(root, ref, PRD)
    known = {r for r, _, retired in requirement_lines(prd or '') if not retired}
    if not known:  # a project's own numbered lists are not requirements until the plan says so: no percentage yet
        return None
    before, existing = set(), []
    from adoption import adopt

    try:  # what the project already had when it was adopted, by its own ids (.factory/as-is.json)
        existing = list(json.loads(tasks.show(root, ref, adopt.AS_IS) or '{}').get('requirements') or [])
    except (ValueError, AttributeError, TypeError):  # a file of another shape: no requirement is known from it
        pass
    for r in existing if cfg.get('id_pattern') else []:  # only ids the owner named as requirements (`id_pattern`)
        if isinstance(r, dict) and isinstance(r.get('id'), str):  # by document and id: two documents' ids stay apart
            known.add((r.get('doc'), r['id']))
            if r.get('served'):
                before.add((r.get('doc'), r['id']))
    try:
        items = queue.read(root, cfg)
    except FactoryError:
        return None
    cards = queue.opened(gh, cfg)
    landed_by, all_by = {}, {}
    for t in items:
        card = cards.get(t['key'])
        for r in t.get('requirements') or []:
            all_by[r] = all_by.get(r, 0) + 1
            landed_by[r] = landed_by.get(r, 0) + bool(card and str(card['number']) in landed)
    whole = sum(1 for r in known if all_by.get(r) and landed_by[r] == all_by[r])  # every task serving it has landed
    whole += len(before - set(all_by))  # served before adoption: nothing of the factory's serves it
    partly = sum(1 for r in known if 0 < landed_by.get(r, 0) < all_by.get(r, 0))
    label = (
        "requirements with a landed task (or, before adoption, the documents' own word)"
        if before
        else 'requirements with a landed task' + ('; %d partly' % partly if partly else '')
    )
    return whole, len(known), label


SCREEN_LINES = 6  # one screen: no section is longer than this


def bullets(rows, empty):
    """The first lines of a section, then how many more; `empty` when there are none."""
    rows = [r for r in rows if r]
    out = rows[:SCREEN_LINES] + (['and %d more' % (len(rows) - SCREEN_LINES)] if len(rows) > SCREEN_LINES else [])
    return out or [empty]


def screen(root, cfg, pr, branch):
    """The one screen the owner reads before approving a plan: [(heading, [lines])] from the files of the plan pull
    request at its exact head. What you get (the requirements that are not retired), what you do not get (the later
    list, with its reasons), the monthly cost and what you must supply and by when (the PRD's `Monthly cost` and `Needed
    from you` sections, said "not stated" when the plan has none), and what was assumed for you (the requirement
    file's `Assumption:` lines). Computed, never kept: a new head gives a new screen."""
    head = (pr or {}).get('head') or ''
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (branch, branch), check=False)
    prd, req = tasks.show(root, head, PRD), tasks.show(root, head, REQUIREMENT)
    if prd is None:
        return [('The plan', ['the plan files could not be read at this version'])]

    def under(name, empty):
        return bullets([x for _, x in section(prd, name) or [] if not NO_QUESTION.match(x)], empty)

    text = dict(lines_of(prd))
    wanted, waits = [], later_list(prd)
    for rid, n, retired in requirement_lines(prd):
        if not retired and rid not in waits:  # a requirement that waits is said once, under what you do not get
            wanted.append('%s %s' % (rid, REQ_LINE.match(text[n]).group(2).lstrip(':-* \t').strip()))
    later = ['%s: %s' % (rid, why or 'no reason given') for rid, (_, why) in waits.items()]
    assumed = [x.strip().lstrip('-* ') for x in (req or '').splitlines() if 'assumption:' in x.lower()]
    traced = trace_words.screen_lines(
        root, head, cfg.get('wave_dir', WAVE_DIR), prd
    )  # a section only when the plan has one
    return [
        ('What you get', bullets(wanted, 'no requirement is written yet')),
        ('What you do not get', bullets(later, 'nothing is left for later')),
        ('Monthly cost', under('Monthly cost', 'no cost stated in the plan')),
        ('Assumed for you', bullets(assumed, 'nothing was assumed')),
        ('Needed from you, and by when', under('Needed from you', 'nothing is listed')),
    ] + [('Traced to the code', bullets(traced, ''))] * bool(traced)


POINTER = '> This document is no longer kept current. The status of the project is on the factory page'
LESSONS_FILE = '.factory/lessons.md'
KEPT = (
    '.factory/config.json',
    LESSONS_FILE,
    NOTES_FILE,
    '.factory/as-is.json',
    '.factory/dispositions.json',
)  # the rest is the runner's


IGNORE = (
    '.factory/work/',
    '.factory/runs/',
    '.factory/slots/',  # the runner's own state, written at every tick
    '.factory/records/',
    '.factory/relay/',
    '.factory/boxes/',
    '.factory/halt',
    '.factory/merge-halt',
    '.factory/*.lock',
    '.claude/skills/factory-flow-*/',  # what `install` writes: its own folders by name, never one the project owns
    '.factory/local-leak-terms.txt',
    '.factory/runner-id',  # this clone's own runner id
    '.factory/kit',  # this computer's path of the kit, written by `install`: never tracked
    '.factory/factory.db*',
    '.factory/approvals/',  # the owner's records, where an older set-up left them in the working copy
    '.factory/applied/',
    '.factory/scan-state.json',  # a stopped whole-tree scan's place
    '.factory/page.json',  # what the machine writes as it works: never part of a plan or a change
    '.factory/planted.json',
    '.factory/side_waits.json',
    '.factory/state/',  # the code map: a function of one commit, rebuilt when missing, never committed
    '__pycache__/',
    '*.pyc',
)


MAP_BEGIN = '<!-- factory-kit:begin -->'  # the line an installed map of the kit starts with


def is_map(root, name):
    """An instruction file whose map this kit wrote: install's own file, not a change of the project's."""
    path = Path(root) / name
    return (
        name in {t['instructions'] for t in INSTALL_TARGETS.values()}
        and path.is_file()
        and MAP_BEGIN in path.read_text()
    )


def changed_files(root):
    """The files that differ from the last commit, tracked or new."""
    from .mergejob import matches

    out = git(root, 'status', '--porcelain', '-uall').stdout.splitlines()
    files = (x[3:].strip().strip('"') for x in out if x.strip())
    return sorted(
        f
        for f in files
        if not matches(f, [g + '**' if g.endswith('/') else g for g in IGNORE])
        and not is_map(root, f)
        and not (f.startswith('.factory/') and f not in KEPT and not f.startswith(PACK_ROOT))
    )  # the kit's own files are not a change: all of its folder, except the few files a project keeps on main


def adopt_docs(root, cfg, ref, skip):
    """The documents `add_pointers` would change, without changing them."""
    from adoption import adopt

    from .mergejob import matches

    named, frozen = list(cfg.get('status_docs') or []), list(cfg.get('frozen_docs') or [])
    if cfg.get('project') != 'existing' or not named:
        return []
    out = []
    for row in adopt.documents(root, cfg, ref)[0]:
        path = row['path']
        if (
            matches(path, skip)
            or not matches(path, named)
            or matches(path, frozen)
            or not (Path(root) / path).is_file()
        ):
            continue
        if not (Path(root) / path).read_text().startswith(POINTER):
            out.append(path)
    return out


def add_pointers(root, cfg, ref, skip):
    """On an existing project the old status documents get one line at the top pointing to the page. Returns the
    files changed. A document already carrying the line, or a plan file, is left alone."""
    from adoption import adopt
    from chatstart import filesafe

    from .mergejob import matches

    named, frozen = list(cfg.get('status_docs') or []), list(cfg.get('frozen_docs') or [])
    if cfg.get('project') != 'existing' or not named:  # only the documents the owner names, none by default
        return []
    line, done = POINTER + (' (issue #%s).' % cfg['page_issue'] if cfg.get('page_issue') else '.'), []
    for row in adopt.documents(root, cfg, ref)[0]:
        path = row['path']
        if (
            matches(path, skip)
            or not matches(path, named)
            or matches(path, frozen)
            or not (Path(root) / path).is_file()
        ):
            continue
        text = (Path(root) / path).read_text()
        if text.startswith(POINTER):
            continue
        filesafe.put(root, Path(root) / path, line + '\n\n' + text)
        format_file(root, cfg.get('format_cmd') or '', Path(root) / path)
        done.append(path)
    return done


def pending_text(root, files=None):
    """The text of the files a plan change would post (the changed files of the tree, or those named)."""
    paths = [Path(tree_path(root, f)) for f in (changed_files(root) if files is None else files)]
    return '\n'.join(p.read_text(errors='replace') for p in paths if p.is_file())


def names_unconfirmed(root, cfg, files):
    """Why `plan open` posts nothing yet, or '': a name on the owner's private list or a character that does not show
    is in the text, or a word or link that looks like a name has no yes of the owner's on record (the owner's marked
    answer, never a file or the chat)."""
    from chatstart import names
    from freshstart import namecheck

    from . import answers, leaks

    text, listed = pending_text(root, files), leaks.listed_terms(root)
    if names.listed_in(text, listed):
        return '\n'.join(names.lines(text, listed))
    if why := namecheck.invisible(text):
        return why
    if left := answers.unanswered(cfg, root, text):
        return namecheck.ask(left, answers.set_digest(left), cfg, root)
    return ''


def open_change(root, cfg, gh, kind='plan', out=print, note=''):
    """`factory plan open` (and the lessons twin): commit the changed plan (or lessons) files on a branch the factory
    creates, open the pull request as the builder account would, and a card that tracks it."""
    from .flow import PLAN_LABEL, lessons_branch, lessons_task, plan_branch, plan_task
    from .mergejob import matches
    from .words import say

    main = cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((main,) * 2), check=False)
    if kind == 'plan':  # one change of requirements is open at a time; a second waits and says for which
        for open_pr in gh.open_prs():
            ref = (open_pr.get('head') or {}).get('ref') or ''
            if re.fullmatch(r'task/[^/]+\.p', ref):
                raise FactoryError(
                    'this plan change waits: plan pull request #%s (%s) is still open. Your edits stay as they are; '
                    'run `factory plan open` again once that one has landed or been closed' % (open_pr['number'], ref)
                )
    allowed = list(cfg.get('plan_paths') or DEFAULTS['plan_paths']) if kind == 'plan' else [LESSONS_FILE, NOTES_FILE]
    allowed = (
        [PACK_ROOT + '**'] if kind == 'pack' else allowed
    )  # a pack change: the team's own pack files, and only those
    shown = [d for d in adopt_docs(root, cfg, 'refs/remotes/origin/' + main, allowed)] if kind == 'plan' else []
    bad = kind == 'plan' and 'README.md' not in shown and readme_problems(root, 'refs/remotes/origin/' + main)
    if bad:  # the grade refuses it too, and a plan change cannot change the README
        raise FactoryError('%s on %s: merge a README, then run `factory plan open` again' % (bad[0], main))
    if shown:  # the owner sees the list before it happens
        out('I will put a one-line pointer to the page at the top of: %s' % ', '.join(shown))
    pointers = add_pointers(root, cfg, 'refs/remotes/origin/' + main, allowed) if kind == 'plan' else []
    files = changed_files(root)
    named = [n for f in files for n in f.split(' -> ')]  # a staged rename is listed as "old -> new"
    if kind == 'plan' and (held := [f for f in named if matches(f, list(cfg.get('frozen_docs') or []))]):
        raise FactoryError(
            say(
                'A plan change would touch %s, %s' % (', '.join(held), FROZEN),
                'Nothing was opened',
                'Put the document back as it was, or run set-up again and change your answer about it',
            )
        )
    again = {'plan': '`factory plan open`', 'pack': '`factory pack open`'}.get(kind, '`factory plan open-lessons`')
    stray = [f for f in files if not matches(f, allowed) and f not in pointers]
    if stray:
        raise FactoryError(
            'a %s pull request may change only its own files; also changed: %s. Put those files back as they were '
            '(or keep them for a change of their own), then run %s again' % (kind, ', '.join(stray), again)
        )
    if kind == 'lessons' and {LESSONS_FILE, NOTES_FILE} <= set(files):
        raise FactoryError(
            'a lessons change and a notes change are separate pull requests: keep one of the two files for later'
        )
    if not files:
        raise FactoryError(
            'nothing to open: no %s file has changed. Edit one of these (%s), then run %s again'
            % (kind, ', '.join(allowed), again)
        )
    if kind == 'plan' and (why := names_unconfirmed(root, cfg, files)):
        raise FactoryError(why)  # nothing is posted
    from chatstart import namefold

    from . import leaks

    found = leaks.scan_paths([Path(tree_path(root, f)) for f in files], root)  # before anything leaves this computer
    if found:
        raise FactoryError(namefold.refusal(found, root, again))
    label = PLAN_LABEL if kind == 'plan' else 'lessons'  # a pack change takes the lessons card's path
    body = '## Goal\nApprove this %s change.\n\n## Acceptance\n- the checks pass\n- the owner approves it\n' % kind
    if note:
        body += '\n' + note + '\n'
    lead = next((f for f in files if f in (PRD, REQUIREMENT)), None) or next(  # the plan's own files name the card
        (f for f in files if not f.startswith(('docs/history/', 'docs/plan/functional/'))), files[0]
    )
    issue = gh.create_issue(
        '%s: %s%s' % (kind.title(), lead, ' and %d more' % (len(files) - 1) if len(files) > 1 else ''),
        body,
        [cfg['label'], label],
    )
    n = issue['number']
    br, tid = (plan_branch(n), plan_task(n)) if kind == 'plan' else (lessons_branch(n), lessons_task(n))
    here, tmp = git(root, 'rev-parse', '--abbrev-ref', 'HEAD').stdout.strip(), 'tmp-%s-%d' % (kind, n)
    git(root, 'checkout', '-q', '-b', tmp, 'HEAD')
    git(root, 'add', '--', *files)
    git(root, 'commit', '-q', '-m', '%s change for card #%d' % (kind.title(), n))
    try:
        push_to(root, cfg, 'HEAD', br, check=True)
        git(root, 'checkout', '-q', here)
        pr = gh.create_pr(br, main, '%s change' % kind.title(), 'Task: %s\n\nPart of #%d\n' % (tid, n))
    except FactoryError as e:  # an interrupted open leaves the plan where the owner wrote it: the rerun can open it
        git(root, 'checkout', '-q', here, check=False)
        try:  # a lost reply: the pull request may be open all the same, and a second one would be a duplicate
            pr = next((p for p in gh.prs_for_branch(br) if p.get('state') == 'open'), None)
        except FactoryError:
            pr = None
        if not pr:
            git(root, 'restore', '--source', tmp, '--worktree', '--', *files, check=False)
            try:
                gh.close_issue(n)  # the card of this run: the rerun makes its own
            except FactoryError:
                pass
            raise FactoryError(
                'the pull request could not be opened (%s). Your files are as you left them: run %s again' % (e, again)
            ) from e
    gh.comment(
        n, 'Factory: opened pull request #%d for this card.\n\n<!-- factory-opened %d -->' % ((pr['number'],) * 2)
    )
    out('opened card #%d and pull request #%d on %s' % (n, pr['number'], br))
    return n, pr['number']
