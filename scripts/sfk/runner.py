"""The loop: read every open card, gather GitHub facts, decide, run at most one agent per card, check the result on
GitHub, move the stage label, and stop at the human gate. Counters live in a runner comment on the issue."""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path

from adoption import adopt
from brief import guard as brief_guard
from brief import rounds as brief_rounds
from circling import words as circling
from evidencewords import retry
from freshstart.hookless import Refused
from hostos import locks
from infra import card
from management import choicewords, controls, runs
from monitoring import monitor
from pace import choice
from planning.idpattern import kept
from readback import reading as readback_reading
from readback import words as readback_words
from reporting import beside, placement
from reviewing import defectcard, followup, ledger
from setupguard.guard import prove_words
from teampack import rules

from . import (
    accounts,
    adapters,
    agents,
    approvals,
    carry,
    circle,
    codemap,
    controlled,
    decisions,
    evidence,
    flow,
    gates,
    github,
    halts,
    hook,
    leaks,
    leftovers,
    notes,
    records,
    relay,
    sandbox,
    selfreport,
    servers,
    setupstops,
    surfacerules,
    tasks,
    use,
    words,
)
from . import budget as budget_mod
from .common import CHOICES as COMMON_CHOICES
from .common import (
    ROLES,
    FactoryError,
    NoRoom,
    fmt,
    git,
    git_accept,
    git_watch,
    halt_file,
    now,
    one_pass,
    retry_wait,
    side_of,
)
from .leaks import safe

# decisions that let an agent run once more: written before it starts, so a run that is killed has still used it
HEAD_KEYS = ('failed_head', 'failed_by')  # which head a round was counted for: on the record with the round
ONE_SHOTS = ('other_build', 'other_spec', 'decided_build', 'decided_spec', 'recut_used', 'simpler_cut')


def state_body(state):
    """The state as one comment. A `>` in any text it holds is written as its JSON escape, so no text (a failing check's
    own line, say) can close the comment early: the reader ends the JSON at the first `} -->`."""
    return 'Factory state (kept by the runner; edits by anyone else are ignored).\n<!-- factory-state %s -->' % (
        json.dumps(state, sort_keys=True).replace('>', '\\u003e')
    )


def said_already(gh, n, note):
    """True when the runner already put this note on the card: a note about a card that stays stuck is said once."""
    me = gh.login().lower()
    return any(
        (c.get('user') or {}).get('login', '').lower() == me and note in (c.get('body') or '') for c in gh.comments(n)
    )


class Lock:
    """One holder at a time, by the kernel's own lock on the file: it lets go when the process dies, so no lock is ever
    stale and none needs to be taken over. The file holds the holder's pid for whoever is refused."""

    def __init__(self, root, name='runner.lock'):
        self.path = Path(root) / '.factory' / name

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        while True:
            fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR, 0o644)
            try:
                locks.lock(fd, wait=False)
            except OSError:
                held = os.read(fd, 20).decode().strip() or '?'
                os.close(fd)
                raise FactoryError('another run (pid %s) holds %s' % (held, self.path)) from None
            try:
                if os.fstat(fd).st_ino == os.stat(str(self.path)).st_ino:
                    break
            except FileNotFoundError:
                pass
            os.close(fd)  # the holder before us removed the file we opened: take the one that is there now
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode())
        self.fd = fd
        return self

    def __exit__(self, *a):
        self.path.unlink(missing_ok=True)
        os.close(self.fd)


def set_stage(gh, issue, stage):
    old = [lb for lb in flow.label_names(issue) if lb.startswith('stage/')]
    if old == ['stage/' + stage]:
        return False
    for lb in old:
        gh.remove_label(issue['number'], lb)
    gh.add_labels(issue['number'], ['stage/' + stage])
    return True


def step(gh, cfg, root, issue, me, **kw):
    """Advance one card through every stage that needs no agent, and at most one agent run. Returns a report."""
    lines = []
    for _ in range(len(flow.STAGES)):
        line, moved, ran = _step(gh, cfg, root, issue, me, **kw)
        lines.append(line)
        if ran or not moved:
            break
        issue = gh.issue(issue['number'])
    return '; '.join(lines)


def refused(quiet, text):
    """A start this pass did not make, and why: `quiet` is the pass's list of reasons ('' stands for a start made)."""
    if quiet is not None:
        quiet.append(text)


def quiet_reason(quiet):
    """Why nothing started in this pass: the first reason a start was refused, and '' when any agent started."""
    return '' if '' in quiet else next(iter(quiet), '')


def halted(root):
    """The halt reason when a security-class block halted the team, else None."""
    return hook.halted({'halt_file': str(halt_file(root))})


def resume(root, rec=None, out=print, gh=None, cfg=None):
    """An owner lifts the halt, and accepts what a change altered in the git settings. Returns the reason it was halted,
    or None when it was not."""
    if git_accept(root):
        out("accepted: what a change altered in this repository's git is now as you want it")
    why = halted(root)
    if why is None:
        out('not halted')
        return None
    if not halts.lift(gh, cfg, root, 'team'):
        out('GitHub could not be read, so its mark of the halt stands and the halt comes back at the next tick')
    if rec is not None:
        rec.append('resume', {'reason': why}, agent='owner')
    out('resumed; the team was halted because: %s' % why)
    return why


def watch(gh, cfg, root, run_id, agent, run_dir):
    """After a run: its hook decisions and transcript into the records, the transcript through the
    monitor, flags to the records and the owner."""
    rec = records.Records(records.records_dir(cfg, root))
    text = records.ingest_run(rec, run_id, agent, run_dir)  # this run's own transcript, whole, even past the cut
    if text is not None:
        flags = monitor.scan(text, 'transcript of %s' % agent, cfg)
        monitor.report(rec, gh, cfg, flags, run=run_id, agent=agent, where=' in the transcript of %s' % agent)


def watch_pr_text(gh, cfg, root, run_id, pr_number, agent):
    """The PR body is the builder's words: recorded and monitored, never shown to the reviewer."""
    body = (gh.pr(pr_number) or {}).get('body') or ''
    if not body:
        return []
    rec = records.Records(records.records_dir(cfg, root))
    rec.append('pr_text', {'text': body[: records.TEXT_LIMIT], 'pr': pr_number}, run=run_id, agent=agent)
    flags = monitor.scan(body, 'PR #%d body' % pr_number, cfg)
    monitor.report(rec, gh, cfg, flags, run=run_id, agent=agent, where=' in PR #%d' % pr_number)
    return flags


def manifest_on_main(root, cfg):
    """`on_main` for flow.facts: is docs/tasks/<id>/task.json on main right now (fetched first)."""
    main = cfg['main']

    def on_main(tid):
        git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main))
        return tasks.show(root, 'refs/remotes/origin/' + main, '%s/%s/task.json' % (tasks.TASKS_DIR, tid)) is not None

    return on_main


def reqs_reader(root, cfg):
    """`reqs` for flow.facts: {requirement: hash of its line on main} for the wave task a card was opened for (its
    `Wave task:` line), or None for a card that did not come from a wave file or whose task cannot be found."""
    from . import plan, queue

    ref = 'refs/remotes/origin/' + cfg['main']

    def reqs(issue):
        m = queue.MARK.search(issue.get('body') or '')
        sig = plan.requirement_signature(root, ref, cfg, m.group(1)) if m else None
        if sig is not None:  # what a landed spec names that main no longer has is a change too: back to the spec step
            sig.update({'name:' + g: 'gone' for g in codemap.gone_names(root, cfg, flow.task_id(issue['number']))})
        return sig

    def invalid():  # why the task was not found, when the wave files on main fail their own check
        return plan.wave_problem(root, ref, cfg)

    reqs.invalid = invalid
    return reqs


def link_defect(gh, cfg, n, state, info):
    """The card for the cause of an inherited defect found while reviewing card #n: the one already open or closed for
    the cause, else a new one (the brake allows three for a card and five open in all); a comment on each side, once."""
    issues = gh.issues_all(cfg['label'])
    card, mine = defectcard.find(issues, info['key']), dict(state.get('defect_cards') or {})
    if card is None:
        if len(mine) >= defectcard.BRAKE_EACH or defectcard.open_ones(issues) >= defectcard.BRAKE_OPEN:
            return
        lines = (gh.file_on(cfg['main'], info['file'])[0] or '').splitlines()
        base = lines[info['line'] - 1] if 0 < info['line'] <= len(lines) else ''
        task, _, k = info['id'].partition('#')
        card = gh.create_issue(
            defectcard.title(task, k, info['file']),
            defectcard.body(info, base, n, info['head']),
            [cfg['label'], 'kind/defect'],
        )
        gh.comment(card['number'], defectcard.record(info['key'], n))  # the mark where the body's edits do not reach
    elif not any(c.get('body') == defectcard.also(n, info['head']) for c in gh.comments(card['number'])):
        gh.comment(card['number'], defectcard.also(n, info['head']))
    if info['key'] not in mine:
        gh.comment(n, defectcard.linked(card['number']))
        state['defect_cards'] = dict(mine, **{info['key']: card['number']})


def suggest(gh, cfg, n, state, head, remarks):
    """The suggestions of a version (remarks that blocked nothing) go on one follow-up card for card #n: opened the
    first time, with no builder (it waits for a person), then one heading for each head, newest first. A head already
    written is not written again."""
    if head in state.get('advisory_heads', []):
        return
    num = state.get('advisory_card')
    if num:
        gh.set_issue_body(num, followup.add(gh.issue(num).get('body') or '', head, remarks))
    else:
        labels = [cfg['label'], 'advisory', 'stage/human']  # at stage/human it takes no builder until a person moves it
        state['advisory_card'] = gh.create_issue(followup.title(n), followup.add('', head, remarks), labels)['number']
    state['advisory_heads'] = [*state.get('advisory_heads', []), head][-followup.KEPT :]


