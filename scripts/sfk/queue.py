"""factory queue: the next card comes from the approved wave file on main.

A wave file is one JSON file per wave under `wave_dir` on main: {"tasks": [{id, title, goal, acceptance, paths, risk,
depends}]}. The queue opens a card for each task whose dependencies have landed, in file order, up to the number of
builders (`parallel`) counting the cards it opened that are still open. It never opens a task twice: each card carries
a `Wave task: <wave>/<id>` line and the queue reads the cards it opened. A task with an unknown dependency, in a
cycle, with a repeated id, an unknown risk label or no paths is held, with each task that waits for it, and every other
task opens; a wave file that is not one, or a fault in the plan's own documents, stops every card (`sort_out`).
A task whose paths overlap a live card's waits for it, and with `owner_items_max` items waiting for the owner nothing
is opened. A card a person opened by hand is compared too, when its build starts (`runner.overlaps`): it waits for a
live card on paths that overlap, naming it. A
dependency closed without landing or being dropped is named as the reason its dependents wait."""

import hashlib
import json
import re
import shutil
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from adoption import adopt
from brief import body as brief_body
from brief import cards as brief_cards
from brief import guard as brief_guard
from brief import labels as brief_labels
from brief import signature as brief_signature
from hostos import textio
from pace import choice

from . import flow, page, runner, selfreport, tasks, words
from .common import FactoryError, git, glob_re, links_out, now, shared_git_folder
from .leaks import safe

MARK = re.compile(r'^Wave task: (\S+)\s*$', re.M)
GOAL_ROOT = re.compile(r'^Goal root: (\S+)\s*$', re.M)  # the goal a replacement belongs to, written when its card opens
WAVE_FILE = re.compile(r'^(?:wave-|w)\d+\.json$')  # only files named so are wave files: the as-is findings are not one


def is_wave_file(path):
    return bool(WAVE_FILE.match(str(path).rsplit('/', 1)[-1]))


FIELDS = ('id', 'title', 'goal')


def wave_order(paths):
    """Wave files in the order the queue reads them: by the number in the file name, then by name."""
    return sorted(paths, key=lambda p: (int((re.findall(r'\d+', Path(p).name) or ['0'])[0]), p))


def read(root, cfg):
    """Every task of every wave file on main, as dicts with `wave` and `key` (wave/id) added. Raises FactoryError
    naming the file and the task when anything is wrong."""
    ref = 'refs/remotes/origin/' + cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (cfg['main'], ref), check=False)
    base = cfg['wave_dir'].rstrip('/') + '/'
    files = wave_order(
        p for p in git(root, 'ls-tree', '-r', '--name-only', ref, '--', base).stdout.splitlines() if is_wave_file(p)
    )
    out, problems = validate({p: tasks.show(root, ref, p) or '' for p in files}, cfg, base)
    if problems:
        raise FactoryError('wave file refused as a whole: ' + '; '.join(problems))
    return out


PROBLEM_AT = re.compile(r"(\S+\.json)(?: task (\d+)(?: \('([^']*)'\))?|:(\d+): )")


def sort_out(root, cfg):
    """(tasks, held, whole): the plan on main sorted by who is at fault. `whole` holds the problems that stop every
    card (a file that is not JSON, a file that is not a wave, a fault in the requirement, the Master PRD or the README);
    `held` is {wave/id: reason} for each task a problem names, each task of a wave a problem of the wave names, and each
    task that waits on a held one. Every other task opens as it would have."""
    from . import plan, trace

    ref = 'refs/remotes/origin/' + cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (cfg['main'], ref), check=False)
    base = cfg['wave_dir'].rstrip('/') + '/'
    files = wave_order(
        p for p in git(root, 'ls-tree', '-r', '--name-only', ref, '--', base).stdout.splitlines() if is_wave_file(p)
    )
    texts = {p: tasks.show(root, ref, p) or '' for p in files}
    out, problems = validate(texts, cfg, base)
    at = {(t['where'].split(' task ')[0], plan.line_of(texts[t['where'].split(' task ')[0]], t['id'])): t for t in out}
    held, whole = {}, []
    for problem in problems + plan_in_use_problems(root, cfg):
        m = PROBLEM_AT.match(problem)
        reason = problem[m.end() :] if m and m.group(4) else problem.partition(': ')[2]
        if not m or not m.group(1).startswith(base):
            whole.append(problem)
        elif m.group(1) == base + 'trace.json':  # the trace: held are the tasks of the requirement it is about
            for key in trace.holds(root, ref, reason, out):
                held.setdefault(key, reason)
        elif m.group(4) and (m.group(1), int(m.group(4))) in at:
            held.setdefault(at[(m.group(1), int(m.group(4)))]['key'], reason)
        elif m.group(2):
            wave = m.group(1)[len(base) : -len('.json')]
            held.setdefault('%s/%s' % (wave, m.group(3)) if m.group(3) else m.group(0).strip(), reason)
        else:  # a problem of the wave file itself: none of its tasks opens
            wave = m.group(1)[len(base) : -len('.json')]
            for t in out:
                if t['wave'] == wave:
                    held.setdefault(t['key'], reason)
    spread(out, held)
    return out, held, whole