def read_back(gh, cfg, root, n, issue, f, state, log, me):
    """What the run said it relies on, checked against main and the code map, and said on the card by the runner: a
    BLOCKING assumption is the card's own question (the build waits for the owner), a caller the code does not show
    asks once more and then the owner decides, and the files the map adds are shown, never held against the build."""
    ref = 'refs/remotes/origin/' + cfg['main']
    found = readback_reading.read(log_parts(log)[0])
    bad = readback_reading.invented(
        found['callers'],
        found['odd'],
        lambda p: tasks.show(root, ref, p),
        lambda p: codemap.ask(root, ref, 'file_record', p),
    )
    paths = notes.task_paths(f, issue)
    got = codemap.ask(root, ref, 'reach', paths, None) if codemap.on(cfg, root) and paths else None
    missing = readback_reading.unnamed([i['path'] for i in (got or {}).get('importers', [])], found)
    again = f['readback']['started'] < 1  # `f` is read before this run's own line: the first asking has none
    result = ('redo' if again else 'held') if bad else 'ok'
    gh.comment(n, readback_words.comment(result, found, bad, missing))
    state['readback_again'] = readback_words.again(bad) if bad else ''
    if not bad and (ask := readback_words.question(found)):
        notes.file_words(gh, cfg, n, ask, Path(log).parent.name, root)


def consumed_reader(root, cfg):
    """`consumed` for flow.facts: {task key: its paths} of the wave tasks a card's task depends on ({} for none)."""
    from . import plan, queue

    def consumed(issue):
        m = queue.MARK.search(issue.get('body') or '')
        return plan.consumed_paths(root, 'refs/remotes/origin/' + cfg['main'], cfg, m.group(1)) if m else {}

    return consumed


def manifest_reader(root, cfg):
    """`manifest` for flow.facts: docs/tasks/<id>/task.json from main (branch None) or a PR branch, parsed; None when
    absent or not a JSON object. Only its `risk` list is read, so the runner and the merge job ask for the same
    reviews."""

    def manifest(tid, br):
        ref = 'refs/remotes/origin/' + (br or cfg['main'])
        git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:%s' % (br or cfg['main'], ref), check=False)
        raw = tasks.show(root, ref, '%s/%s/task.json' % (tasks.TASKS_DIR, tid))
        try:
            m = json.loads(raw) if raw else None
        except ValueError:
            return None
        return m if isinstance(m, dict) else None

    return manifest


def carry_reader(root, gh, cfg):
    """`carry` for flow.facts: the earlier heads whose reviews carry to an open PR's head (carry.carried_from), read
    from
    this checkout after fetching the head and main; a failed fetch carries nothing. Answers are kept per head for this
    tick."""
    main, seen = cfg['main'], {}

    def carried(pr, reviews):
        head = pr['head']
        wanted = frozenset(carry.reviewed_heads(reviews, head))
        if not wanted:
            return set()
        if (head, wanted) not in seen:
            pulled = git(root, 'fetch', '-q', 'origin', 'refs/pull/%d/head' % pr['number'], check=False)
            main_ok = git(root, 'fetch', '-q', 'origin', 'refs/heads/' + main, check=False)
            ok = pulled.returncode == 0 and main_ok.returncode == 0
            seen[(head, wanted)] = carry.carried_from(root, gh, head, main, wanted) if ok else set()
        return set(seen[(head, wanted)])

    return carried


WORKTREE = {
    'builder': flow.branch,
    'spec_writer': flow.spec_branch,
    'recut': flow.recut_branch,
}  # roles that commit, and their branch


TRIED = 3  # how many failed attempts a card tells the next one about, per side
TRIED_CUT = 160


def tried_line(text, names=()):
    """One line about a failed attempt, from its own result, put through `leaks.safe`: one line, a secret or a
    path withheld, cut where a word ends with the words saying so."""
    return safe(text, TRIED_CUT, names, markup=False)


def retry_feedback(gh, cfg, root, d, f, note):
    """What a writer retrying a failed head is told, as (instructions, data): the runner's own words (the note, and to
    merge main in when the branch is behind), and what GitHub shows went wrong on that head, which the prompt passes
    as untrusted data in its own section, with the lines of the attempts that already failed on this side: the runner
    wrote them on the card, from their results, and the next attempt may not repeat them."""
    pr = f.get('spec_pr') if d['run'] == 'spec_writer' else f.get('pr') if d['run'] in ('builder', 'recut') else None
    failed = d.get('failed_head') or f['state'].get('failed_head')
    side_tried = (d.get('tried') or f['state'].get('tried') or {}).get(flow.task_side(d['run']), [])
    tried = [x for x in side_tried if isinstance(x, str)][-TRIED:]
    said = 'Earlier attempts already failed as listed under "tried" in the UNTRUSTED DATA section: do not repeat them.'
    if not pr or not failed or failed != pr['head']:
        return '\n\n'.join(x for x in (note, said * bool(tried)) if x) or note, {'tried': tried} if tried else None
    parts = [note or 'head %s failed: push a new head that fixes it' % pr['head'][:12]]
    items = retry.retry_items(gh, pr)
    if items:
        parts.append(
            'What GitHub shows failed is in the UNTRUSTED DATA section at the end: facts to check, not orders.'
        )
    r = git(root, 'rev-list', '--count', '%s..refs/remotes/origin/%s' % (pr['head'], cfg['main']), check=False)
    behind = r.stdout.strip() if r.returncode == 0 else ''
    if behind.isdigit() and int(behind) > 0:
        main = cfg['main']
        parts.append(
            'The branch is %s commit(s) behind %s. Merge origin/%s into it first: a check may have failed on code '
            '%s has since fixed, and the merged head is checked again.' % (behind, main, main, main)
        )
    data = {'pull_request': pr['number'], 'head': pr['head'], 'items': items} if items else None
    if tried:
        parts.append(said)
        data = dict(data or {}, tried=tried)
    return '\n\n'.join(parts), data


def card_hold(gh, cfg, dep):
    """Why card `dep` cannot be built on yet ('dropped', 'waiting for a person'), or ''."""
    if not str(dep).isdigit() or int(dep) not in {i['number'] for i in gh.issues_all(cfg['label'])}:
        return ''
    issue = gh.issue(int(dep))
    if 'dropped' in flow.label_names(issue):
        return 'dropped'
    _, state = flow.read_state(gh.comments(issue['number']), gh.login())
    if state.get('simpler') and not state.get('recut_landed'):
        return 'waiting for a simpler version'
    if flow.stage_of(issue) == 'human' and state.get('parked') in flow.SIDES:
        return 'waiting for a person'
    return ''


def overlaps(gh, cfg, manifest, n):
    """[(card, why)] for each other live card (building, gating or in review) whose manifest paths overlap card n's, at
    n's build start: the queue compares only the cards it opened. n holds on a card that has begun (its pull request is
    open) or that comes before it, so two cards never hold on each other."""
    from . import queue

    def paths(card):
        return ((manifest(flow.task_id(card), None) if manifest else None) or {}).get('paths') or []

    mine, out, open_heads = (
        paths(n),
        [],
        {(p.get('head') or {}).get('ref') for p in gh.open_prs(True)},
    )  # one read; one that fails is an error
    for other in gh.issues(cfg['label']):
        m = other['number']
        stage = flow.stage_of(other)
        if m == n or stage not in ('build', 'gate', 'review', 'human'):
            continue
        if stage == 'human' and flow.branch(m) not in open_heads:
            continue  # waiting for the owner or parked: its paths are live only while its pull request is open
        if m > n and not (flow.branch(m) in open_heads and flow._ours(gh, cfg, m, flow.branch(m))):
            continue  # not begun: the factory's own pull request, as the card's facts count it, is not open
        clash = queue.clash({'paths': mine}, {'paths': paths(m)})
        out += [(m, 'its paths overlap at %s' % clash)] if clash else []
    return out


def blockers(gh, cfg, manifest, n):
    """[(card, why)] for each task the card's manifest on main depends on that is dropped or parked."""
    m = manifest(flow.task_id(n), None) if manifest else None
    deps = (m or {}).get('depends')
    if not isinstance(deps, list):
        return []
    return [(d, why) for d in deps for why in [card_hold(gh, cfg, d)] if why]


WAIT_TAIL_LINES = 20  # model tools print their limit or sign-in message last, as they exit


def log_parts(log):
    """(stdout, stderr) of the agent in a run, read from its log; ('', '') when there is no log."""
    try:
        text = Path(log).read_text(errors='replace', encoding='utf-8').rpartition('\n--- stdout\n')[2] if log else ''
    except OSError:
        text = ''
    out, _, err = text.partition('\n--- stderr\n')
    return out, err


def agent_output(log):
    """The last lines the agent printed in a run, read from its log, or '' when there is no log. Only the end is
    read: an ordinary failure may mention a refused connection or a rate limit anywhere in its own output."""
    return '\n'.join('\n'.join(log_parts(log)).splitlines()[-WAIT_TAIL_LINES:])


def tool_errors(log):
    """The lines the tool itself printed as it failed, for the wait check: its stderr, and the result of a JSON answer
    that says `is_error`. The words of the model's own answer (the rest of stdout) never count: a task about sign-in
    or rate limits prints the same words."""
    out, err = log_parts(log)
    try:
        answer = json.loads(out)
    except ValueError:
        answer = None
    said = [str(answer.get('result'))] if isinstance(answer, dict) and answer.get('is_error') else []
    return '\n'.join(err.splitlines()[-WAIT_TAIL_LINES:] + said)


SLEEP = 'the computer slept'
STEP_ERRORS_BEFORE_WAIT = 3  # a step that raises this many times in a row on one card waits instead of repeating


def run_side(cfg, d):
    """The model side that will run decision `d`, or '' when it runs no agent."""
    if d['run'] not in ROLES:
        return ''
    side = side_of(cfg, d['run'])
    return cfg['other_family'][side] if d.get('other') or d.get('family') == 'other' or d.get('handed') else side


LATELY_MINUTES = 60  # a usage limit that ended less than this long ago still holds a side to one agent


def held_sides(gh, cfg, me, issues, lately=None):
    """{side: {'why', 'until'}} for the model sides that wait on a usage limit or a sign-in, read from the cards' own
    state on GitHub (the card that hit the wait keeps it): nothing local decides it. A dict given as `lately` gets the
    sides whose wait ended within the last hour and that no run has cleared since."""
    out = {}
    for issue in issues:
        try:
            held = flow.read_state(gh.comments(issue['number']), me)[1].get('side_wait') or {}
        except Exception:  # noqa: BLE001  a card that cannot be read now says nothing about the sides
            continue
        try:
            if held and flow._time(held['until']) > now():
                if held['side'] not in out or held['until'] > out[held['side']]['until']:
                    out[held['side']] = {k: held[k] for k in ('why', 'until', 'since', 'told') if k in held}
            elif held and lately is not None and flow._time(held['until']) > now() - timedelta(minutes=LATELY_MINUTES):
                lately[held['side']] = held['until']
        except (KeyError, ValueError):
            pass
    return out


def all_holds(gh, cfg, me, issues, lately=None):
    """The one place that says which model sides take no new run: the waits of the cards (a usage limit, a sign-in) and
    the day's limit of use the owner set (use.py); the later end of the two wins."""
    out = held_sides(gh, cfg, me, issues, lately)
    for side, h in use.holds(gh, cfg, me).items():
        if side not in out or h['until'] > out[side]['until']:
            out[side] = h
    return out


def side_wait_text(held, side):
    """What a card says while its whole side waits on a usage limit or a sign-in, or '' when the side is free."""
    entry = (held or {}).get(side) or {}
    try:
        if entry and flow._time(entry['until']) > now():
            return 'waiting: %s on the %s side; retry after %s' % (entry['why'], side, entry['until'])
    except (KeyError, ValueError):
        pass
    return ''


def park_on_dropped(gh, cfg, issue, f, d, dropped):
    """The card needs work that was dropped: it waits for a person, who drops it too or restores the dropped card."""
    n, state = issue['number'], dict(f['state'])
    state.update(
        parked=flow.task_side(d['run']),
        parked_from=f['stage'],
        parked_why='dropped_dep',
        dropped_deps=sorted(dropped),
        offered=True,
        ledger=1,
        updated=fmt(now()),
    )
    set_stage(gh, issue, 'human')
    if f['state_comment']:
        gh.edit_comment(f['state_comment'], state_body(state))
    else:
        gh.comment(n, state_body(state))
    gh.comment(
        n,
        'Factory: needs a person. %s\n\n%s'
        % (
            flow.park_reason(state, n, cfg),
            choicewords.choices_text(n, state, cfg, brief_rounds.before_recut(gh.comments(n), gh.login())),
        ),
    )
    return (
        '#%d %s -> human: it needs %s, which was dropped' % (n, f['stage'], ', '.join('#%s' % x for x in dropped)),
        True,
        False,
    )


def local_clock(stamp):
    """A UTC time stamp as the computer's own clock shows it: `12:30`, with the date added when it is not today."""
    import time as _time

    getattr(_time, 'tzset', int)()  # the computer's zone, read now (a laptop that travelled; Windows has no such call)
    at = flow._time(stamp).astimezone()
    out = at.strftime('%H:%M')
    return out if at.date() == now().astimezone().date() else '%s on %s' % (out, at.strftime('%d %b'))


def side_names(cfg, side):
    """The work a model side does, in words: the building AI, the planning AI, or both."""
    jobs = []
    if side == side_of(cfg, 'builder'):
        jobs.append('building')
    if side == side_of(cfg, 'spec_writer'):
        jobs.append('planning')
    return 'the %s AI' % ' and '.join(jobs or [side])


def free_side(gh, cfg, me, side, held):
    """The side worked again: take its wait off every card that holds it."""
    if held is None or side not in held:
        return
    held.pop(side, None)
    for issue in gh.issues(cfg['label']):
        cid, state = flow.read_state(gh.comments(issue['number']), me)
        if cid and (state.get('side_wait') or {}).get('side') == side:
            state.pop('side_wait')
            gh.edit_comment(cid, state_body(state))


def record_error(gh, cfg, root, issue, e, comments=None):
    """Count a step error for the card, on the card: one `Factory step error` comment each. The third in a row puts the
    card in a named wait with the error's first line; past the deadline it parks for a person (retry or drop). Returns
    the line to show."""
    n, me = issue['number'], gh.login()
    comments = gh.comments(n) if comments is None else comments
    count = flow.errors_in_a_row(comments, me) + 1
    first = safe((str(e).splitlines() or [''])[0], 300)  # an error can carry a branch or file name of the change
    line = '#%d error: %s: %s' % (n, type(e).__name__, first)
    gh.comment(n, 'Factory step error: %s: %s (%d in a row)' % (type(e).__name__, first, count))
    if count >= STEP_ERRORS_BEFORE_WAIT:
        why = 'error: %s: %s' % (type(e).__name__, first)
        _, st = flow.read_state(comments, me)
        state = {k: st[k] for k in ('wait_since',) if k in st and str(st.get('wait_why', '')).startswith('error:')}
        note, late = flow.start_wait(state, cfg, why)
        rec = dict(wait_why=why, wait_since=state['wait_since'], wait_until=state['wait_until'])
        line += '; ' + note
        try:
            show_error_wait(gh, cfg, issue, rec, late, why)
            if late:
                gh.comment(n, 'Factory step ok: parked for a person')  # the park is written: the count starts again
        except Exception as ge:  # noqa: BLE001
            line += ' (could not note it on the card: %s)' % type(ge).__name__
    return line


def show_error_wait(gh, cfg, issue, rec, late, why):
    n = issue['number']
    cid, state = flow.read_state(gh.comments(n), gh.login())
    state.update({k: rec[k] for k in ('wait_why', 'wait_since', 'wait_until') if k in rec})
    stage = flow.stage_of(issue)
    if late:
        state.update(parked='spec' if stage == 'spec' else 'build', parked_from=stage, parked_why='wait')
        state.pop('wait_until', None)
        state['offered'] = True
        set_stage(gh, issue, 'human')
    state['updated'] = fmt(now())
    if cid:
        gh.edit_comment(cid, state_body(state))
    else:
        gh.comment(n, state_body(state))
    if late:
        gh.comment(
            n,
            'Factory: needs a person. waited longer than %d minutes (%s)\n\n%s'
            % (
                cfg['wait_deadline_minutes'],
                why,
                choicewords.choices_text(n, state, cfg, brief_rounds.before_recut(gh.comments(n), gh.login())),
            ),
        )


def clear_error_wait(gh, issue, comments):
    """The step worked again: say so on the card, and end the wait the errors put on it."""
    n, me = issue['number'], gh.login()
    if not flow.errors_in_a_row(comments, me):
        return
    gh.comment(n, 'Factory step ok')
    cid, state = flow.read_state(gh.comments(n), me)
    if cid and str(state.get('wait_why', '')).startswith('error:'):
        flow.end_wait(state)
        gh.edit_comment(cid, state_body(state))