def spread(out, held):
    """A task that waits on a held one is held for it."""
    key_of = {}
    for t in out:
        key_of.setdefault(t['id'], t['key'])  # a repeated id names the first task that carried it
    for _ in out:
        for t in out:
            gone = next((d for d in t.get('depends', []) if key_of.get(d) in held), None)
            if gone and t['key'] not in held:
                held[t['key']] = 'it waits for %s, which is held: %s' % (key_of[gone], held[key_of[gone]])


def validate(texts, cfg, base):
    """(tasks, problems) for wave files given as {path: text}. The one rule for a wave file: `read` refuses what it
    finds, and `factory plan check` reports the same problems on a plan that is not on main yet."""
    out, problems, seen = [], [], {}
    for path, text in texts.items():
        try:
            data = json.loads(text)
            items = data['tasks']
        except (ValueError, KeyError, TypeError):
            problems.append('%s: not a JSON object with a "tasks" list' % path)
            continue
        wave = path[len(base) : -len('.json')]
        for i, t in enumerate(items if isinstance(items, list) else [], 1):
            where = '%s task %d' % (path, i)
            if not isinstance(t, dict):
                problems.append('%s: needs to be an object with an id, a title and a goal' % where)
                continue
            bad = [k for k in FIELDS if not isinstance(t.get(k), str) or not t.get(k).strip()]
            bad += [k for k in ('acceptance', 'paths', 'risk', 'depends') if not _strings(t.get(k, []))]
            bad += (
                ['paths (a task must name the files it may change)']
                if not t.get('paths') and 'paths' not in bad
                else []
            )
            bad += [
                k
                for k in ('id', 'title', 'paths', 'risk', 'depends')
                if k not in bad and any(c in x for x in _flat(t.get(k)) for c in '\n\r`')
            ]
            if 'id' not in bad and re.search(r'\s', t['id']):  # the card's `Wave task:` line is read back as one word
                bad.append('id (one word: no spaces)')
            if bad or not t.get('acceptance'):
                problems.append('%s: needs %s' % (where, ', '.join(bad or ['acceptance'])))
                continue
            where += " ('%s')" % t['id']
            if t['id'] in seen:
                problems.append("%s: id '%s' is used twice (first in %s)" % (where, t['id'], seen[t['id']]))
            seen[t['id']] = path
            problems += [
                '%s: unknown risk label %s' % (where, r) for r in t.get('risk', []) if r not in cfg['risk_labels']
            ]
            out.append(dict(t, wave=wave, key='%s/%s' % (wave, t['id']), where=where))
    for t in out:
        problems += ["%s: unknown dependency '%s'" % (t['where'], d) for d in t.get('depends', []) if d not in seen]
    problems += cycles(out)
    return out, problems