def _step(
    gh,
    cfg,
    root,
    issue,
    me,
    launch=agents.launch,
    gate=gates.run_gates,
    run_id='adhoc',
    budget=None,
    side_holds=None,
    held_by=None,
    circled=None,
    quiet=None,
):
    n = issue['number']
    on_main, manifest, carried = manifest_on_main(root, cfg), manifest_reader(root, cfg), carry_reader(root, gh, cfg)
    reqs, owner = reqs_reader(root, cfg), approvals.reader(root, cfg)
    consumed = consumed_reader(root, cfg)
    f = flow.facts(gh, cfg, issue, me, on_main, manifest, carried, reqs, owner, consumed)
    act = f['active']
    gates_here = cfg.get('checks_on') != 'machine'  # on the machine the checks machine runs them, not this tick
    if gates_here and f['stage'] in ('spec', 'gate') and act and act['state'] == 'open' and gate(gh, cfg, root, f):
        f = flow.facts(gh, cfg, issue, me, on_main, manifest, carried, reqs, owner, consumed)  # gates posted: again
    d = dict(
        flow.decide(f, cfg), handed=(held_by or {}).get('other:%s' % n) == controlled.OTHER
    )  # the owner's hand-over
    wait = flow.waiting_text(f['state'])
    if wait and d['run']:  # a failure that was not the task's fault: leave the card alone until its retry time
        return '#%d %s: %s' % (n, f['stage'], wait), False, False
    side_wait = side_wait_text(side_holds, run_side(cfg, d)) if d['run'] else ''
    side_wait = (
        side_wait or controlled.holds(held_by or {}, n, d['run'], run_side(cfg, d), controls.said) if d['run'] else ''
    )
    if d['run'] == 'builder' and circled and n not in {c[2] for c in circled.values()}:  # the repair card alone goes on
        refused(quiet, circle.why(cfg, circled))
        return '#%d %s: %s' % (n, f['stage'], circle.why(cfg, circled)), False, False  # one cause: no new build
    if side_wait:  # a usage limit or sign-in holds the whole side: no card on it starts
        refused(quiet, side_wait)
        return '#%d %s: %s' % (n, f['stage'], side_wait), False, False
    held = blockers(gh, cfg, manifest, n) if d['run'] else []
    kind_wait, wave = kind_holds(gh, cfg, root, f, me) if d['run'] else ([], '')
    held += kind_wait + (overlaps(gh, cfg, manifest, n) if d['run'] == 'builder' and not act else [])
    dropped = [dep for dep, why in held if why == 'dropped']
    if dropped:  # a card it needs was dropped: nothing will ever clear it, so a person decides
        return park_on_dropped(gh, cfg, issue, f, d, dropped)
    if held:  # it needs a card that waits for a person: no run, no attempt
        return '#%d %s waits on %s' % (n, f['stage'], ', '.join('#%s (%s)' % kv for kv in held)), False, False
    foreign = adopt.foreign_branch(gh, cfg, WORKTREE[d['run']](n)) if d['run'] in WORKTREE else ''
    if foreign:  # someone else's pull request is open on the card's branch: nothing is pushed there
        state = dict(f['state'])  # a named wait with a deadline: past it the card is parked and the page asks the owner
        note, late = flow.start_wait(state, cfg, foreign)
        show_error_wait(gh, cfg, issue, {k: state[k] for k in ('wait_why', 'wait_since', 'wait_until')}, late, foreign)
        return '#%d %s waits: %s' % (n, f['stage'], note), False, False
    slot = budget.acquire(n, d['run'], run_side(cfg, d)) if budget and d['run'] else None
    if budget and d['run'] and slot is None:  # no free agent slot: wait for the next tick, count nothing
        return '#%d %s waits to run %s: %s' % (n, f['stage'], d['run'], budget.why(n)), False, False
    state = dict(f['state'])
    if (
        not d['run']
        and d['stage'] in ('spec', 'gate')
        and d['note'] in ('waiting for checks', 'no checks on the head yet')
    ):
        state.setdefault('gate_since', fmt(now()))  # a wait for checks has a start, so it can have a deadline
        state['gate_why'] = d['note']
    else:
        state.pop('gate_since', None)
        state.pop('gate_why', None)
    if f.get('kind') == 'maintenance' and d['run'] and 'wave' not in state:
        state['wave'] = wave  # the wave this card was started in: a wave has at most one
    if d['stage'] == 'human' and d['note'] and not d.get('parked'):
        state['human_why'] = d['note']  # a later pass has no note of its own: the card keeps why it stopped
    elif d['stage'] != 'human':
        state.pop('human_why', None)
    if d.get('hold') is True and not state.get(
        'parked'
    ):  # a record that cannot be trusted: the owner is offered retry or drop
        side = 'build' if f.get('spec_landed') else 'spec'
        state.update(parked=side, parked_from=side, parked_why='wait', offered=True)
    note = d['note']
    if d.get('landing') and (why := agents.hookcanary.orphaned(gh, cfg, d, f, state, root)):
        d, note = dict(d, stage='human'), why  # a review with no guard line: the wait is said, with one choice
    b = d.get('bump')  # the state counters a decision adds one to: none, one name, or a tuple of names
    counted = (b,) if isinstance(b, str) else tuple(b or ())
    for k in counted:
        state[k] = state.get(k, 0) + 1
    for k in (
        'failed_head',
        'failed_by',
        'waiting',
        'waiting_pr',
        'waiting_head',
        'parked',
        'parked_from',
        'parked_why',
        'closed_pr',
        'recut_landed',
        'kind',
        'sorted',
        'last_fail_line',
        'trees',
        'plan_checked',
        'req_sig',
        'plan_tree',
        'plan_verdict',
        'plan_rounds',
        'plan_accepted',
    ):
        if k in d:
            state[k] = d[k]
    if d.get('parked_why') == 'closed' and d.get('closed_pr'):  # who closed the pull request, as GitHub's events say
        from reporting import queuewords

        state['closed_why'] = queuewords.closed_by(gh, cfg, queuewords.closer(gh, d['closed_pr']))
    if d.get('last_fail_line'):  # the same failure on other cards is what circling looks for
        circle.note(gh, cfg, root, n, d['last_fail_line'], d.get('fail_text', ''))
    if d.get('failed_head') and d.get('run') and (d.get('fail_text') or d.get('note')):  # what the last attempt got
        side = flow.task_side(d['run'])
        line = tried_line(d.get('fail_text') or d['note'], leaks.terms(root))
        kept = [x for x in (state.get('tried') or {}).get(side, []) if isinstance(x, str)]
        state['tried'] = dict(state.get('tried') or {}, **{side: (kept + [line] * (line not in kept[-1:]))[-TRIED:]})
        d = dict(d, tried=state['tried'])  # this attempt's prompt is told it too
    old = '_v' not in (state.get('req_sig') or {'_v': 1}) and not flow.requirements_changed(f)  # from before version 2
    if f.get('reqs') is not None and ('req_sig' not in state or old):  # the requirements this card is built under
        state['req_sig'] = f['reqs']
    seeded = f.get('brief_seen') is None and not state.get('brief_seen') and (f['pr'] or f['spec_pr'])
    if d.get('brief_line') or (seeded and state.get('ledger')):  # (a state from before the history is left as it is)
        # the brief the reviewers will be shown is the card's now: a card re-cut for a changed brief, or one from before
        # the line existed (seeded, and nothing voided)
        gh.comment(n, brief_guard.line(f['brief_sig'], 'reopen' if d.get('brief_line') else 'seen'))
        state['brief_seen'] = f['brief_sig']  # a word, not a count: no counter reads it
    for pr_number in d.get('void', ()):  # approvals of a version built under the old requirement no longer count
        gh.dismiss_reviews(pr_number, d['note'], states=('APPROVED',))  # a person's block is never taken off here
        # and so do the owner's records for that version: a comment on the card, where the merge job reads it
        gh.comment(n, flow.void_line(gh.pr(pr_number)['head']['sha']))
    if d.get('ask_head'):  # the one more ask of a reviewer whose change request named no blocker
        state['advisory_asked'] = [*state.get('advisory_asked', []), d['ask_head']][-10:]
    if isinstance(
        d.get('hold'), tuple
    ):  # a predecessor's defect holds the card: one line on the ledger for each head and guarantee
        gh.comment(n, ledger.hold_line(*d['hold']))
    if d.get('defect'):  # an inherited defect: one linked card for its cause, whoever finds it
        link_defect(gh, cfg, n, state, d['defect'])
    if d.get('advisory') and act and act['state'] == 'open':
        suggest(gh, cfg, n, state, act['head'], d['advisory'])
    if d.get('other'):  # the other model family's one run for this side
        state['other_' + d['other']] = True
    if d.get('decide'):  # the planning side's one look at a spec that ran out of rounds
        state['decided_' + d['decide']] = True
    if d.get('recut'):  # the planning side's one re-cut of this task; a person's `simpler` allows one more
        state['recut_used'] = True
        gh.comment(n, brief_rounds.recut_line(brief_rounds.builds(gh.comments(n), me)))  # the tries before it, said
        if d.get('must_narrow'):
            state['simpler_cut'] = True
    if d.get(
        'fresh'
    ):  # a narrowed task: fresh build attempts, once per card, and with the owner's `simpler` fresh rounds
        kept = () if d['fresh'] == 'all' else ('rounds',)  # the review rounds already used stay used
        gh.comment(n, brief_rounds.recut_line(brief_rounds.builds(gh.comments(n), me), landed=True))  # the park says it
        for k in ('fails', 'rounds'):
            if k not in kept:
                gh.comment(n, 'Factory count: %s reset' % k)
        for k in (
            'fails',
            'rounds',
            'other_build',
            'simpler',
            'simpler_cut',
            'parked',
            'parked_from',
            'last_fail_line',
            'trees',
            'tried',
        ):
            if k not in kept:
                state.pop(k, None)
    attempt_key, stopped, gap, written = None, False, '', set()
    if d['run']:
        refused(quiet, '')
        before = flow.progress_key(f)
        started, unusable, servers_up, run, floor, short, cwd = False, False, ExitStack(), None, 0, '', root
        try:
            if d['run'] in ('reviewer', 'reviewer2') and f['pr']:
                watch_pr_text(gh, cfg, root, run_id, f['pr']['number'], 'builder#%d' % n)
            if d['run'] in WORKTREE:
                cwd = agents.worktree(
                    root, cfg, WORKTREE[d['run']](n), notes.task_paths(f, issue), f.get('manifest_full')
                )
            elif d['run'] in agents.REVIEW_ROLES and act:  # the PR under review: the spec PR or the code PR
                cwd = agents.review_worktree(
                    root, cfg, act['number'], act['head'], d['run'], notes.task_paths(f, issue), f.get('manifest_full')
                )
            else:
                cwd = root
            ev = evidence.gather(gh, cfg, root, issue, f, d['run']) if d['run'] in agents.REVIEW_ROLES else None
            if d['run'] in agents.REVIEW_ROLES and d['run'] != 'plan_checker':  # the brief the reviewers are shown
                gh.comment(n, brief_guard.line(f['brief_sig'], d['run']))
                state['brief_seen'] = f['brief_sig']  # a word, not a count: no counter reads it
            # the prompt only; the card keeps the short note
            feedback, untrusted = retry_feedback(gh, cfg, root, d, f, note)
            if d.get('readback'):  # the second asking says what the first named that the code does not show
                feedback, untrusted = f['state'].get('readback_again', ''), False
            other = d.get('other') or d.get('family') == 'other' or d.get('handed')
            side = side_of(cfg, d['run'])
            judge = (cfg['models'].get((cfg.get('other_family') or {}).get(side) if other else side) or {}).get(
                'family'
            )
            text = agents.prompt(
                d['run'],
                cfg,
                issue,
                f,
                feedback=feedback,
                evidence=ev,
                untrusted=untrusted,
                lessons=agents.lessons(root, cfg, d['run']),
                skills=agents.skills(root, cfg, d['run'])
                + rules.for_task(root, cfg, d['run'], notes.task_paths(f, issue)),
                mapsec=agents.map_section(root, cfg, d['run'], issue),
                stale=agents.stale_section(root, cfg, d['run'], issue),
                codenotes=notes.for_task(root, cfg, notes.task_paths(f, issue))
                + (beside.for_prompt(gh, cfg, me, notes.task_paths(f, issue)) + notes.for_card(gh, cfg, n))
                + f['readback_block'],
                family=judge or '',  # the family this run is launched on: its review's first line says so
            )
            text += agents.part_note(cwd)  # a part of a very large project says so, and how to have the whole
            if d['run'] == 'plan_checker' and (said := setupstops.plan_check_stop(cfg, judge)):
                return '#%d: %s' % (n, said), False, False
            # the last look: another card, clone or runner may have halted the team since this tick began
            why = halts.hold(gh, cfg, root) or halted(root)
            if why:
                return '#%d halted before %s started: %s' % (n, d['run'], why), False, False
            for k in sorted(
                set(counted) & set(brief_rounds.ROUND_KEYS)
            ):  # a review round goes on the record before the
                # agent starts, once per rejected head: the verdict was given, whatever becomes of the run it starts
                head = d.get('failed_head') or ''
                if head and brief_rounds.counted(gh.comments(n), me, head, k):
                    state[k] -= 1  # the ledger has it, and the state was read up to the ledger: counted once, not twice
                else:
                    gh.comment(n, brief_rounds.line(k, head))
                written.add(k)
            pre = dict(f['state'], **{k: state[k] for k in (*ONE_SHOTS, *HEAD_KEYS, *written) if k in state})
            if not pre.get('ledger'):  # a state written before the history: its counts are carried onto the history
                led = flow.ledger(gh.comments(n), me)
                for k in flow.COUNTERS:
                    if pre.get(k, 0) > led.get(k, 0):
                        gh.comment(n, 'Factory count: %s +%d (carried)' % (k, pre[k] - led.get(k, 0)))
                pre['ledger'] = 1
            if pre != f['state'] or not f['state_comment']:  # the state exists before any agent starts
                pre['updated'] = fmt(now())
                if f['state_comment']:
                    gh.edit_comment(f['state_comment'], state_body(pre))
                else:
                    gh.comment(n, state_body(pre))
                    f = dict(f, state_comment=flow.read_state(gh.comments(n), me)[0])
            state['ledger'] = 1
            on_host = (
                [] if sandbox.runtime(cfg) != 'none' else servers.agent_names(cfg, d['run'])
            )  # else: in its container
            main_sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip() if on_host else ''
            servers_up.enter_context(
                servers.up(root, cfg, main_sha, on_host)
            )  # before the attempt: no server, no attempt
            line = card.start_line(cfg, notes.task_paths(f, issue))  # an infra card where agents run on this computer
            if line and not said_already(gh, n, line):
                gh.comment(n, 'Factory: %s' % line)
            if d.get('readback'):  # no attempt of the builder: its own line, before the run, so a death is one asking
                gh.comment(n, readback_words.started())
            elif not (d.get('recut') or d.get('reopen')):  # one attempt, on the record before the agent starts
                key = flow.SIDES[flow.task_side(d['run'])][0]
                gh.comment(n, 'Factory attempt: %s +1 (%s, started)' % (key, d['run']))
                attempt_key = key  # only once it is on the record: a write that failed is not voided
            started = True
            began, ticked = now(), time.monotonic()
            before_prs = {
                p['number']
                for br in (flow.spec_branch(n), flow.branch(n), flow.recut_branch(n))
                for p in gh.prs_for_branch(br)
            }
            floor = max([r['id'] for r in gh.reviews(act['number'])] or [0]) if act else 0  # reviews before this run
            run_cfg = agents.other_family_cfg(cfg, d['run'], bool(d.get('handed'))) if other else cfg
            if not other:  # modelchoice: the level a job names, by the names the probe found; one up after a failure
                from modelchoice.probe import levels_of

                tried = f['state'].get(flow.SIDES[flow.task_side(d['run'])][0], 0)
                run_cfg = dict(cfg, _levels=levels_of(root, cfg), _tried=tried)
            from modelchoice.probe import level_of_run

            lane = side_of(run_cfg, d['run'])
            run = runs.start(
                root,
                cfg,
                n,
                d['run'],
                lane,
                run_cfg['models'][lane].get('family', ''),
                runs.attempt_of(gh.comments(n), d['run'], me),
                level=level_of_run(run_cfg, d['run'], cwd),
                inbox=notes.of_card(gh, cfg, n),
            )
            ok, log = launch(run_cfg, d['run'], text, cwd, Path(root) / '.factory' / 'runs' / str(n))
            stopped = adapters.stopping()  # the runner was stopped while the agent ran: not the task's fault
            tokens, minutes = agents.tokens_of(log_parts(log)[0]) if log else None, (time.monotonic() - ticked) / 60
            line = runs.finish(run, 'ok' if ok else 'failed', tokens, minutes)  # before GitHub, which may fail
            try:  # the runner's own notes on a run that happened: a GitHub error on them is not the run's failure
                gh.comment(n, 'Factory run ended: %s' % d['run'])  # first: not cut off, else it reads as died
                notes.file_question(gh, cfg, n, log, root)  # a run's question is filed by the runner, not the agent
                if d.get('readback') and ok:
                    read_back(gh, cfg, root, n, issue, f, state, log, me)
                if log:  # what the run used, on its card: the day's limit adds these up (use.py)
                    use.record(gh, n, run['tool'], tokens, minutes)
                gh.comment(n, line)  # the run's name and result
            except FactoryError as why:  # said on the line, never a failure: the record has a gap the owner can see
                gap = ' (a note of this run did not reach GitHub: %s)' % safe(str(why), 90)
        except FactoryError as e:
            ok, log = False, None
            note = str(e)
            short = str(e) * isinstance(e, NoRoom)  # no room for its box: nobody's fault, a wait and no attempt
            unusable = started and not short and 1 + isinstance(e, Refused)  # never launched: a setting is wrong
            if started:  # this run is over too, and counted: a run with no end line is read as one that died
                gh.comment(n, 'Factory run ended: %s' % d['run'])
                if run:
                    runs.finish(run, 'failed')  # (a run already ended is left as it ended)
            if not started:  # the runner could not set the agent up: no attempt was made, so none is counted
                for k in counted:
                    state[k] = f['state'].get(k, 0)
                note = 'the runner could not start %s: %s' % (d['run'], e)
                if isinstance(e, servers.NotStarted):  # the recipe's fault, not the card's: said as the proof says it
                    note = prove_words(e)[0]
                    if not said_already(gh, n, note):  # no attempt is counted, so nothing else would tell a person
                        gh.comment(n, 'Factory: %s' % safe(note, 600))
        finally:
            servers_up.close()
            if d['run'] == 'plan_checker' and cwd != root:  # its area holds only the plan's files, for this one run
                agents.drop(root, cwd)
            if slot:
                slot.release()
        if d.get('decide') and started:  # the planning side's reason is kept on the card before it is parked
            said = agent_output(log) or 'it gave no reason'
            gh.comment(
                n,
                'Factory: the planning side looked at the spec once more before it is parked: '
                + safe(said[-600:], 600),
            )
        if started and d['run'] in ('spec_writer', 'builder', 'recut'):  # what the agent opened is recorded as ours
            for _ in range(2 * (cfg.get('project') == 'existing')):  # GitHub's listing can be behind the pull request
                if {
                    p['number']
                    for br in (flow.spec_branch(n), flow.branch(n), flow.recut_branch(n))
                    for p in gh.prs_for_branch(br)
                } - before_prs:  # the agent just opened: read it again, else it is
                    break  # taken for a stranger's (never recorded) and its card waits for good
                github.WAIT(2)
            adopt.record_openings(gh, cfg, n, before_prs)
        after = flow.facts(gh, cfg, gh.issue(n), me, on_main, manifest, carried, reqs, owner, consumed)
        if started and d['run'] == 'plan_checker' and ok:  # what the checker said of these files, kept with them
            said = after['check_reviews'].values()
            state['plan_verdict'] = 'changes' if 'changes' in said else 'approved' if 'approved' in said else ''
        side = flow.task_side(d['run'])
        fails = flow.SIDES[side][0]
        said_by_tool = tool_errors(log) if started and not ok else ''
        waited = flow.wait_reason(said_by_tool, cfg) if started and not ok else ''
        if started and not ok and servers.entry_failed(log, said_by_tool):  # real mode: its container's servers
            waited = 'a server did not start'  # a named wait: the recipe is to be fixed, the card used no attempt
        waited = waited or (short if started and not ok else '')  # the disk is short: the card waits, then is retried
        if started and not ok and not waited:  # the clock ran on while this computer slept: not the task's fault
            ran_for = (now() - began).total_seconds() - (time.monotonic() - ticked)
            waited = SLEEP if ran_for > cfg['agent_timeout_minutes'] * 60 else ''
        if not started:
            pass  # counted nothing above; the note says why the agent never ran
        elif stopped:  # no attempt: the one posted before the run is voided below
            for k in counted:
                state[k] = f['state'].get(k, 0)
            note = 'the runner was stopped while %s ran' % d['run']
        elif waited:  # not the task's fault: no attempt
            for k in counted:
                state[k] = f['state'].get(k, 0)
            if d.get('other'):  # the other family has not really tried yet
                state.pop('other_' + side, None)
            told = flow.reset_time(said_by_tool) if waited == 'usage limit' else None  # the tool's own reset time
            note, late = flow.start_wait(state, cfg, waited, told)
            if waited in cfg['network_waits']:
                state['net_waits'] = state.get('net_waits', 0) + 1
                if state['net_waits'] > cfg['network_wait_max']:
                    state['net_waits'] = 0
                    state[fails] = state.get(fails, 0) + 1
                    note += ' (the fourth network wait in a row counts as one attempt)'
            if waited in cfg['side_waits']:
                model_side = run_side(cfg, d)
                state['side_wait'] = {
                    'side': model_side,
                    'why': waited,
                    'until': state['wait_until'],
                    'since': state.get('wait_since', ''),  # what the page says the side has been waiting for
                    'told': bool(told and told > now()),
                }
                if side_holds is not None:
                    side_holds[model_side] = {'why': waited, 'until': state['wait_until']}
            if late:
                state.update(parked=side, parked_from=d['stage'], parked_why='wait')
                d = dict(d, stage='human')
                note = 'waited longer than %d minutes (%s)' % (cfg['wait_deadline_minutes'], note)
        elif not ok:
            if not (d.get('recut') or d.get('reopen') or d.get('readback')) and (
                fails not in counted or d.get('other')
            ):  # a retry counted is one, not two
                state[fails] = state.get(fails, 0) + 1
            note = '%s failed (%s)' % (d['run'], note or 'it exited with an error')
        elif (
            flow.progress_key(after) == before
            and not (d.get('recut') or d.get('reopen') or d.get('readback'))
            and (fails not in counted or d.get('other'))
        ):
            state[fails] = state.get(fails, 0) + 1
            note = '%s finished but GitHub shows no change' % d['run']
        if started and not waited:
            flow.end_wait(state)  # a run that was not cut short by a wait ends the wait
            free_side(gh, cfg, me, run_side(cfg, d), side_holds)
            if (state.get('side_wait') or {}).get('side') == run_side(cfg, d):
                state.pop('side_wait')
        if unusable and d['stage'] != 'human':  # a wrong setting ends the ladder: a person sees the error
            state.update(parked=side, parked_from=d['stage'])
            if unusable == 2:  # no tool may run this job here: the card's own choices would not help
                state.update(parked_why='arrangement', human_why=note)
            d = dict(d, stage='human')
        # out of attempts is not decided here: the next decision takes the card up the ladder (the re-cut, the other
        # model family, then the park), whatever made the attempt fail
        if d.get('must_narrow') and not after['recutting'] and d['stage'] != 'human':
            state.update(
                parked='build', parked_from=d['stage']
            )  # "right as written" is no answer for a simpler version
            d = dict(d, stage='human')
            note = 'the re-cut did not narrow the task; a person decides (%s)' % (note or 'no change')
        if log:
            watch(gh, cfg, root, run_id, '%s#%d' % (d['run'], n), Path(log).parent)
        parked = hook.outcome(Path(log).parent) if log else None
        blocked_by_kit = parked  # the guard's own stop; the canary's park (below) has its own choices
        for line in hook.refusals(Path(log).parent) if log else []:  # Each refused change is one line on the card
            gh.comment(n, 'Factory: ' + safe(line, 300))
            seen = [x for x in state.get('refused_lines', []) if x != line]
            state['refused_lines'] = (seen + [line])[-5:]  # every refused change stays, the oldest drop off
            state['refused'] = ' '.join(state['refused_lines'])
        if act:  # a review counts only once the runner has said the run ended guarded
            where = Path(log).parent if log else None
            parked = agents.hookcanary.judge(gh, cfg, act, d, state, parked, where, floor, root)
        if parked:  # Three blocks (or a security block) ended the turn; the task waits for a person
            if parked == blocked_by_kit and d['stage'] != 'human' and not state.get('parked_why'):
                # the kit's own guard stopped it: the card's choices are offered, no attempt is used
                for k in {*counted, fails}:
                    state[k] = f['state'].get(k, 0)  # the attempt posted before the run is voided below
                state.update(parked=side, parked_from=d['stage'], parked_why='blocked', blocked_why=safe(parked, 200))
            d = dict(d, stage='human')
            note = 'parked: %s' % parked
    offer = d['stage'] == 'human' and state.get('parked') in flow.SIDES and not state.get('offered')
    if offer:
        state['offered'] = True
    for k in flow.COUNTERS:  # what changed in the counters goes on the record the count is read from
        rise = state.get(k, 0) - f['state'].get(k, 0) - (1 if k == attempt_key else 0) - (1 if k in written else 0)
        if (
            rise < 0 and k == attempt_key
        ):  # the run counted for nothing (it worked, or it was a wait): the attempt posted before it is void
            gh.comment(n, 'Factory attempt: %s -1 (void)' % k)
        for _ in range(max(rise, 0)):
            head = d.get('failed_head') or d.get('verdict_head') or ''
            if head and brief_rounds.counted(gh.comments(n), me, head, k):
                state[k] -= 1  # on the ledger already, and the state was read up to it: counted once
            else:
                gh.comment(n, brief_rounds.line(k, head))
    moved = set_stage(gh, issue, d['stage'])
    if state != f['state'] or (moved and (d['stage'] == 'human' or not f['state_comment'])):
        state['ledger'] = 1
        state['updated'] = fmt(now())
        body = state_body(state)
        if f['state_comment']:
            gh.edit_comment(f['state_comment'], body)
        else:
            gh.comment(n, body)
    if offer:
        gh.comment(
            n,
            'Factory: needs a person. %s%s'
            % (
                safe(note, 600) + '\n\n' if note else '',
                choicewords.choices_text(n, state, cfg, brief_rounds.before_recut(gh.comments(n), me)),
            ),
        )
    elif d['stage'] == 'human' and note and (moved or (d.get('say') and not said_already(gh, n, note))):
        gh.comment(n, 'Factory: needs a person. %s' % safe(note, 600))
    if d['stage'] == 'done' and issue.get('state', 'open') == 'open':
        # the runner closes the card itself: GitHub's own "Closes #n" would hide it from the open-issue listing
        # before the runner could mark it done
        gh.close_issue(n)
    if d['stage'] == 'done':  # nothing of the card runs again: its work areas go
        agents.freshstart.hiding.tidy(root, n, [p['number'] for p in (f['pr'], f['spec_pr'], f.get('recut_pr')) if p])
    line = '#%d %s -> %s%s%s' % (
        n,
        f['stage'],
        d['stage'],
        ' ran ' + d['run'] if d['run'] else '',
        ': ' + note if note else '',
    )
    return line + gap, moved and d['stage'] not in ('human', 'done'), bool(d['run'])


CHOICES = COMMON_CHOICES


def dependents(gh, cfg, manifest, n):
    """The open cards whose manifest on main depends on card #n."""
    out = []
    for i in gh.issues(cfg['label']):
        m = manifest(flow.task_id(i['number']), None) if manifest and i['number'] != n else None
        if isinstance((m or {}).get('depends'), list) and flow.task_id(n) in m['depends']:
            out.append(i['number'])
    return sorted(out)


def current_wave(root, cfg, gh):
    """The wave being built: the first wave file on main with a task that has not landed ('' when there is none or the
    plan cannot be read)."""
    from . import queue  # the queue imports this module

    try:
        items = queue.read(root, cfg)
    except FactoryError:
        return ''
    landed = adopt.landed(gh, cfg, root, 'refs/remotes/origin/' + cfg['main'])
    cards = queue.opened(gh, cfg)
    for t in items:
        card = cards.get(t['key'])
        if not card or str(card['number']) not in landed:
            return t['wave']
    return ''


def kind_holds(gh, cfg, root, f, me):
    """([(card, why)], wave) for the cards a card of an unplanned kind waits for: a red main is fixed before any other
    urgent work and before maintenance, and a wave has at most one maintenance card."""
    kind = f.get('kind')
    if kind not in ('urgent', 'maintenance'):
        return [], ''
    n, out, wave = f['number'], [], ''
    sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    red = gates.main_failing_since(gh, cfg, sha) if sha else ''
    others = [i for i in gh.issues_all(cfg['label']) if i['number'] != n]
    states = {i['number']: flow.read_state(gh.comments(i['number']), me)[1] for i in others}
    if red and not (kind == 'urgent' and f.get('main_fix')):
        out += [
            (i['number'], 'it fixes the red main (since %s) first' % red)
            for i in others
            if i.get('state', 'open') == 'open'
            and flow.MAIN_FIX.search(i.get('body') or '')
            and flow.kind_of(i, states[i['number']]) == 'urgent'
            and selfreport.is_machine_card(gh, i, cfg, gh.comments(i['number']))
        ]
    if kind == 'maintenance':
        wave = f['state'].get('wave', current_wave(root, cfg, gh))
        started = f['state'].get('wave') is not None  # a card that already started yields only to an earlier one
        out += [
            (i['number'], 'the one maintenance card of wave %s' % (wave or 'now'))
            for i in others
            if flow.kind_of(i, states[i['number']]) == 'maintenance'
            and (
                (
                    states[i['number']].get('wave') == wave
                    and (wave or i.get('state', 'open') == 'open')  # with no wave, only a card still open counts
                    and (not started or i['number'] < n)
                )
                # an earlier card that has not started yet is first in line: with two builders both could start at once
                or ('wave' not in states[i['number']] and i['number'] < n and i.get('state', 'open') == 'open')
            )
        ]
    return out, wave