def _strings(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def cycles(items):
    deps = {t['id']: t.get('depends', []) for t in items}
    where = {t['id']: t['where'] for t in items}
    out, done = [], set()

    def visit(tid, path):
        if tid in path:
            out.append('%s: dependency cycle %s' % (where[tid], ' -> '.join(path[path.index(tid) :] + [tid])))
        elif tid not in done and tid in deps:
            for d in deps[tid]:
                visit(d, path + [tid])
            done.add(tid)

    for t in deps:
        visit(t, [])
    return out


def neutralised(text):
    """Task text copied into a card, with every line that would act as one of the factory's own marks (the machine's,
    a sorter's, a trust comment, the queue's own lines) turned into plain words by a leading quote mark."""
    marks = (flow.MAIN_FIX, flow.SORT_LINE, flow.PLANNED, flow.NAMED, selfreport.LINE, flow.TRUST_RE, MARK, GOAL_ROOT)
    return '\n'.join('> ' + ln if any(rx.match(ln.strip()) for rx in marks) else ln for ln in str(text).split('\n'))


def _flat(v):
    """The strings of a task field, whether it holds one or a list of them."""
    return [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def card_body(t, v1=False):
    """The card a task is opened as. `v1`: as the queue wrote it before the must-not and undo sections and the mark."""
    acceptance = '\n'.join('- ' + a for a in t['acceptance'])
    paths = ', '.join('`%s`' % neutralised(p) for p in t['paths']) or 'none named'
    reach = '## Reach\n%s\n\n' % neutralised(json.dumps(t['reach'], sort_keys=True)) if t.get('reach') else ''
    held = (
        ''
        if v1
        else ''.join(
            '## %s\n%s\n\n' % (head, neutralised(t[k]))
            for k, head in (('must_not', 'Must not change'), ('undo', 'How it is undone'))
            if isinstance(t.get(k), str) and t[k].strip()
        )
    )
    root = 'Goal root: %s\n' % t['root'] if t.get('replaces') and t.get('root') not in (None, t['key']) else ''
    body = '## Goal\n%s\n\n## Acceptance\n%s\n\n%s%sPaths it may change: %s\n\nWave task: %s\n%s' % (
        neutralised(t['goal']),
        neutralised(acceptance),
        held,
        reach,
        paths,
        t['key'],
        root,
    )
    return body if v1 else brief_body.stamp(body)


def reconcile_labels(gh, cfg, issue, t):
    """An open card's risk labels follow its task, add-only: a risk the plan now names is put on the card; one it no
    longer names stays (an owner takes it off by hand, and only then is its review released), and the card is told so
    once. A label a person added is never the plan's, so nothing is said of it."""
    n, risk, have = issue['number'], list(t.get('risk') or []), flow.label_names(issue)
    add = brief_labels.to_add(risk, have)
    spare = [lb for lb in have if lb in cfg['risk_labels'] and lb not in risk]
    if add:
        gh.add_labels(n, add)
    if not (add or spare) or not hasattr(gh, 'label_events'):
        return
    kit = {x.lower() for x in (gh.login(), cfg['accounts'].get('runner'), cfg['accounts'].get('merger')) if x}
    try:
        events = gh.label_events(n)
        comments = gh.comments(n)
    except FactoryError:
        return  # the history cannot be read this pass: this card's notes wait for the next, and nothing new is said
    put = {
        (e.get('label') or {}).get('name')
        for e in events
        if e.get('event') == 'labeled' and str((e.get('actor') or {}).get('login') or '').lower() in kit
    }
    taken = {(e.get('label') or {}).get('name') for e in events if e.get('event') == 'unlabeled'}
    for lb in brief_labels.unsaid(brief_labels.dropped(risk, have, set(cfg['risk_labels']), put), comments, kit):
        gh.comment(n, brief_labels.NOTE % lb)
    for lb in brief_labels.unsaid_back([x for x in add if x in taken], comments, kit):
        gh.comment(n, brief_labels.BACK % lb)  # the plan wins: the label is back, and the card says how to release it


def rewrite_body(gh, cfg, issue, t):
    """An open card's body follows its task: a change to what the task is built to reaches the card, and a card from
    before the must-not and undo sections gets them. A body a person edited is theirs and is left. A card that only
    gains sections keeps the approvals it has: the brief line it was judged under is put right in the same step."""
    old, new = issue.get('body') or '', card_body(t)
    how = brief_body.how(old, new, card_body(t, v1=True))
    if not how:
        return
    n = issue['number']
    comments = gh.comments(n)
    kit = (gh.login(), cfg['accounts'].get('runner'), cfg['accounts'].get('merger'))
    replies = flow.replied_sections(gh, cfg, comments)
    answers = flow.owner_answers(cfg, comments)
    judged = brief_guard.seen(comments, kit) == brief_guard.current(old, replies, answers)
    if (gh.issue(n).get('body') or '') != old:  # a person edited it while this was being read: theirs
        return
    gh.set_issue_body(n, new)
    if how == 'upgrade' and judged:
        gh.comment(n, brief_guard.line(brief_guard.current(new, replies, answers), 'rewrite'))


def opened(gh, cfg):
    """{wave/id: card issue} for the cards the queue opened (open and closed), by the marker line. Only an issue
    written by the queue's own accounts counts: anyone can label an issue and paste a marker into it."""
    # a lookup by a task's key finds its card by the task's id too: a task moved to another wave keeps its card
    out = brief_cards.Cards()
    for key, issue in marked(gh, cfg):
        out.setdefault(key, issue)
    return out


def kit_logins(gh, cfg):
    """The accounts the kit itself writes with, as lower-case logins: the runner's account (`factory queue`) and the
    checks machine's (`machine --once`), never an agent's account."""
    return {gh.login().lower(), *((cfg['accounts'].get(k) or '').lower() for k in ('merger', 'runner'))} - {''}


def marked(gh, cfg):
    """[(wave/id, card issue)] of every card the queue opened, one for each card (a key may have had more than one)."""
    ours = kit_logins(gh, cfg)
    return [
        (m.group(1), issue)
        for issue in gh.issues_all(cfg['label'])
        if (m := MARK.search(issue.get('body') or ''))
        and ((issue.get('user') or {}).get('login') or '').lower() in ours
    ]


def prefix(pattern):
    """The folder or file a path pattern starts at: everything before its first wildcard, without a trailing slash."""
    return re.split(r'[*?\[]', pattern, maxsplit=1)[0].rstrip('/')


def norm(path):
    """A path as two names for one file compare: no doubled or `./` parts, no leading slash, and lower case (two names
    that differ only by case are one file on common disks)."""
    return re.sub(r'(^|/)(\./)+', r'\1', re.sub(r'/+', '/', path.lower())).lstrip('/')


def overlap(a, b):
    """True when two path patterns may name the same file. A pattern is matched against a plain path; two patterns are
    judged by their literal starts (one begins with the other), so a doubt over-blocks and never misses."""
    a, b = (norm(x) for x in (a, b))
    pa, pb = prefix(a), prefix(b)
    wa, wb = pa != a.rstrip('/'), pb != b.rstrip('/')
    if wa and wb:  # the starts as written: `src/a/` (a whole folder) is not the start of `src/ab/`
        ra, rb = (re.split(r'[*?\[]', x, maxsplit=1)[0] for x in (a, b))
        return ra.startswith(rb) or rb.startswith(ra)
    if wa or wb:
        pat, lit = (a, b.rstrip('/')) if wa else (b, a.rstrip('/'))
        if glob_re(pat).match(lit):
            return True
    return pa == pb or pa == '' or pb == '' or pa.startswith(pb + '/') or pb.startswith(pa + '/')


def clash(t, other):
    """The first pattern of task `t` that overlaps a pattern of task `other`, or ''."""
    return next((p for p in t['paths'] for q in other['paths'] if overlap(p, q)), '')


def dependency_waits(gh, cfg, t, by_id, cards, landed):
    """[(text, dep issue or None)] for each dependency of task `t` that has not landed, with the reason."""
    out = []
    for d in t.get('depends', []):
        dep = cards.get(by_id[d]['key'])
        if dep is None:
            out.append(('%s (no card yet)' % by_id[d]['key'], None))
        elif str(dep['number']) not in landed:
            if dep.get('state') == 'closed' and 'dropped' not in flow.label_names(dep):  # (not landed: tested above)
                from reporting import queuewords

                why = (
                    '%s; you choose: reopen card #%d so it is built, or drop it for good so the owner '
                    'sees the task on the page' % (queuewords.closed_words(gh, cfg, dep), dep['number'])
                )
            else:
                why = runner.card_hold(gh, cfg, dep['number']) or 'not landed'
            out.append(('%s (card #%d %s)' % (by_id[d]['key'], dep['number'], why), dep))
    return out


def holds(root, cfg, gh, landed, items=None):
    """The tasks held by a card that was closed (by hand or dropped) and never landed: {key, text, since, late}. A hold
    is late once `hold_deadline_hours` have passed since the card closed (or when GitHub gives no closing time); the
    page then lists it for the owner again. `items` is the plan, when the caller has read it already."""
    try:
        items = read(root, cfg) if items is None else items
    except FactoryError:
        return []
    cards, by_id = opened(gh, cfg), {t['id']: t for t in items}
    out = []
    for t in items:
        if t['key'] in cards:
            continue
        for text, dep in dependency_waits(gh, cfg, t, by_id, cards, landed):
            if dep is not None and dep.get('state') == 'closed':
                since = dep.get('closed_at') or ''
                late = not since or now() - flow._time(since) > timedelta(hours=cfg['hold_deadline_hours'])
                out.append(
                    {
                        'key': t['key'],
                        'text': text,
                        'since': since,
                        'late': late,
                        'card': dep['number'],
                        'dropped': 'dropped' in flow.label_names(dep),
                    }
                )
    return out


def goal_keys(items):
    """A function from a card's key, or a `replaces`, to the key its task has in the plan now: a task moved to another
    wave keeps its card, and an id is used once."""
    by_id = {brief_signature.task_key(t['key']): t['key'] for t in items}
    return lambda key: by_id.get(brief_signature.task_key(key), key)


def goal_links(items):
    now = goal_keys(items)
    return {t['key']: now(t['replaces']) for t in items if isinstance(t.get('replaces'), str)}


def goal_state(gh, cfg, items, landed):
    """{root: {'cards', 'failed', 'keys', 'allowance', 'dropped', 'over'}} for each goal with a failed card; `over` is
    true for a goal that has used up the replans `goal_replans_max` allows and the owner's allowances, or that the owner
    dropped; {} when the setting is 0 (no limit)."""
    from planning import goals

    limit = cfg.get('goal_replans_max') or 0
    if not limit:
        return {}
    kit = kit_logins(gh, cfg)
    links, groups, out, names, was, now = goal_links(items), {}, {}, {}, {}, goal_keys(items)
    pairs = marked(gh, cfg)
    cards = [(now(k), i) for k, i in pairs]
    kept = {k: now(m.group(1)) for k, i in cards if (m := GOAL_ROOT.search(i.get('body') or ''))}
    for (key, issue), (marker, _) in zip(cards, pairs):
        groups.setdefault(goals.root_of(key, links, kept)[0], []).append(issue)
        names[issue['number']], was[issue['number']] = key, marker
    for root, cards in groups.items():
        ends = []
        for i in cards:
            why = ''
            if i.get('state', 'open') == 'open' and flow.stage_of(i) == 'human':
                _, st = flow.read_state(gh.comments(i['number']), gh.login())
                why = goals.parked_end(st, i['number'], cfg) if st.get('parked') in flow.SIDES else ''
            ends.append({'number': i['number'], 'end': goals.end_of(i, str(i['number']) in landed, why)})
        failed = goals.failed(ends)
        more, dropped = 0, False
        for i in cards if failed else ():  # the owner's lines: a drop stays whatever happened to the cards since
            a, d = goals.standing(gh.comments(i['number']), kit)
            more, dropped = more + a, dropped or d
        if failed:
            out[root] = {
                'cards': sorted(i['number'] for i in cards),
                'failed': failed,
                'keys': {names[n] for n in failed},
                'moved': sorted({was[n] for n in failed if was[n] != names[n]}),  # counted by task id, from a key gone
                'allowance': more,
                'dropped': dropped,
                'over': dropped or goals.limit_reached(failed, limit, more),
            }
    return out


def goal_why(g):
    """Why a task of a goal that has used up its replans is held, in words."""
    if g['dropped']:
        return 'its goal was dropped by the owner'
    if g['moved']:  # counted through the task's id, from a key the plan no longer has: said so, it may be new work
        return (
            'a task with this name failed %d times before, as %s; if this is new work, allow one more try on the page'
            % (len(g['failed']), ', '.join(g['moved']))
        )
    return 'its goal has had %d candidates fail (cards %s) and no more opens until you allow one' % (
        len(g['failed']),
        ', '.join('#%d' % n for n in g['failed']),
    )


def goal_hold(items, cards, over, held):
    """Hold each task with no card of a goal in `over`; a task that waits on one is held for it. A card that is live
    goes on to finish its run."""
    for t in items:
        g = over.get(t.get('root'))
        if g and g['over'] and t['key'] not in cards:
            held[t['key']] = goal_why(g)
    spread(items, held)


def kit_identity():
    """What the kit's own rules are, as one digest of its code: a kept answer of the plan check is only as good as the
    rules that gave it, and a kit that was updated has other ones."""
    code = sorted(Path(__file__).parent.parent.glob('*/*.py'))  # the core and every package beside it
    return hashlib.sha256(b''.join(p.read_bytes() for p in code)).hexdigest()


def plan_files(cfg):
    """The lines of a partial work tree (non-cone) that hold what the plan check reads from files (git alone names the
    rest): the README, the plan's wave files (the plan's folder, or only `wave-*.json` when that is the project's own
    root), the master document's and the tasks' folders; never the project's code, however large it is. A folder's
    name is escaped as `hiding.pattern` escapes one; a name that is only `*` would be the whole project: refused."""
    import posixpath

    from freshstart import hiding

    from . import plan

    out = ['/README.md']
    for f in sorted({plan.WAVE_DIR, str(cfg.get('wave_dir', plan.WAVE_DIR)), 'docs/program', 'docs/tasks'}):
        f = posixpath.normpath('/' + f.strip().strip('/')).lstrip('/')
        if f.strip('*') == '' and f:
            raise FactoryError('the plan folder %r would be the whole project: name a folder of its own' % f)
        out += [hiding.pattern(f)[1:] + '/'] if f not in ('', '.') else ['/wave-*.json']
    return out


def plan_in_use_problems(root, cfg):
    """Problems `plan check` reports on main, when the project has a plan there (a requirement or a Master PRD). An
    unfilled template or an unfinished plan never becomes a card."""
    from . import plan

    ref = 'refs/remotes/origin/' + cfg['main']
    if not any(tasks.show(root, ref, path) is not None for path in (plan.REQUIREMENT, plan.PRD)):
        return []
    try:
        lines = plan_files(cfg)
    except FactoryError as e:
        return [str(e)]
    sha = git(root, 'rev-parse', ref).stdout.strip()  # what the check says depends on this commit and the settings only
    memo = Path(root) / '.factory' / 'work' / 'plan-check.json'
    key = hashlib.sha256((sha + kit_identity() + json.dumps(cfg, sort_keys=True, default=str)).encode()).hexdigest()
    try:
        kept = json.loads(memo.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        kept = {}
    if kept.get('key') == key:  # main has not moved: no checkout of the whole project for the same answer
        return kept['problems']
    live = git(root, 'worktree', 'list', '--porcelain', check=False).stdout  # a pass still checking one is not stopped
    base = Path(root).resolve() / '.factory' / 'work'  # the project's own folder: no other project's, no other user's
    base.mkdir(parents=True, exist_ok=True)
    for old in base.glob('plan-*'):  # left by a pass that was stopped (a signal)
        try:  # another pass of this project may remove its own between the listing and here
            if time.time() - old.stat().st_mtime > 3600 and str(old) not in live:
                shutil.rmtree(str(old), ignore_errors=True)
        except OSError:
            continue
    git(root, 'worktree', 'prune', check=False)
    work = Path(tempfile.mkdtemp(prefix='plan-', dir=str(base)))
    try:
        tree = work / work.name  # a name made for this pass: git names a checkout's records by it
        git(root, 'worktree', 'add', '-q', '--detach', '--no-checkout', str(tree), ref)
        git(tree, 'sparse-checkout', 'set', '--no-cone', *lines)  # the plan's files only: never the project
        git(tree, 'checkout', '-q', 'HEAD')
        try:
            problems = (
                [why] if (why := links_out(tree)) else plan.check_cfg(tree, ref, cfg)
            )  # a link out: nothing is read
        finally:
            git(root, 'worktree', 'remove', '--force', str(tree), check=False)
    finally:
        shutil.rmtree(str(work), ignore_errors=True)
    try:
        memo.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(memo, json.dumps({'key': key, 'problems': problems}))
    except OSError:
        pass  # a copy that cannot be kept only costs the next pass another check
    return problems


def hold_items(root, cfg, gh, landed):
    """The items for a task held too long by a card that was closed and never landed: one per closed card,
    with its two choices (open the card again so it is built, or drop it for good). Pressing writes the choice; the
    machine applies it. The version is when the card was closed, so a press for an earlier closing does nothing."""
    from reporting import queuewords

    from . import approvals, words

    out = {}
    try:
        items = read(root, cfg)  # the plan is read once for the whole pass
    except FactoryError:
        items = []
    for h in holds(root, cfg, gh, landed, items):
        if not h['late'] or h['card'] in out or h.get('dropped'):
            continue
        out[h['card']] = {
            'item': approvals.item('hold', h['card']),
            'title': 'Card #%d was closed and tasks wait for it' % h['card'],
            'version': 'closed:%s' % (h['since'] or 'unknown'),
            'values': ['reopen', 'drop'],
            'sentence': words.say(
                'Card #%d did not land (%s), and %s waits for it'
                % (h['card'], queuewords.closed_words(gh, cfg, gh.issue(h['card'])), h['key']),
                'Nothing that depends on it can start',
                'Reopen it so it is built, or drop it for good so the tasks that need it are shown to you',
            ),
        }
    for goal, g in goal_state(gh, cfg, items, landed).items():
        if g['over'] and not g['dropped']:
            n = g['cards'][-1]
            out['goal/%d' % n] = {
                'item': approvals.item('goal', n),
                'title': 'Goal %s has been tried %d times and has not landed' % (goal, len(g['failed'])),
                'version': 'goal:%d:%d' % (len(g['failed']), g['allowance']),
                'values': ['more', 'drop'],
                'labels': {'more': 'Allow one more try', 'drop': 'Drop the goal for good'},
                'sentence': words.say(
                    (
                        'A task with this name failed %d times before, as %s (cards %s). If this is new work, press '
                        '"Allow one more try" to let it run'
                        % (len(g['failed']), ', '.join(g['moved']), ', '.join('#%d' % c for c in g['failed']))
                        if g['moved']
                        else 'Goal %s has had %d candidates fail (cards %s) and has not landed; %d replans were allowed'
                        % (
                            goal,
                            len(g['failed']),
                            ', '.join('#%d' % c for c in g['failed']),
                            cfg['goal_replans_max'] + g['allowance'],
                        )
                    ),
                    'No new card opens for it until you say; a card of it that is running goes on to finish',
                    'Allow one more try, or drop the goal for good: a drop is final, and to try it again write a task '
                    'without `replaces`, which is a new goal',
                ),
            }
    return list(out.values())


PLACEHOLDERS = ('<write the requirement', '<describe what', '<describe the parts', '"TBD"', '<name each')


def unwritten(root, cfg):
    """The owner's item when the plan on main is still the template set-up wrote ('' when it is not): the plan has to
    be written before any card can open."""
    from . import plan, words

    ref = 'refs/remotes/origin/' + cfg['main']
    texts = [tasks.show(root, ref, path) for path in (plan.REQUIREMENT, plan.PRD)]
    if not any(texts):
        return ''
    if not any(x in (t or '') for t in texts for x in PLACEHOLDERS) and not any(
        is_wave_file(Path(f).name) and '"TBD"' in (tasks.show(root, ref, f) or '')
        for f in git(root, 'ls-tree', '-r', '--name-only', ref, '--', 'docs/plan/', check=False).stdout.split()
    ):
        return ''
    return words.say(
        'The plan is not written yet: it is still the blank form set-up left',
        'Nothing can be built until it says what the product must do',
        'Tell the planning agent what you want, or write the requirement in the plan folder, then open the plan change',
    )


def stops(root, cfg):
    """What stops the queue: ({task: why it is held}, [problems of the plan as a whole]); both empty when nothing stops
    it, and for a blank plan, which is an item for the owner and not a refusal of the plan."""
    if unwritten(root, cfg):
        return {}, []
    try:
        _, held, problems = sort_out(root, cfg)
    except (FactoryError, OSError) as e:
        held, problems = {}, [str(e).replace('wave file refused as a whole: ', '')]
    return held, problems


RECENT_FILE, BEHIND = 'factory-queue-recent.json', 600  # in the shared git folder: never tracked, one per computer


def recent(root, repo):
    """{task key: card number} of the cards the queue opened for `repo` in the last BEHIND seconds, for any process of
    this computer (the machine's pass, the runner, `factory queue` by hand): GitHub's listing can be behind a card made
    a moment ago. Read and written only by the queue run that holds `queue.lock`."""
    folder = shared_git_folder(root)
    try:
        data = json.loads((Path(folder) / RECENT_FILE).read_text(encoding='utf-8') if folder else '{}')
    except (OSError, ValueError):
        return {}
    return {k: n for k, (n, when) in (data.get(repo) or {}).items() if time.time() - when < BEHIND}


def remember(root, repo, key, number):
    """Add a card the queue just opened to what `recent` returns."""
    if not (folder := shared_git_folder(root)):
        return  # not in a repository: the listing alone is the queue's word, as before
    try:
        path = Path(folder) / RECENT_FILE
        data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        data.setdefault(repo, {})[key] = [number, time.time()]
        textio.write_text(path, json.dumps(data))
    except (OSError, ValueError):
        pass  # a file that cannot be read or written: the listing alone is the queue's word, as before


def run(root, cfg, gh, out=print):
    """Open the cards that are due, one run at a time (a second one at the same moment would list the same cards and
    open them again). Returns a line per task that waits and per card opened."""
    lock = runner.Lock(root, 'queue.lock')
    try:
        lock.__enter__()
    except FactoryError:
        line = 'another queue run is in progress, so this one opens nothing'
        out(line)
        return [line]
    try:
        return _run(root, cfg, gh, out)
    finally:
        lock.__exit__()


def waiting_reasons(root, cfg, gh, rows=None, landed=None):
    """{task key: why it waits} for every task that has no card yet and is not opened by the next run (a dependency, a
    clash of files, no free builder, a hold, a full owner list or staging), and for an opened card held at its build
    start (dropped, waiting for a simpler version or for a person). The reading a run makes; it opens nothing. The page
    passes the `rows` and the `landed` set it has already read, so the cards are not read twice in one pass."""
    reasons = {}
    _run(root, cfg, gh, lambda *_: None, reasons=reasons, dry=True, read=(rows, landed))
    for key, issue in opened(gh, cfg).items():
        if issue.get('state', 'open') == 'open' and (why := runner.card_hold(gh, cfg, issue['number'])):
            reasons.setdefault(key, 'its card #%d is %s' % (issue['number'], why))
    return reasons


def _run(root, cfg, gh, out, reasons=None, dry=False, read=(None, None)):
    from adoption import cutover
    from planning import goals

    if line := cutover.in_progress(gh, cfg, root):  # the cut-over pauses the queue by itself, and says so
        out(line)
        return [line]
    try:
        items, held, bad = sort_out(root, cfg)
    except FactoryError as e:
        items, held, bad = [], {}, [str(e)]
    if bad:
        waiting = [
            p['number'] for p in gh.open_prs() if ((p.get('head') or {}).get('ref') or '').endswith('.p')
        ]  # the plan's own change
        line = words.say(
            'The plan on %s has %d problem%s, so no card opens' % (cfg['main'], len(bad), '' if len(bad) == 1 else 's'),
            'Nothing is built from a plan that has a problem',
            'Fix the first one, then check the plan again (%s)' % bad[0],
        )
        if waiting:  # the owner's plan is not on main yet: what main holds is only the blank form
            line = words.say(
                'No card opens yet: the plan is still in pull request #%d, and main holds only the blank form'
                % waiting[0],
                'Nothing is built until the plan pull request lands',
                'Let it pass its checks and give your yes; the problems listed for main then no longer apply (%s)'
                % bad[0],
            )
        out(line)
        return [line]
    landed = read[1] if read[1] is not None else adopt.landed(gh, cfg, root, 'refs/remotes/origin/' + cfg['main'])
    cards = opened(gh, cfg)
    for key, n in recent(root, cfg['repo']).items():  # GitHub's listing can be behind a card made a moment ago
        if key not in cards:
            try:  # a read of the card itself is not behind: only a card that is there is counted
                cards[key] = gh.issue(n)
            except (FactoryError, KeyError):
                pass
    links = goal_links(items)
    now = goal_keys(items)
    kept = {now(k): now(m.group(1)) for k, i in cards.items() if (m := GOAL_ROOT.search(i.get('body') or ''))}
    for t in items:  # the goal each task belongs to: a card that recorded its root keeps it when the plan has moved on
        t['root'] = goals.root_of(t['key'], links, kept)[0]
    over = goal_state(gh, cfg, items, landed)
    goal_hold(items, cards, over, held)  # a goal that has used up its replans
    by_id = {t['id']: t for t in items}
    for key, issue in cards.items():  # an open card's body follows its task
        task = next((t for t in items if t['key'] == key and t.get('acceptance')), None)
        if (
            task
            and not dry
            and key not in held
            and issue.get('state', 'open') == 'open'
            and str(issue['number']) not in landed
        ):
            rewrite_body(gh, cfg, issue, task)
            reconcile_labels(gh, cfg, issue, task)
    live = [i for i in cards.values() if i.get('state', 'open') == 'open' and str(i['number']) not in landed]
    live_tasks = [(i, t) for i in live for t in items if cards.get(t['key']) is i]
    room = (choice.asked(cfg, root) or max(1, int(cfg.get('parallel') or 1))) - len(live)
    rows = read[0] if read[0] is not None else page.cards(root, cfg, gh, landed)
    backlog = page.owner_load(root, cfg, gh, rows)
    unshown = sum(1 for x in rows if x['stage'] == 'landed')
    full = backlog >= cfg['owner_items_max'] or unshown > cfg['landed_unshown_max']
    lines, reasons = [], {} if reasons is None else reasons
    if unshown > cfg['landed_unshown_max']:
        lines.append(
            '%d tasks have landed and are not yet shown working in staging (the limit is %d): the queue opens nothing '
            'more until they are' % (unshown, cfg['landed_unshown_max'])
        )
    elif full:
        lines.append(
            '%d items wait for the owner (the limit is %d): the queue opens nothing more'
            % (backlog, cfg['owner_items_max'])
        )
    for key, why in held.items():
        if key not in cards:
            lines.append('%s: held, and the other tasks go on: %s' % (key, why))
            reasons[key] = why
    failed_tasks = {k: t for g in over.values() for k in g['keys'] for t in items if t['key'] == k}
    for t in items:
        if t['key'] in cards or t['key'] in held:
            continue
        if 'replaces' not in t and (
            twin := goals.lookalike(t, failed_tasks)
        ):  # a replacement the plan does not declare
            lines.append(
                '%s: note: it repeats the title or the files of %s, whose card failed, and does not say `replaces`'
                % (t['key'], twin)
            )
        waits = [text for text, _ in dependency_waits(gh, cfg, t, by_id, cards, landed)]
        busy = next(((i, clash(t, o), o) for i, o in live_tasks if clash(t, o)), None)
        if waits:
            reasons[t['key']] = 'waiting on %s' % ', '.join(waits)
        elif busy:
            card = (
                'card #%d' % busy[0]['number']
                if busy[0]['number']
                else 'the card the next run opens for ' + busy[2]['key']
            )
            reasons[t['key']] = 'waiting for %s, which changes the same files (%s)' % (card, busy[1])
        elif full:
            reasons[t['key']] = 'ready, waiting for the owner to clear the list or for staging to show landings working'
        elif room > 0:
            labels = [cfg['label']] + [r for r in t.get('risk', [])]
            issue = (
                {'number': 0} if dry else gh.create_issue(safe(t['title'], 200, markup=False), card_body(t), labels)
            )  # a title can break a page
            if not dry:
                remember(root, cfg['repo'], t['key'], issue['number'])
            live_tasks.append((issue, t))
            room -= 1
            lines.append('%s: opened card #%d' % (t['key'], issue['number']))
            continue
        else:
            reasons[t['key']] = 'ready, waiting for a free builder'
        lines.append('%s: %s' % (t['key'], reasons[t['key']]))
    if not lines:  # a run that opens nothing says why
        lines.append(
            'Nothing to open: every task in the plan already has its card'
            if items
            else 'Nothing to open: the plan on %s holds no task' % cfg['main']
        )
    for line in lines:
        out(line)
    return lines