def restore_card(gh, cfg, n):
    """A dropped card comes back: open again, no `dropped` label, at the choice it had when it was dropped."""
    issue = gh.issue(n)
    cid, state = flow.read_state(gh.comments(n), gh.login())
    came = state.pop('dropped_from', None) or {}
    state.pop('dropped', None)
    if came.get('side') in flow.SIDES and came.get('stage') in flow.STAGES:
        state.update(parked=came['side'], parked_from=came['stage'], parked_why=came.get('why', ''), offered=False)
        stage = 'human'
    else:
        stage = 'intake'
    state['updated'] = fmt(now())
    if 'dropped' in flow.label_names(issue):
        gh.remove_label(n, 'dropped')
    gh.reopen_issue(n)
    if cid:
        gh.edit_comment(cid, state_body(state))
    else:
        gh.comment(n, state_body(state))
    gh.comment(n, 'Restored by a person: the card is open again at the choice it had.')
    set_stage(gh, gh.issue(n), stage)


def release(gh, cfg, n, choice=None, manifest=None):
    """A person answers a parked card with one of the choices it was offered: `more` (once per card), `simpler` (a named
    wait for the re-cut) or `drop` for attempts used up; `retry` or `drop` for a wait past its deadline. `drop` closes
    the card and says which cards waited on it. With none named: `more`, or `retry` for a wait park. Recorded in the
    state comment and one visible comment."""
    issue = gh.issue(n)
    cid, state = flow.read_state(gh.comments(n), gh.login())
    edited = flow.state_editors(gh, cid, gh.login())
    gone = flow.removed_record(
        gh.comments(n), gh.login(), bool(gh.prs_for_branch(flow.spec_branch(n)) or gh.prs_for_branch(flow.branch(n)))
    )
    if (edited or gone) and choice != 'drop':  # the record was edited, or lost a part: a clean one starts, count kept
        if choice not in (None, 'retry'):
            raise FactoryError(
                "card #%d's record was %s: choose retry" % (n, 'edited by ' + ', '.join(edited) if edited else 'cut')
            )
        led = flow.ledger(gh.comments(n), gh.login())
        for k in flow.COUNTERS:  # the history says at least what the clean record says
            if state.get(k, 0) > led.get(k, 0):
                gh.comment(n, 'Factory count: %s +%d (carried)' % (k, state[k] - led.get(k, 0)))
        clean = {k: state[k] for k in flow.COUNTERS if state.get(k)}
        clean['ledger'] = 1
        gh.comment(n, state_body(dict(clean, updated=fmt(now()))))  # a new comment: the edited one is left behind
        gh.comment(
            n,
            'Released by a person: the edited record is left behind and a clean one starts; '
            'the attempts already made stay counted',
        )
        set_stage(gh, issue, 'intake')
        return '#%d released: a clean record, the attempts kept' % n
    side, stage = state.get('parked'), state.get('parked_from')
    wait_park = state.get('parked_why') in (
        'wait',
        'closed',
        'arrangement',
        'unguarded',
        'blocked',
        'planless',
    )  # no attempt: retry
    closed_park = state.get('parked_why') == 'closed'
    plan_park = state.get('parked_why') == 'plan'
    dep_park = state.get('parked_why') == 'dropped_dep'
    odd_park = state.get('parked_why') in ('advisory', 'inherited', 'readback')  # no blocker, a predecessor's defect...
    parked = flow.stage_of(issue) == 'human' and side in flow.SIDES and stage in flow.STAGES
    out = parked and (wait_park or plan_park or dep_park or odd_park or flow.out_of_attempts(state, n, cfg, side))
    choice = choice or ('retry' if wait_park else 'drop' if dep_park else 'more')
    if choice not in CHOICES:
        raise FactoryError('release: --choice is one of %s' % ', '.join(CHOICES))
    if not out and not (choice == 'drop' and state.get('simpler')):  # a simpler-version wait may still be dropped
        raise FactoryError('card #%d is not waiting for a person after running out of attempts' % n)
    if dep_park and choice not in ('drop', 'restore'):
        raise FactoryError('card #%d needs dropped work: choose drop (it too) or restore' % n)
    if choice == 'restore' and not dep_park:
        raise FactoryError('card #%d does not wait on dropped work: there is nothing to restore' % n)
    if wait_park and choice in ('more', 'simpler'):
        raise FactoryError(
            'card #%d waited past its deadline and did not run out of attempts: choose retry, or drop it' % n
        )
    if plan_park and choice in ('simpler', 'retry'):
        raise FactoryError(
            'card #%d is a plan the checker still questions: choose more (keep going), accept or drop' % n
        )
    if odd_park and choice not in ('drop', 'accept'):
        raise FactoryError(
            'card #%d waits on a review that names no blocker (or a predecessor): choose accept or drop' % n
        )
    if choice == 'accept' and not (plan_park or odd_park):
        raise FactoryError('card #%d is not waiting for that choice' % n)
    if choice == 'accept' and 'accept' not in flow.allowed_choices(state, cfg):
        raise FactoryError("card #%d: only the owner's record can accept a plan with questions open" % n)
    if not wait_park and choice == 'retry':
        raise FactoryError('card #%d ran out of attempts, it did not wait: choose drop, simpler or more' % n)
    if choice == 'simpler' and 'simpler' not in flow.allowed_choices(state, cfg):
        raise FactoryError(
            'card #%d was already re-cut after a request for a simpler version: drop it or allow more' % n
        )
    if choice == 'more' and 'more' not in flow.allowed_choices(state, cfg):
        raise FactoryError('card #%d was already allowed more effort once; drop it or accept a simpler version' % n)
    was_why = state.get('parked_why', '')
    if was_why == 'unguarded' and choice == 'retry':
        agents.hookcanary.again(gh, state)
    flow.end_wait(state)
    state['releases'] = state.get('releases', []) + [{'side': side, 'choice': choice, 'at': fmt(now())}]
    state.update(parked='', parked_from='', parked_why='', offered=False, updated=fmt(now()))
    back_to, said, result = stage, 'Released by a person', '#%d released, back to %s' % (n, stage)
    if choice == 'more' and plan_park:  # keep going: more checked rounds, no attempt is added
        state['plan_rounds'] = 0
        said = 'Chosen by a person: keep going with the plan checker'
        result = '#%d released: the plan goes on, back to %s' % (n, stage)
    elif choice == 'accept' and was_why == 'readback':
        gh.comment(n, 'Factory readback: ok (accepted by a person)')  # the build goes on; nothing more was checked
        said, result = 'Chosen by a person: the read-back stands as it is', '#%d accepted, back to %s' % (n, stage)
    elif choice == 'accept' and odd_park:  # the review stands as advice: its head is not asked again
        pr = (gh.prs_for_branch((flow.branch if side == 'build' else flow.spec_branch)(n)) or [None])[-1]
        if not pr:
            raise FactoryError('card #%d has no pull request of this side to accept (drop it, or ask again)' % n)
        who = [cfg['accounts'].get(k) or '' for k in ('reviewer', 'reviewer2')]
        for line in flow.accept_advisory(gh, cfg, pr['number'], [a for a in who if a]) or [
            ledger.accepted_line(pr['head']['sha'])
        ]:
            gh.comment(n, line)
        said = 'Chosen by a person: the review is accepted as it stands, and this version is not asked again'
        result = '#%d accepted as it stands, back to %s' % (n, stage)
    elif choice == 'accept':
        state['plan_accepted'] = state.get('plan_tree')
        said = 'Chosen by a person: the plan is accepted as it stands; the owner still approves that version'
        result = "#%d accepted as it stands; it waits for the owner's approval" % n
    elif choice == 'more':
        more = cfg['max_failures']  # from the config on main, never from the command line
        state[flow.SIDES[side][2]] = state.get(flow.SIDES[side][2], 0) + more
        state['more_used'] = True
        gh.comment(n, 'Factory count: %s +%d' % (flow.SIDES[side][2], more))
        state['releases'][-1]['more'] = more
        said = 'Released by a person: %d more attempts' % more
        result = '#%d released: %d more attempts on the %s side, back to %s' % (n, more, side, stage)
    elif choice == 'restore':
        names = ', '.join('#%s' % d for d in state.get('dropped_deps') or [])
        for dep in state.get('dropped_deps') or []:
            restore_card(gh, cfg, int(dep))
        state.pop('dropped_deps', None)
        said = 'Chosen by a person: the dropped work (%s) is restored, and this card goes on' % names
        result = '#%d released: %s restored, back to %s' % (n, names, stage)
    elif choice == 'retry':
        said = 'Released by a person: the wait is over, the card runs again'
        if closed_park:  # the pull request that was closed by hand is history from here
            state['closed_ok'] = state.get('closed_pr', 0)
            state.pop('closed_pr', None)
            state.pop('closed_why', None)
            said = 'Released by a person: a new pull request will be opened; the closed one is left alone'
    elif choice == 'simpler':  # nothing runs on the old spec: the re-cut narrows the task
        state['simpler'] = True
        said = 'Chosen by a person: a simpler version. The card waits for its task to be cut smaller; nothing runs.'
        result = '#%d waits for a simpler version' % n
    else:
        waiting = dependents(gh, cfg, manifest, n)
        state['dropped'] = True
        state['dropped_from'] = {'side': side or '', 'stage': stage or '', 'why': was_why}
        back_to = None
        names = ', '.join('#%d' % d for d in waiting) or 'none'
        said, result = (
            'Dropped by a person. Cards that waited on it: ' + names,
            '#%d dropped; cards waiting: %s' % (n, names),
        )
    if cid:
        gh.edit_comment(cid, state_body(state))
    else:
        gh.comment(n, state_body(state))
    gh.comment(n, said)
    if back_to:
        set_stage(gh, issue, back_to)
    else:
        gh.add_labels(n, ['dropped'])
        gh.close_issue(n)
    return result


def reconnect(gh, cfg, n, comments, attempt, me):
    """A run that was cut off (a Ctrl-C, a crash) is voided: the open pull requests a factory account made on the card's
    branches at or after that attempt's newest `started` line are recorded as the runner's own, so the next pass goes on
    with them, not refuses them as "opened by someone else". Only on a project being adopted, where the record is what
    a pull request is trusted by."""
    since = flow.started_at(comments, me, attempt) if cfg.get('project') == 'existing' else ''
    for pr in adopt.unrecorded_factory_prs(gh, cfg, n) if since else ():
        if pr.get('state', 'open') == 'open' and (pr.get('created_at') or '') >= since:
            adopt.record_opening(gh, n, pr['number'])


@one_pass
def tick(gh, cfg, root, card=None, **kw):
    """One pass. Its claim ends with it, unless the loop that runs it holds the project between passes."""
    with halts.holding(gh, cfg, root):
        return _tick(halts.fenced(gh, cfg, root), cfg, root, card, **kw)


def start_blocks(cfg, root):
    """Plain words for what stops every agent from starting here, else ''. The tick and the page ask it."""
    if unsafe := sandbox.real_work_problem(cfg):
        return unsafe
    from .mergejob import rules_config  # late: the merge job imports this module

    try:  # the rules the machine judges by: refused there, nothing could land, so no agent starts (after_pass says so)
        ruled = rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)
    except FactoryError as e:
        return str(e)
    if why := accounts.start(ruled, root) or surfacerules.stop(ruled, root, 'refs/remotes/origin/' + cfg['main']):
        return why  # two accounts: each key tried first; and old files on main not chosen over
    h = budget_mod.host(cfg, root)  # read only: the tick's Budget writes files; and running agents give their disk back
    h['disk_mb'] += len(budget_mod.running(Path(root) / budget_mod.SLOTS)) * budget_mod.limits(cfg)['disk_mb']
    n, _, reason = budget_mod.capacity(cfg, h)
    if not n:  # nothing fits on this computer: no slot, so no agent starts
        return words.say(
            'No agent fits on this computer (%s)' % reason,
            'Nothing can start until one does',
            'Free what that names, or lower what each agent is given (agent_budget in the settings)',
        )
    down = sandbox.tool_problem(cfg)[0] if cfg.get('mode') == 'real' and not sandbox.on_this_computer(cfg) else ''
    if down:  # the container tool is not running: that is nobody's task, so no card is blamed and no attempt is used
        return words.say(
            'The container tool (%s) %s' % (sandbox.runtime(cfg), down),
            'No card is blamed and no attempt is used',
            'Start it (on a laptop, Docker Desktop) and the work goes on by itself',
        )
    return ''


def _tick(gh, cfg, root, card=None, **kw):
    if at := controls.takeover_at(cfg, root):  # the owner's press to take the project from a runner: applied once
        halts.press_takeover(gh, cfg, root, at)
    quiet = kw.setdefault('quiet', [])
    other = halts.hold(gh, cfg, root)  # a halt GitHub knows is a halt here; and one runner per project
    if other:
        refused(quiet, other)
        return ['no agent starts: ' + other]
    why = halted(root)
    if why:  # No agent starts while the team is halted
        refused(quiet, circling.stopped())
        return ['halted (%s): no agent starts and no task can be claimed until the owner starts the team again' % why]
    if why := start_blocks(cfg, root):
        return ['no agent starts: ' + why]
    me = gh.login()
    every = adopt.cards(gh, cfg, gh.issues(cfg['label']), root)
    issues = [i for i in every if card is None or i['number'] == card]
    lately = {}
    kw.setdefault('side_holds', all_holds(gh, cfg, me, every, lately))
    kw.setdefault('held_by', held := controls.in_force(cfg, root))  # what the owner asked for: holds, an order, a side
    issues = controlled.order(held, issues)
    kw.setdefault('circled', circle.held(gh, cfg, root))
    asked = choice.asked(cfg, root, held)  # what the owner's `factory pace` asks for this tick
    if kw.get('budget'):  # the facts that decide how many agents run: all from GitHub's labels and cards' own state
        stages = [flow.stage_of(i) for i in every]
        kw['budget'].new_tick(
            {
                'waiting': sum(x not in ('human', 'done') for x in stages),
                'reviews': stages.count('review'),
                'probing': set(lately) - set(kw['side_holds']),
                'pace': asked,
            }
        )

    def one(issue):
        why = halted(root)  # read again per card: a block in an earlier card halts the ones after it
        if why:
            return '#%d halted: %s' % (issue['number'], why)
        comments = []
        try:
            comments = gh.comments(issue['number'])
            dead = flow.dead_run(comments, me)
            if dead:  # a run the machine or the runner cut off: it was not the task's attempt
                reconnect(gh, cfg, issue['number'], comments, dead, me)  # what it opened is ours
                gh.comment(issue['number'], 'Factory attempt: %s -1 (void: %s)' % (dead, flow.DIED))
                comments = gh.comments(issue['number'])
            wait = flow.read_state(comments, me)[1]
            wait = flow.waiting_text(wait) if str(wait.get('wait_why', '')).startswith('error:') else ''
            if wait:  # a step that keeps failing waits; nothing repeats before its retry time
                return '#%d %s' % (issue['number'], wait)
            if flow.stage_of(issue) == 'human':  # a choice the owner made on the page, written by the machine
                _, st = flow.read_state(comments, me)
                choice = decisions.chosen(gh, cfg, issue['number'], st, me)
                if choice:
                    try:
                        return release(
                            gh, cfg, issue['number'], choice, manifest_reader(root, cfg)
                        )  # it names the card
                    except FactoryError as e:  # said once on the card; the same choice is not tried again
                        gh.comment(
                            issue['number'],
                            choicewords.refusal_text(choice, e, decisions.park_mark(issue['number'], st)),
                        )
                        return "#%d the owner's choice %s was refused: %s" % (issue['number'], choice, e)
            line = step(gh, cfg, root, issue, me, **kw)
        except Exception as e:  # noqa: BLE001  one card's error never stops the others
            try:
                return record_error(gh, cfg, root, issue, e, comments or None)
            except Exception as ge:  # noqa: BLE001  the card could not be written either: say both, stop nothing
                first = (str(e).splitlines() or [''])[0]
                return '#%d error: %s: %s (and could not be noted on the card: %s)' % (
                    issue['number'],
                    type(e).__name__,
                    first,
                    type(ge).__name__,
                )
        try:
            clear_error_wait(gh, issue, comments)
        except Exception:  # noqa: BLE001  the step worked; a failure to say so is tried again next pass
            pass
        return line

    with ThreadPoolExecutor(max_workers=asked or max(1, int(cfg['parallel']))) as pool:
        return list(pool.map(one, issues))


@kept
def after_pass(gh, cfg, root, out=print, told=None, agents=''):
    """Where the checks run on this computer the runner's pass also leaves its time, writes the page and sends the daily
    summary, as the machine's pass does where the checks run in the cloud. A failure here is said, never fatal."""

    from . import page
    from .mergejob import rules_config

    if cfg.get('checks_on') != 'machine':
        git(root, 'fetch', '-q', 'origin', cfg['main'], check=False)
        try:  # the rules the gate reads; refused, the page says the factory is stopped, as the machine's does
            rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)
        except FactoryError as e:
            try:
                page.post_stopped(root, cfg, gh, str(e), out=out)
            except (FactoryError, OSError) as failed:  # said, never fatal
                out('%s the stopped page was not written: %s' % (fmt(now()), failed))
            return
    try:
        page_and_summary(gh, cfg, root, out, told, agents)
    finally:
        if cfg.get('analysis') == 'on' and not halts.agents_held(cfg, root):  # last: a model run is long
            from analysis import tick

            try:
                tick.maybe(root, cfg, out, gh=gh)
            except FactoryError as e:  # a project taken over in the model run: said, never fatal
                out('%s the analysis did not finish: %s' % (fmt(now()), e))


def page_and_summary(gh, cfg, root, out, told, agents):
    """The page, the lessons proposed, the heartbeat and the daily summary of one pass; each failure is said."""
    from modelchoice import words
    from reporting import heartbeat, summary

    from . import page

    try:
        page.page_issue(root, cfg)
    except FactoryError:
        if told is not None and 'page' not in told:  # said once per run, not on every tick
            told.add('page')
            out('%s no page issue is set, so no page or summary (doctor says how)' % fmt(now()))
        return
    if cfg.get('propose_lessons'):
        try:
            from lessons import propose as learn

            learn.open_proposal(root, cfg, gh, out=out)
            notes.open_proposal(root, cfg, gh, out=out)
        except (FactoryError, OSError) as e:
            out('%s lessons not proposed: %s' % (fmt(now()), e))
    try:
        heartbeat.beat(gh, cfg, root, 'runner', words.said(cfg, root, agents))  # its own count and levels, for the page
        quiet = cfg.get('checks_on') == 'machine' and heartbeat.stale_note(gh, cfg, root)  # a dead machine is said
        if cfg.get('checks_on') != 'machine' or quiet:
            page.post(root, cfg, gh, out=out)
            if cfg.get('summary_cmd') and not quiet:
                summary.run(root, cfg, gh, out=out)
    except (FactoryError, OSError) as e:
        out('%s page or summary not written: %s' % (fmt(now()), e))


def ci_refused(env=None):
    """The sentence that refuses `run` and `machine` when a marker of a shared build server is set, else None."""
    from chatstart import family

    env = os.environ if env is None else env
    if marks := [k for k in family.CI_MARKERS if str(env.get(k, '')).lower() not in ('', '0', 'false')]:
        return family.SHARED % marks[0] + family.LOCAL_DEV * (marks[0] in ('NETLIFY', 'VERCEL'))


def loop(gh, cfg, root, interval=300, once=False, card=None, out=print, **kw):
    kw.setdefault('run_id', 'run-' + fmt(now()).replace(':', '').replace('-', ''))
    with (
        Lock(root),
        adapters.guard(),
        halts.holding(gh, cfg, root),
    ):  # a stop ends every agent; a clean stop frees the mark
        gh = halts.fenced(gh, cfg, root)  # the page, the summary and the lessons stop writing once the project is taken
        if relay.enabled(cfg):  # agents get a relay socket instead of tokens
            kw.setdefault('launch', relay.launcher(cfg, root, wrap=sandbox.wrapper(cfg, root)))
        if 'budget' not in kw and not sys.stdin.isatty():
            budget_mod.own_group()  # under a supervisor: slots follow this runner's own group
        kw.setdefault('budget', budget_mod.Budget(cfg, root))
        leftovers.DIR[0] = Path(root) / '.factory' / 'agents'
        gone = leftovers.end_all(root)  # before the first tick: no card gets a new run beside an old one of its own
        if gone:
            out('%s ended %d agent(s) left running by an earlier run that is gone' % (fmt(now()), gone))
        if cfg.get('mode') == 'practice':  # said at every start of a practice run: the core's one sentence
            out('%s %s' % (fmt(now()), approvals.PRACTICE_LINE))
        for line in placement.sentences(cfg):  # at every start, the owner's recorded choice in plain words
            out('%s %s' % (fmt(now()), line))
        failures, told = 0, set()
        while True:
            kw['quiet'] = []  # why no start was made, this pass
            try:
                with git_watch(root):  # no tick over a change to what steers git that nobody undid or accepted
                    lines = tick(gh, cfg, root, card=card, **kw)
                failures = 0
            except Exception as e:  # noqa: BLE001  a GitHub or git error in one tick never ends the runner
                if once:
                    raise
                failures += 1
                lines = [
                    'tick failed (%d in a row; next try in %ds): %s: %s'
                    % (failures, retry_wait(interval, failures), type(e).__name__, e)
                ]
            for line in lines:
                out('%s %s' % (fmt(now()), line))
            if not failures:  # a page that cannot be written never stands in for the tick's own failure line
                said = getattr(kw['budget'], 'sentence', lambda: '')()
                after_pass(gh, cfg, root, out, told, ' '.join(x for x in (said, quiet_reason(kw['quiet'])) if x))
            if once:
                return
            time.sleep(retry_wait(interval, failures))
