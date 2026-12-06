"""The card flow: intake -> spec -> build -> gate -> review -> human -> done, on the merge job's task scheme.

Card #n is task `n`. The spec stage is a pull request on `task/<n>.s` (body `Task: <n>.s`) that lands
`docs/tasks/<n>/task.json`, its contract and failing acceptance tests; it is done once that manifest is on main.
The build stage is a pull request on `task/<n>` (body `Task: <n>` and `Part of #<n>`, never `Closes`, which would
close the card on merge and hide it from the runner). Both are the PRs the merge job grades and lands; in
`merge_mode: person` a person merges them instead.

`facts` reads everything from GitHub (and, through `on_main`, whether the manifest is on main): the issue, its
comments, both PRs, the checks and the reviews of the active PR's exact head. `decide` is pure: given the facts it
returns the next stage and, when work is needed, the role to run. Nothing an agent says about itself counts; only
what GitHub and main show does.
"""

import json
import re
from datetime import datetime, timedelta, timezone

from brief import guard as brief_guard
from brief import rounds as brief_rounds
from brief import signature as brief_signature
from brief import text as brief_text
from circling import words as circling
from planning.landing import delivered, pick_pr
from readback import words as readback_words
from reviewing import blockers, defectcard, followup
from reviewing import ledger as seen_ledger

from . import leaks, selfreport
from .common import (  # noqa: F401  (STAGES is re-exported for the runner)
    AGENT_ACCOUNTS,
    ROLES,
    STAGES,
    FactoryError,
    agent_logins,
    fmt,
    made_by,
    maker,
    makers,
    now,
    side_of,
)
from .tasks import TASKS_DIR

STATE_RE = re.compile(r'<!-- factory-state (\{.*?\}) -->', re.S)
TRUST_RE = re.compile(r'FACTORY TRUST\b')  # used with match: the first line only
TASK_LINE = re.compile(r'^Task:[ \t]*(\S+)[ \t]*$', re.M)  # the merge job's rule (tasks.TASK_LINE)
REQUIRED_SECTIONS = ('Goal', 'Acceptance')


def task_id(n):
    """The task id of card #n: one scheme for the runner, the store and the merge job."""
    return str(n)


def spec_task(n):
    return task_id(n) + '.s'


def card_item_for(n, on_spec):
    """The one name of the card's thing the owner decides: the merge job reads the task id of the pull request in
    front of it, which is `<n>.s` for the spec pull request and `<n>` for the build."""
    from . import approvals

    return approvals.item('card', spec_task(n) if on_spec else task_id(n))


def recut_task(n):
    """The id of a re-cut of card #n's task: it replaces the manifest of a task whose build has not landed."""
    return task_id(n) + '.r'


def recut_branch(n):
    return 'task/' + recut_task(n)


def plan_task(n):
    """The id of the plan pull request that card #n tracks: a plan is a pull request of its own kind."""
    return task_id(n) + '.p'


def plan_branch(n):
    return 'task/' + plan_task(n)


def lessons_task(n):
    return task_id(n) + '.l'


def lessons_branch(n):
    return 'task/' + lessons_task(n)


LESSONS_BRANCH_RE = re.compile(r'task/[^/]+\.l')
PLAN_LABEL = 'plan'  # the card of a plan pull request carries it beside the factory's own label
RECUT_ASIS = re.compile(r'^RECUT: right as written - (\S.*)$')


def branch(n):
    """The build PR's branch, bound to its task as the merge job requires."""
    return 'task/' + task_id(n)


# the branches the factory creates: task branches (builds, specs, re-cuts), plan and lessons branches, and the one
# set-up and the cut-over open (`factory/setup`, and `-2`, `-3` once earlier ones merged). Anything else is someone's
# own: the machine, the runner and the hook leave it alone
FACTORY_BRANCH = re.compile(r'^(?:(?:task|plan|lessons)/[A-Za-z0-9][A-Za-z0-9._-]*|factory/setup(?:-[0-9]+)?)$')


def is_factory_branch(ref):
    return bool(FACTORY_BRANCH.match(ref or ''))


def is_settings_branch(ref):
    return (ref or '').startswith('factory/setup') and is_factory_branch(ref)


def spec_branch(n):
    return 'task/' + spec_task(n)


def sections(body):
    """The card's sections, a heading inside a code fence starting none (`scripts/brief/`)."""
    return brief_text.sections(body)


def card_problems(issue, replies=''):
    text = (issue.get('body') or '') + ('\n' + replies if replies else '')
    s = sections(text)
    out = ['the card has no "## %s" section (or it is empty)' % k for k in REQUIRED_SECTIONS if not s.get(k.lower())]
    if brief_text.open_fence(text):  # what follows a fence never closed is fenced: say why a section may be missing
        out.append(
            'the card has an open code block (a fence that is never closed): nothing after it is read as a section'
        )
    stages = [lb for lb in label_names(issue) if lb.startswith('stage/')]
    if len(stages) > 1:
        out.append('the card has more than one stage label: %s' % ', '.join(stages))
    return out


def label_names(issue):
    return [lb['name'] if isinstance(lb, dict) else lb for lb in issue.get('labels', [])]


def stage_of(issue):
    st = [lb[6:] for lb in label_names(issue) if lb.startswith('stage/') and lb[6:] in STAGES]
    return st[0] if len(st) == 1 else 'intake'


COUNTERS = ('fails', 'rounds', 'more', 'spec_fails', 'spec_rounds', 'spec_more')
# the history of the counters: one comment per change, by the runner's own account. `Factory attempt:` is posted
# before an agent starts, so a run killed mid-way is still one; the number in the state comment is never trusted
LEDGER = re.compile(r'^Factory (?:attempt|count): (\*|%s) (reset|[+-]\d+)' % '|'.join(COUNTERS))


def ledger(comments, runner_login):
    """The counters as the runner's own history says: the sum of its `attempt` and `count` comments since the last
    `reset`. Comments by anyone else are not read."""
    out = {}
    for c in comments:
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        m = LEDGER.match((c.get('body') or '').strip())
        if not m:
            continue
        key, what = m.groups()
        if what == 'reset':
            out = {} if key == '*' else {k: v for k, v in out.items() if k != key}
        elif key != '*':
            out[key] = out.get(key, 0) + int(what)
    return out


DIED = 'the run died with the runner or the computer'
DIED_KEPT = 2  # runs given back one after another; the next is kept, so a task that takes the machine down is counted


def dead_run(comments, runner_login):
    """The counter of an attempt whose run was cut off by the machine or the runner, or '': the runner's own last
    `started` attempt line has no `Factory run ended` line after it. Only the runner's account is read, and an attempt
    from before this line existed (no `started`) is never taken back. Given back at most DIED_KEPT times in a row."""
    open_, died = '', 0
    for c in comments:
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        b = (c.get('body') or '').strip()
        m, void = (
            re.match(r'Factory attempt: (\w+) ([+-])1 \(.*\bstarted\)', b),
            re.match(r'Factory attempt: (\w+) -1 \(void', b),
        )
        if m:
            open_ = m.group(1) if m.group(2) == '+' else ''
        elif b.startswith('Factory run ended'):
            open_, died = '', 0
        elif void and (void.group(1) == open_ or DIED in b):  # this attempt was given back already, by whatever means
            open_, died = '', died + (DIED in b)
    return open_ if died < DIED_KEPT else ''


def started_at(comments, runner_login, attempt):
    """When the runner's newest `started` line for attempt `attempt` was written, or ''."""
    for c in reversed(comments):
        body = (c.get('body') or '').strip()
        if (c.get('user') or {}).get('login', '').lower() == runner_login.lower() and re.match(
            r'Factory attempt: %s \+1 \(.*\bstarted\)' % re.escape(attempt), body
        ):
            return c.get('created_at') or ''
    return ''


def read_state(comments, runner_login):
    """The runner's own state comment (fails, rounds...). A comment by anyone else is ignored. Its counters are never
    below what the runner's history says (`ledger`): editing the number in the comment changes nothing."""
    cid, state = None, {}
    for c in reversed(comments):
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        m = STATE_RE.search(c.get('body') or '')
        if m:
            cid = c['id']
            try:
                state = json.loads(m.group(1))
            except ValueError:
                state = {}
            break
    for k, v in ledger(comments, runner_login).items():
        if v > state.get(k, 0):
            state[k] = v
    return cid, state


STEP_ERROR = re.compile(r'^Factory step (error|ok)\b')


def errors_in_a_row(comments, runner_login):
    """How many step errors the runner's own history shows since its last `Factory step ok` (kept on the card, so
    deleting every local file changes nothing)."""
    n = 0
    for c in comments:
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        m = STEP_ERROR.match((c.get('body') or '').strip())
        if m:
            n = n + 1 if m.group(1) == 'error' else 0
    return n


def removed_record(comments, runner_login, has_work, past_intake=False):
    """What is missing from the card's record, as words, or []: a state comment whose `ledger` count is above what the
    runner's own history comments say, no state comment on a card with attempts, or a branch or pull request the
    runner spoke on that is gone. The larger count is kept; a card the runner never touched has nothing to lose."""
    cid, state = None, {}
    for c in reversed(comments):
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        m = STATE_RE.search(c.get('body') or '')
        if m:
            cid = c['id']
            try:
                state = json.loads(m.group(1))
            except ValueError:
                state = {}
            break
    led = ledger(comments, runner_login)
    if cid is None:
        said = any(  # the runner spoke on this card before: its state comment was deleted
            (c.get('user') or {}).get('login', '').lower() == runner_login.lower()
            and 'Factory' in (c.get('body') or '')
            and '<!-- factory-opened ' not in (c.get('body') or '')  # the note that opens a card's pull request
            for c in comments
        )
        # the history is there and the state is not (the state is written before the first attempt), or a branch or
        # pull request is, or the label says the runner took the card past intake
        return ['the state comment'] if (led or past_intake or (has_work and said)) else []
    gone = ['the brief line'] * bool(state.get('brief_seen') and brief_guard.seen(comments, runner_login) is None)
    if not state.get('ledger'):
        return gone  # written before the history existed: carried over on its next write
    return (['the attempt comments (%s)' % k for k in COUNTERS if state.get(k, 0) > led.get(k, 0)] + gone)[:1]


def state_editors(gh, cid, runner_login):
    """The accounts other than the runner that edited the state comment (GitHub's edit history); '' for an editor
    that cannot be named. A gh without the question reads as none."""
    if not cid or not hasattr(gh, 'comment_editors'):
        return []
    return sorted({(e or '') for e in gh.comment_editors(cid) if (e or '').lower() != runner_login.lower()})


RUNNER_CONTEXTS = ('factory/scan', 'factory/test')
# the merge job's approval and merge reports: they wait on the reviews the runner itself asks for, so counting them
# as checks would stop the runner from ever starting the reviewer (its grade, factory/grader, does count)
MERGE_JOB_WAITS = ('factory/review', 'factory/merge')
UNSTABLE = 'factory/unstable'  # the merge job: a grade failed once and passed on the second run
GRADER = 'factory/grader'  # the merge job's grade: a required check in job mode, counted from the merger account
OBSERVE = 'factory/observe'  # adoption: observe: the merge job's result beside the project's checks, in its place
# a refusal of the PR's metadata (its Task: line, its branch): the runner checks those itself and a fixed body needs
# no new commit, so this grader failure is not counted as a failed head
GRADE_META = 'PR metadata: '
# what the merge job's factory/review description says is missing, one '<label>: <rule>' part per label
# (mergejob.missing_approvals builds them from these)
NEEDS_ONE, NEEDS_TWO, NEEDS_OWNER = 'one reviewer', 'two reviewer accounts, or a reviewer and an owner', 'an owner'
NEED_CODE = re.compile(r'^need=([a-z,]*)(?: |$)')  # the machine-readable start of that description: never truncated
_KINDS = ((NEEDS_ONE, 'one'), (NEEDS_TWO, 'two'), (NEEDS_OWNER, 'owner'))


def need_code(missing):
    """'need=one,two' for the merge job's missing approvals (mergejob.missing_approvals), so the runner reads the
    requirement from the first characters of a status description that GitHub cuts at 140."""
    kinds = {k for part in missing for text, k in _KINDS if part.endswith(': ' + text)}
    return 'need=' + ','.join(sorted(kinds))


def asked_by_job(f):
    """The kinds of approval ('one', 'two', 'owner') the merge job's factory/review report says are missing."""
    m = NEED_CODE.match((f.get('job_review') or ('', ''))[1])
    return set(filter(None, m.group(1).split(','))) if m else set()


def own_checks(cfg):
    """Every check the factory requires on main's protection: the gates, the owner's `required_checks`, and in job mode
    the merge job's grade and review, and the project's own (`project_required_checks`: what its protection required
    before the kit). The cut-over treats any other required check as an old one."""
    job = [GRADER, 'factory/review'] if cfg.get('merge_mode') == 'job' else []
    mine = list(cfg.get('required_checks') or []) + list(cfg.get('project_required_checks') or [])
    return list(dict.fromkeys(gate_names(cfg, True) + mine + job))


def gate_names(cfg, own=False):
    """Checks always required on a head: the runner's scan and test gates (the test gate also runs the tasks'
    `accept` commands, so it is required even without `test_cmd`), and in job mode the merge job's grade, so a
    merge-job refusal stops the card instead of being waited on. While the project is only observed the machine grades
    a task's change under its own name (`own` is the factory's own plan, graded as ever)."""
    observing = cfg.get('adoption') == 'observe' and not own
    return list(RUNNER_CONTEXTS) + ([OBSERVE if observing else GRADER] if cfg.get('merge_mode') == 'job' else [])


def gate_login(cfg, runner_login):
    """The account whose `factory/scan` and `factory/test` count: the runner's, or with `checks_on: machine` the
    checks machine's (the merge account), so nothing the runner, a builder or a reviewer posts can stand in."""
    return (maker(cfg) if cfg.get('checks_on') == 'machine' else runner_login) or '-'


def ci_accounts(cfg):
    """Accounts whose commit statuses count besides the runner: `status_creators`, and the merger in job mode."""
    out = list(cfg.get('status_creators') or ())
    if cfg.get('merge_mode') == 'job' and (cfg['accounts'].get('merger') or ''):
        out.append(cfg['accounts']['merger'])
    return out


RANK = {'success': 0, 'pending': 1, 'failure': 2}


RUN_GREEN = ('success', 'neutral', 'skipped')
RUN_RED = ('failure', 'timed_out', 'startup_failure')  # any other conclusion (cancelled, none, unknown) is no result


def superseded(workflow_runs):
    """(check suites of replaced Actions runs, the current runs). Each workflow's current run on a commit is its newest
    (created_at, id, attempt); a run it replaced no longer decides, so its jobs are not shown as red or green. A
    re-run is a new attempt in the same suite, so a current run's suite is never a replaced one."""
    current = {}
    for w in workflow_runs or []:
        key = w.get('workflow_id') or w.get('path') or w.get('name')
        rank = (w.get('created_at') or '', w.get('id') or 0, w.get('run_attempt') or 0)
        if key not in current or rank > current[key][0]:
            current[key] = (rank, w)
    keep = {id(w) for _, w in current.values()}
    live = {w.get('check_suite_id') for _, w in current.values()}
    old = {w.get('check_suite_id') for w in workflow_runs or [] if id(w) not in keep and w.get('check_suite_id')}
    return old - live, [w for _, w in current.values()]


def earlier_attempt(job, run):
    """True when check run `job` is a non-green one from an earlier attempt of the re-run `run` (it started before this
    attempt did). A green one is kept ("Re-run failed jobs" leaves the passed ones on attempt 1); a re-run job has a
    newer run of its name, and the newest per name wins. Without both start times it is kept: a red job is never
    dropped on a guess."""
    if job.get('status') == 'completed' and job.get('conclusion') in RUN_GREEN:
        return False
    started, begun = job.get('started_at'), run.get('run_started_at')
    return (run.get('run_attempt') or 1) > 1 and bool(started) and bool(begun) and started < begun


def run_state(run, jobs_shown):
    """A current Actions run's own outcome: pending while it runs; red when it failed or timed out; green only when it
    finished green AND some of its jobs show (no job evidence is never green); anything else is no result."""
    if run.get('status') != 'completed':
        return 'pending'
    if run.get('conclusion') in RUN_RED:
        return 'failure'
    return 'success' if run.get('conclusion') in RUN_GREEN and jobs_shown else 'pending'


def checks_state(runs, statuses, required, runner=None, ci=(), gates=(), workflow_runs=None):
    """'pass' | 'fail' | 'pending' | 'none' for a head commit, from check runs and commit statuses. Anyone with write
    access can post a status under any name, so:
    - `factory/scan` and `factory/test` count only from the `runner` login; other statuses only from the runner or
    a
      `ci` login; every other creator is ignored;
    - each source counts with its newest result for a name, and the worst source wins, so one green cannot hide a
    failure;
    - `gates` are always required, `required` checks too; the merge job's `factory/review` and `factory/merge` are
    not checks;
    - a cancelled check run is pending, never red; runs a newer run of the same workflow replaced, and jobs of an
    earlier
      attempt of a re-run, are skipped; each current run also counts under its workflow's name with its own outcome
      (`run_state`, from `workflow_runs`; None keeps the plain newest-per-name reading)."""
    runner = (runner or '').lower()
    ci = {c.lower() for c in ci if c}
    old_suites, current = superseded(workflow_runs)
    by_suite = {w.get('check_suite_id'): w for w in current if w.get('check_suite_id')}
    shown = set()  # suites of current runs with at least one job showing
    newest = {}  # (name, source) -> state
    for r in sorted(runs, key=lambda r: r.get('id') or 0, reverse=True):
        suite = (r.get('check_suite') or {}).get('id')
        if r['name'] in RUNNER_CONTEXTS or suite in old_suites:
            continue
        if suite in by_suite:
            if earlier_attempt(r, by_suite[suite]):
                continue
            shown.add(suite)
        key = (r['name'], 'app:' + str((r.get('app') or {}).get('slug') or ''))
        if key in newest:
            continue
        if r.get('status') != 'completed' or not r.get('conclusion') or r['conclusion'] == 'cancelled':
            newest[key] = 'pending'
        else:
            newest[key] = 'success' if r['conclusion'] in ('success', 'neutral', 'skipped') else 'failure'
    for s in statuses:  # the API lists newest first
        if s['context'] in MERGE_JOB_WAITS:
            continue
        who = ((s.get('creator') or {}).get('login') or '').lower()
        ok = who == runner if s['context'] in RUNNER_CONTEXTS else who == runner or who in ci
        if not who or not ok or (s['context'], who) in newest:
            continue
        state = {'success': 'success', 'pending': 'pending'}.get(s['state'], 'failure')
        if s['context'] == GRADER and state == 'failure' and (s.get('description') or '').startswith(GRADE_META):
            state = 'pending'  # the runner checks the PR's metadata itself; the merge job grades again once fixed
        newest[(s['context'], who)] = state
    for w in current:
        name = 'workflow: ' + (w.get('name') or str(w.get('workflow_id') or w.get('path')))
        newest[(name, 'actions:%s' % w.get('id'))] = run_state(w, w.get('check_suite_id') in shown)
    latest = {}
    for (name, _src), st in newest.items():
        old = latest.get(name)
        latest[name] = old if old is not None and RANK[old] >= RANK[st] else st
    names = list(dict.fromkeys(list(gates) + (list(required) or list(latest))))
    if not names:
        return 'none'
    got = [latest.get(n, 'pending') for n in names]
    if 'failure' in got:
        return 'fail'
    if all(g == 'success' for g in got):
        return 'pass'
    return 'pending'


# the start of the merge job's factory/merge failure when GitHub refused to merge a head on approvals carried from
# an earlier head (P5): from then on nothing carries to that head, in the merge job or the runner
CARRY_REFUSED = 'carry refused: '


def carry_refused(statuses, merger):
    """True when the merge job (`merger`) ever reported that GitHub refused this head on carried approvals."""
    merger = (merger or '').lower()
    return bool(merger) and any(
        s.get('context') == 'factory/merge'
        and ((s.get('creator') or {}).get('login') or '').lower() == merger
        and (s.get('description') or '').startswith(CARRY_REFUSED)
        for s in statuses
    )


FAIL_LINE = re.compile(r'(\[fl:[0-9a-f]{8}\]) (.*)$')


def grade_fail_line(statuses, merger):
    """(tag, text) of the first failing line the merge job (`merger`) named in its newest failed grade of this head: the
    tag is a hash of the whole line, the text what is left of the grade's description. ('', '') when it named none."""
    merger = (merger or '').lower()
    for s in statuses:  # newest first
        if s.get('context') == GRADER and ((s.get('creator') or {}).get('login') or '').lower() == merger:
            failed = s.get('state') in ('failure', 'error')
            m = FAIL_LINE.search(s.get('description') or '') if failed else None
            return (m.group(1), m.group(2)) if m else ('', '')
    return '', ''


CHECK_MARK = re.compile(r'^Factory check: (\w+)')
REVIEW_MARK = re.compile(r'^Factory review: (\w+)')


def review_kind(body):
    """('check', role) for a first line `Factory check: <role>`, ('review', role) for `Factory review: <role>`, ('', '')
    for any other review (a person's or an owner's approval is read by the merge job as the owner's, whatever its
    body)."""
    first = (body or '').strip().split('\n', 1)[0]
    for kind, rx in (('check', CHECK_MARK), ('review', REVIEW_MARK)):
        m = rx.match(first)
        if m:
            return kind, m.group(1)
    return '', ''


FAMILY_MARK = re.compile(r'^Factory (?:check|review): \w+ family=([\w.-]+)\s*$')


def review_family(body):
    """The model family a review's first line says the run was launched on (`... family=<name>`), lower case; '' when
    it says none: a marker with no family is family unknown."""
    m = FAMILY_MARK.match((body or '').strip().split('\n', 1)[0])
    return m.group(1).lower() if m else ''


QUESTION = re.compile(r'^\s*(?:\d+[.)]|[-*])\s+\S')


def question_count(reviews, head):
    """How many questions the plan checker's latest changes-requested review of this exact head asks: its numbered or
    bulleted lines after the marker line. 0 when it asked none."""
    mine = [
        r
        for r in reviews
        if r.get('state') == 'CHANGES_REQUESTED'
        and r.get('commit_id') == head
        and review_kind(r.get('body'))[0] == 'check'
    ]
    if not mine:
        return 0
    lines = (mine[-1].get('body') or '').strip().splitlines()[1:]
    return sum(1 for x in lines if QUESTION.match(x))


def latest_marked(reviews, head, carried=(), served=None, changed=None, into=None, **seen):
    """{(login, kind): (state, role, family)}: each account's latest APPROVED or CHANGES_REQUESTED review of each kind,
    kept only on this exact head or an earlier head in `carried` (clean merges of main only), and not dismissed. The
    runner and the merge job share it, so a check and a review by one account never erase each other. With `served`
    (the requirement ids the card serves) a change request of a check or a review counts as `changes` only when it names
    a valid blocker; else it is `inherited` (a predecessor's defect) or `advisory` (reviewing.blockers). `changed` is
    the pull request's files (None: unknown). `into` collects each judgment."""
    latest = {}
    for r in reviews:
        if r.get('state') in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'):
            kind, role = review_kind(r.get('body'))
            latest[((r.get('user') or {}).get('login', '').lower(), kind)] = (r, role, review_family(r.get('body')))
    out = {}
    for key, (r, role, family) in latest.items():
        if not (r.get('commit_id') == head or r.get('commit_id') in carried) or r['state'] == 'DISMISSED':
            continue
        state = 'approved' if r['state'] == 'APPROVED' else 'changes'
        if state == 'changes' and served is not None and key[1] in ('check', 'review'):
            j = blockers.judge(r.get('body'), dict(seen, served=served, changed=changed))
            state = 'changes' if j['state'] == 'blocker' else j['state']
            if into is not None:
                into[key] = j
        out[key] = (state, role, family)
    return out


def review_state(reviews, head, carried=(), kind='review', **seen):
    """{account: 'approved' | 'changes' | 'advisory' | 'inherited'} for one kind of review on this head (see
    latest_marked)."""
    return {who: v[0] for (who, k), v in latest_marked(reviews, head, carried, **seen).items() if k == kind}


ODD = ('advisory', 'inherited')  # a change request with no blocker of this card's: never an approval, no round


def reviewed(f, cfg):
    """`f` with its review states read by the blocker rule (a card with a requirement list or none; never a plan): the
    judgments, the remarks kept as `advisory`, the `flags` for the owner, the guarantees held as `inherited`, and the
    owner's accepts (one filled slot for each, recorded in the runner's ledger). Run again by `decide` on the facts it
    is given."""
    raw = f.get('raw')
    if not raw:
        return f
    got, head, carried = raw
    into = {}
    seen = blockers.context(f)
    r, chk = (review_state(got, head, carried, k, into=into, **seen) for k in ('review', 'check'))
    for kind, who in f.get('accepted', {}).get(head, ()):  # the owner's accept fills the slot a request held
        slot = chk if kind == 'check' else r
        who = who or (cfg['accounts'].get('reviewer') or '').lower()
        if slot.get(who) != 'changes':
            slot[who] = 'approved'
    remarks = [x for j in into.values() for x in j['remarks']]
    journeys = sum(j['journeys'] for j in into.values())
    flags = ['%d journey%s cited, shown to the owner' % (journeys, 's' * (journeys > 1))] if journeys else []
    off = blockers.outside([c for j in into.values() for c in j['cites']], f.get('patches') or {})
    if off:  # a flag for the owner, not a gate: such a blocker still counts
        flags.append('%d blocker%s a line the pull request does not change' % (off, 's cite' if off > 1 else ' cites'))
    return dict(
        f,
        reviews=r,
        check_reviews=chk,
        advisory=list(dict.fromkeys(remarks))[: blockers.KEEP],
        flags=flags,
        inherited=sorted({g for j in into.values() for g in j['inherited']}),
        defects=[d for j in into.values() if j['state'] == 'inherited' for d in j['defects']],
    )


def family(cfg, role):
    """The model family of a role (`spec_checker`, `reviewer`...), lower case; '' when the role is unknown."""
    side = side_of(cfg, role) if role in ROLES else ''  # the side the `jobs` setting gives the role
    model = (cfg.get('models') or {}).get(side)  # (a settings object with no models: no family)
    return str((model if isinstance(model, dict) else {}).get('family') or '').lower()


TRUSTED = ('admin', 'maintain', 'write')


def owner_answers(cfg, comments):
    """The owner's answers to the card's questions, as the machine account left them on the card (part of the brief the
    reviewers are shown): the card's own comments, so no further read."""
    maker_ = maker(cfg)
    return [
        c['body']
        for c in comments
        if 'factory-card-note inbox/' in (c.get('body') or '')
        and ((c.get('user') or {}).get('login') or '').lower() == maker_
    ]


def replied(gh, cfg, comments):
    """The required sections (Goal, Acceptance) supplied in replies by people with write access, as `## <name>` blocks,
    and who supplied the one that stands for each: only a non-empty section counts, and a later one replaces an earlier
    one of the same name."""
    agents = agent_logins(cfg)
    out, by = [], {}
    for c in comments:
        who = ((c.get('user') or {}).get('login') or '').lower()
        if not who or who in agents or gh.permission(who) not in TRUSTED:
            continue
        got = sections(c.get('body'))
        for k in REQUIRED_SECTIONS:
            if got.get(k.lower()):
                out.append('## %s\n%s' % (k, got[k.lower()]))
                by[k.lower()] = who
    return '\n\n'.join(out), by


def replied_sections(gh, cfg, comments):
    return replied(gh, cfg, comments)[0]


def outsiders(gh, cfg, n, comments, agents_count=False):
    """Accounts without write access whose words reach an agent: the issue's author and every editor of its title or
    body. A person with write access (not an agent account) clears them by commenting `FACTORY TRUST` after reading
    the text; a later outside edit counts again. With `agents_count` an agent account's edit counts too."""
    agents = agent_logins(cfg)
    since = ''
    for c in comments:
        who = ((c.get('user') or {}).get('login') or '').lower()
        if TRUST_RE.match(c.get('body') or '') and who not in agents and gh.permission(who) in TRUSTED:
            since = max(since, c.get('created_at') or '')
    bad = set()
    for who, at in gh.issue_writers(n):
        if at is not None and since and at <= since:
            continue
        if not who or gh.permission(who) not in TRUSTED or (agents_count and who in agents):
            bad.add(who or '(a deleted or unlisted account)')
    return sorted(bad)


def defect_untrusted(gh, cfg, issue, comments, me=''):
    """A linked defect card holds a reviewer's words: no agent reads it until a person with write access comments
    `FACTORY TRUST`, whoever opened it (the runner's own account is no person's say)."""
    me = (me or '').lower()
    made = [  # the runner's own record of opening it: edits of the card's text do not reach it
        c
        for c in comments
        if ((c.get('user') or {}).get('login') or '').lower() == me
        and defectcard.MARK.search(c.get('body') or '')
        and not state_editors(gh, c.get('id'), me)
    ]
    if not (defectcard.MARK.search(issue.get('body') or '') or made):
        return []
    agents = agent_logins(cfg) | {me}  # the runner's account opened the card: it is no person's say
    for c in comments:
        who = ((c.get('user') or {}).get('login') or '').lower()
        if TRUST_RE.match(c.get('body') or '') and who not in agents and gh.permission(who) in TRUSTED:
            return []
    own = any(
        TRUST_RE.match(c.get('body') or '') and ((c.get('user') or {}).get('login') or '').lower() == me
        for c in comments
    )
    return [
        "a reviewer's words (the text of a linked defect card)"
        + (
            '; a FACTORY TRUST from the account the runner works under does not count here: comment from a second '
            'account with write access, or accept the risk, or drop the card'
        )
        * own
    ]


def _ours(gh, cfg, n, branch_name):
    """The card's own pull request on its branch. On a project being adopted it is the one the runner recorded opening
    (the newest of those); a person's, newer or closed, is history and changes nothing."""
    prs = gh.prs_for_branch(branch_name)
    if cfg.get('project') == 'existing':
        from adoption import adopt

        prs = [p for p in prs if adopt.recorded_opening(gh, p, cfg)]
    pr = pick_pr(prs)
    if pr and pr['merged'] and not pr['merged_by']:
        pr['merged_by'] = ((gh.pr(pr['number']).get('merged_by') or {}).get('login') or '').lower()
    return pr


def merge_job_review(gh, cfg, head):
    """The merge job's newest factory/review status on `head` from the merger account: (state, description)."""
    merger = (cfg['accounts'].get('merger') or '').lower()
    if cfg.get('merge_mode') != 'job' or not merger:
        return None
    s = next(made_by(gh, head, 'factory/review', {merger}), None)
    return (s.get('state'), s.get('description') or '') if s else None


# --- work that was not planned: one table of kinds, the steps each runs and its bound (docs/program/STRESS-TEST.md)
# attempts: the bound (None: `max_failures`); then: what happens
# when the attempts are used up (the ladder, a person, or the card is sorted again as a change); named: the manifest may
# change only the files the card names; manifest_kind: the kind the task manifest must have
KINDS = {
    'change': {'attempts': None, 'then': 'person'},
    'defect': {'attempts': None, 'then': 'ladder', 'manifest_kind': 'fix'},
    'urgent': {'attempts': 1, 'then': 'person', 'named': True},
    'maintenance': {'attempts': None, 'then': 'ladder'},
    'small': {'attempts': 1, 'then': 'change', 'named': True},
}
SORT_LINE = re.compile(r'^Factory sort: (\w+)\s*$', re.M)
PLANNED = re.compile(r'^Wave task: \S+', re.M)  # a card the queue opened is planned work: it has its kind already
NAMED = re.compile(r'^Paths it may change: (.+)$', re.M)
MAIN_FIX = re.compile(r'^Fixes: main\s*$', re.M)  # the urgent card that makes a red main green


def kind_cfg(kind, cfg):
    """The settings a card of `kind` runs under: its own bound on attempts, otherwise the project's."""
    bound = (KINDS.get(kind) or {}).get('attempts')
    return dict(cfg, max_failures=bound, max_review_rounds=bound) if bound else cfg


def _urgent_only_if_machine(kind, machine_opened):
    """The urgent short path is for a card the machine itself opened: a person's or an agent's request for it (a label,
    a verdict of the sorter) is no kind, so the card is sorted like any other."""
    return '' if kind == 'urgent' and not machine_opened else kind


def kind_of(issue, state):
    """The card's kind: the one the runner recorded, else a `kind/<name>` label a person set; '' when it has none."""
    if state.get('kind') in KINDS:
        return state['kind']
    return next((lb[5:] for lb in label_names(issue) if lb.startswith('kind/') and lb[5:] in KINDS), '')


def sort_verdict(comments, cfg):
    """The kind the sorter named, from the newest `Factory sort:` comment by a reviewer account ('' when none)."""
    who = {(cfg['accounts'].get(k) or '').lower() for k in ('reviewer', 'reviewer2')} - {''}
    out = ''
    for c in comments:
        if ((c.get('user') or {}).get('login') or '').lower() in who:
            for kind in SORT_LINE.findall(c.get('body') or ''):
                out = kind if kind in KINDS else out
    return out


def named_files(body):
    """The files a card names it may change: the backticked words of its `Paths it may change:` line."""
    m = NAMED.search(body or '')
    return re.findall(r'`([^`]+)`', m.group(1)) if m else []


def inside(path, named):
    """Is manifest path pattern `path` no wider than one of the files or folders the card names?"""
    return any(path == q or path.startswith(q.rstrip('/') + '/') for q in named)


def short_manifest(kind, paths, named, risk, cfg, files, tid):
    """True when a small or urgent card's manifest may land by itself, with no spec review and no owner's approval: its
    paths are exactly the files the card names, none is a risky path, it carries no risk label, a small change names
    at most `small_files_max` files, and the pull request holds the manifest and its contract and nothing else (`files`
    are the paths it changes, `tid` the task). The runner and the merge job both ask this one function."""
    from .mergejob import glob_re  # the merge job's own reading of a risky path

    if kind not in ('small', 'urgent') or not paths or risk or files is None:  # None: 300 files or more
        return False
    if sorted(files) != ['%s/%s/%s' % (TASKS_DIR, tid, x) for x in ('contract.md', 'task.json')]:
        return False
    if sorted(set(paths)) != sorted(set(named)):
        return False
    if any(glob_re(g).match(p) for p in paths for g in cfg.get('risk_paths') or {}):
        return False
    return kind == 'urgent' or len(paths) <= cfg.get('small_files_max', 3)


def kind_problem(f, cfg):
    """Why a card's manifest does not fit its kind, or '' (an urgent or small change may touch only the files its card
    names; a defect's task is a fix; a small change names few files and nothing risky)."""
    t, kind = KINDS.get(f.get('kind')) or {}, f.get('kind')
    paths = f.get('manifest_paths')
    if not t or paths is None:
        return ''
    if t.get('manifest_kind') and f.get('manifest_kind') != t['manifest_kind']:
        return 'a %s card needs a task of kind "%s", not "%s"' % (kind, t['manifest_kind'], f.get('manifest_kind'))
    beyond = [p for p in paths if not inside(p, f.get('named') or [])] if t.get('named') else []
    if beyond:
        return 'a %s card may change only the files it names; its task also lists %s' % (kind, ', '.join(beyond))
    if kind == 'small':
        from .mergejob import glob_re  # the merge job's own reading of a risky path

        risky = [p for p in paths if any(glob_re(g).match(p) for g in cfg.get('risk_paths') or {})]
        if len(paths) > cfg.get('small_files_max', 3) or risky or f.get('manifest_risk') or f['risky']:
            return 'a small change names at most %d files and nothing risky' % cfg.get('small_files_max', 3)
    return ''


def facts(
    gh, cfg, issue, runner_login, on_main=None, manifest=None, carry=None, reqs=None, approved_by=None, consumed=None
):
    """`on_main(task_id)`: is docs/tasks/<id>/task.json on main (without it a merged spec PR counts). `manifest(task_id,
    branch)`: that task.json from main (branch None) or a PR branch, None if absent. `carry(pr, reviews)`: the earlier
    heads whose reviews carry to the PR's head, asked only when checks pass and the merge job never reported GitHub
    refusing it on carried approvals; without it only reviews of the exact head count. `approved_by(item, head)`: did
    the owner approve this exact version (the same reader the page asks), so the card and the page say one thing.
    `consumed(issue)`: {task key: its paths} of the wave tasks the card's task depends on."""
    from . import notes, pack  # (lazily: the notes module reads the page's words)

    n = issue['number']
    comments = gh.comments(n)
    replies, replied_by = replied(gh, cfg, comments)
    writers = selfreport.untrusted_writers(gh, cfg, issue, comments)  # once: asked twice, it was two reads a card
    cid, state = read_state(comments, runner_login)
    tampered = state_editors(gh, cid, runner_login)
    spec_pr, pr = _ours(gh, cfg, n, spec_branch(n)), _ours(gh, cfg, n, branch(n))
    recut_pr = _ours(gh, cfg, n, recut_branch(n))
    if recut_pr and recut_pr['merged'] and delivered(recut_pr, cfg)[0] != 'yes':
        recut_pr['merged'] = False  # a re-cut merged into another branch narrowed nothing on the project's main
    plan_pr, plan_kind = _ours(gh, cfg, n, plan_branch(n)), 'plan'
    if not plan_pr and _ours(gh, cfg, n, lessons_branch(n)):
        plan_pr, plan_kind = _ours(gh, cfg, n, lessons_branch(n)), 'lessons'  # a lessons change takes the same path
    is_plan = bool(plan_pr) or bool({PLAN_LABEL, 'lessons'} & set(label_names(issue)))
    plan_tree = None
    head_tree = ((pr and gh.git_commit(pr['head'])) or {}).get('tree')  # what the build's head holds: the files
    if plan_pr and plan_pr['state'] == 'open':  # what the head holds: the files, not the commit
        plan_tree = ((gh.git_commit(plan_pr['head']) or {}).get('tree')) or None
    if on_main is not None:
        spec_landed = bool(on_main(task_id(n)))
    else:
        spec_landed = bool(spec_pr and spec_pr['merged'] and delivered(spec_pr, cfg)[0] == 'yes')
    # an open re-cut PR puts the card back in the spec phase, with that PR as its spec PR
    recutting = bool(recut_pr and recut_pr['state'] == 'open')
    if recutting:
        spec_pr, spec_landed = recut_pr, False
    active = pr if spec_landed else spec_pr
    if is_plan:  # a plan card has one pull request, on task/<n>.p, and no spec or build
        active = plan_pr
    checks, reviews, check_reviews, fail_line, fail_text = 'none', {}, {}, '', ''
    questions, approved, raw, conclusions, lines, files = 0, False, None, {}, {}, []
    req = reqs(issue) if reqs is not None and not is_plan else None
    carried_risk = risk_carried(gh, cfg, issue)  # as the merge job reads it: off only by an owner
    paths = consumed(issue) if consumed is not None and req else {}
    holds, accepted = seen_ledger.read(comments, runner_login)
    patches = {}
    if active and active['state'] == 'open':
        checks = checks_state(
            gh.check_runs(active['head']),
            gh.statuses(active['head']),
            cfg['required_checks'],
            gate_login(cfg, runner_login),
            ci_accounts(cfg),
            gate_names(cfg, is_plan),
            gh.workflow_runs(active['head']),
        )
        fail_line, fail_text = grade_fail_line(gh.statuses(active['head']), cfg['accounts'].get('merger'))
        approved = bool(approved_by and approved_by(card_item_for(n, active is spec_pr), active['head']))
        if not fail_text:  # the scan failed while the grade passed: the page says so, with the scan's own words
            fail_text = next(
                (
                    'a secret or a private word was found (%s)' % s.get('description')
                    for s in gh.statuses(active['head'])
                    if s.get('context') == 'factory/scan'
                    and s.get('state') in ('failure', 'error')
                    and ((s.get('creator') or {}).get('login') or '').lower() == gate_login(cfg, runner_login).lower()
                ),
                '',
            )
        got = gh.reviews(active['number'])
        carried = ()
        if carry is not None and checks == 'pass':
            if not carry_refused(gh.statuses(active['head']), cfg['accounts'].get('merger')):
                carried = carry(active, got)
        raw = (got, active['head'], carried)
        questions = question_count(got, active['head'])
        conclusions = {c.get('name'): c.get('conclusion') for c in gh.check_runs(active['head']) if c.get('conclusion')}
        files = gh.changed_files(cfg['main'], active['head'])  # None: 300 files or more, so not known
        if any('blocker:' in (r.get('body') or '').lower() for r in got if r.get('commit_id') == active['head']):
            patches = gh.changed_patches(cfg['main'], active['head'])  # only to count where blockers point
        lines = blockers.reach(gh, active['head'], got, {k[8:] for k in req or {} if k.startswith('depends:')}, files)
    m = None
    if manifest is not None:
        if spec_landed:
            m = manifest(task_id(n), None)
        elif spec_pr and spec_pr['state'] == 'open':
            m = manifest(task_id(n), recut_branch(n) if recutting else spec_branch(n))
    machine_made = selfreport.is_machine_card(gh, issue, cfg, comments)
    f = {
        'number': n,
        'task': task_id(n),
        'stage': stage_of(issue),
        'problems': card_problems(issue, replies),
        'replies': replies,
        'outsiders': writers + defect_untrusted(gh, cfg, issue, comments, runner_login),
        'risky': bool(carried_risk),
        'card_risk': sorted(_risk_name(x) for x in carried_risk),
        'manifest_risk': _manifest_risk(m),
        'manifest_problem': ''
        if m is None or _manifest_risk(m) is not None
        else ('docs/tasks/%s/task.json: "risk" must be a list of label names' % task_id(n)),
        'active_files': files if active and active['state'] == 'open' else [],
        'job_review': merge_job_review(gh, cfg, active['head']) if active and active['state'] == 'open' else None,
        'spec_landed': spec_landed,
        'spec_pr': spec_pr,
        'spec_tid': recut_task(n) if recutting else spec_task(n),
        'recut_pr': recut_pr,
        'machine_opened': machine_made,
        'kind': _urgent_only_if_machine(kind_of(issue, state), machine_made),
        'planned': bool(PLANNED.search(issue.get('body') or '')),
        'sort_kind': sort_verdict(comments, cfg),
        'named': [] if writers else named_files(issue.get('body')),
        'main_fix': machine_made and bool(MAIN_FIX.search(issue.get('body') or '')),
        'manifest_kind': m.get('kind') if isinstance(m, dict) else None,
        'manifest_paths': [p for p in m['paths'] if isinstance(p, str)]
        if isinstance(m, dict) and isinstance(m.get('paths'), list)
        else None,
        'manifest_full': bool(m.get('full_area')) if isinstance(m, dict) else False,
        'plan_pr': plan_pr,
        'tampered': tampered,
        'asked': notes.asked(gh, cfg, n),
        'removed': removed_record(
            comments,
            runner_login,
            bool(spec_pr or pr or recut_pr or plan_pr),
            stage_of(issue) in ('spec', 'build', 'gate', 'review', 'human'),
        ),
        'reqs': req,
        'reqs_read': reqs is not None and not is_plan,  # a reader was asked: its answer, None included, is the answer
        'plan_invalid': invalid_plan(reqs, req, state) if reqs is not None and not is_plan else '',
        'brief_sig': brief_guard.current(issue.get('body'), replies, owner_answers(cfg, comments)),
        'replied_by': replied_by,
        'builds_made': brief_rounds.builds(comments, runner_login),
        'brief_seen': brief_guard.seen(
            comments, (runner_login, cfg['accounts'].get('runner'), cfg['accounts'].get('merger'))
        ),
        'plan_kind': plan_kind,
        'notes': int((notes.BATCH.search(issue.get('body') or '') or [0, 0])[1]),  # a notes change: how many notes
        'pack': (pack.MARK.search(issue.get('body') or '') or [0, ''])[1],  # a pack change: what it adds, in words
        'plan_tree': plan_tree,
        'questions': questions,
        'is_plan': is_plan,
        'recutting': recutting,
        'recut_asis': recut_asis(comments, cfg['accounts'].get('builder')),
        'pr': pr,
        'head_tree': head_tree,
        'active': active,
        'checks': checks,
        'approved': approved,
        'fail_line': fail_line,
        'fail_text': fail_text,
        'reviews': reviews,
        'check_reviews': check_reviews,
        'raw': raw,
        'check_conclusions': conclusions,
        'consumed_paths': paths,
        'patches': patches,
        'file_lines': lines,
        'holds': holds,
        'defect_status': {k: defectcard.status(gh.issue(c)) for k, c in (state.get('defect_cards') or {}).items()},
        'readback': readback_words.state(comments, runner_login),
        'readback_block': readback_words.for_prompt(comments, runner_login),
        'round_heads': {k: brief_rounds.heads(comments, runner_login, k) for k in brief_rounds.ROUND_KEYS},
        'accepted': accepted,
        'state': dict({'fails': 0, 'rounds': 0, 'spec_fails': 0, 'spec_rounds': 0}, **state),
        'state_comment': cid,
    }
    return reviewed(f, cfg)


def recut_answer(f):
    """What the re-cut of this card answered, for the card to show: narrowed (with its pull request), right as written
    (with its line), or no answer (a failed run). '' while it has not run."""
    rp, st = f.get('recut_pr'), f['state']
    why = (
        'a requirement it serves changed'
        if st.get('reopen')
        else 'you chose a simpler version'
        if st.get('simpler_cut')
        else 'its build kept failing'
    )
    if rp and rp.get('merged'):
        if st.get('reopen') and not st.get('simpler_cut'):  # sent back by a plan change: cut again, not made smaller
            return 'cut again because %s (pull request %d)' % (why, rp['number'])
        return 'narrowed (pull request %d)' % rp['number']
    if rp and rp.get('state') == 'open':
        return 'being cut again because %s; waiting for its check (pull request %d)' % (why, rp['number'])
    if rp:
        return 'the new cut was refused, so the card is as it was (pull request %d)' % rp['number']
    if f.get('recut_asis'):
        return 'right as written: %s' % f['recut_asis']
    if f['state'].get('recut_used'):
        return 'no answer (counted as a failed run)'
    return ''


def recut_asis(comments, builder):
    """The one line the re-cut gave for leaving the task as it is, from a comment by the builder account whose first
    line says so; '' when there is none. Only the account counts, and only that first line."""
    for c in comments:
        if (c.get('user') or {}).get('login', '').lower() != (builder or '').lower():
            continue
        m = RECUT_ASIS.match((c.get('body') or '').strip().split('\n', 1)[0])
        if m:
            return m.group(1).strip()[:200]
    return ''


def _risk_name(label):
    return str(label).split('/', 1)[-1]


def _manifest_risk(m):
    """The manifest's risk label names; None when there is no manifest or its `risk` is not a list of strings
    (written by an agent, so it is checked before use)."""
    if not isinstance(m, dict):
        return None
    risk = m.get('risk', [])
    if not isinstance(risk, list) or not all(isinstance(x, str) for x in risk):
        return None
    return sorted(_risk_name(x) for x in risk if x)


def review_need(f, cfg, spec):
    """The reviews this PR needs, computed as the merge job does (mergejob.risk_labels and missing_approvals) from
    what the runner can see: the card's and the manifest's risk labels, `spec` for a spec PR, and the merge job's own
    factory/review report, which also covers risk_paths. Returns (accounts that must approve, owner needed)."""
    acc = {k: (v or '').lower() for k, v in cfg['accounts'].items()}
    pol = cfg['risk_policy']
    if (
        spec
        and not f['risky']
        and short_manifest(
            f.get('kind'),
            f.get('manifest_paths') or [],
            f.get('named') or [],
            f.get('manifest_risk') or [],
            cfg,
            f['active_files'],
            f['task'],
        )
    ):
        return [], False  # a small or urgent card's manifest alone: no review and no owner's approval
    labels = set(f.get('card_risk') or []) | set(f.get('manifest_risk') or []) | ({'spec'} if spec else set())
    rules = {pol.get(lb, pol['security']) for lb in labels} or {pol.get('none', 'reviewer')}
    asked = asked_by_job(f)  # covers what the runner cannot see, such as risk_paths on the changed files
    if spec and not (
        cfg['spec_review'] == 'always'
        or (cfg['spec_review'] == 'risk' and f['risky'])
        or cfg.get('merge_mode') == 'job'  # job-mode protection needs one approval on every PR (setup.protection)
    ):
        return [], False
    need = [acc['reviewer']]
    if 'two' in rules or 'two' in asked:  # the table decides, as in the merge job: a spend card asks the owner
        need.append(acc['reviewer2'])
    every = not spec and cfg.get('owner_approval') == 'every'  # an owner approves every build, whatever the table
    return need, 'owner' in rules or 'owner' in asked or every


def invalid_plan(reqs, req, state):
    """Why the card's task was not found, when the wave files on main fail their own check: asked only of a card that
    was built to a wave task (it has its signature) and whose task is not found, since the read is a git read."""
    if req is not None or not state.get('req_sig'):
        return ''
    try:
        return getattr(reqs, 'invalid', lambda: '')()
    except FactoryError:
        return ''


def risk_carried(gh, cfg, issue):
    """The risk labels the card carries, as the merge job counts them: one put on stays until an owner takes it off, and
    a removal by anyone else is ignored. A history that cannot be read (or a card with none) is read as the labels it
    has now, as before: only the merge job fails closed there (it raises and waits); the runner goes on for this pass
    with what the card shows, so a missing history never stops a card from running."""
    now = set(label_names(issue)) & set(cfg['risk_labels'])
    if not hasattr(gh, 'label_events') or not issue.get('number'):
        return now
    from .mergejob import carried

    try:
        return set(carried(gh, cfg, issue))
    except FactoryError:
        return now


def risk_problem(f):
    """A risk label on the card that the task manifest drops: the merge job, which reads the manifest, would then
    ask for fewer reviews than the card does."""
    if f.get('manifest_risk') is None:
        return ''
    lost = sorted(set(f.get('card_risk') or []) - set(f['manifest_risk']))
    if lost:
        return 'the card is labelled %s but docs/tasks/%s/task.json does not list it under "risk"' % (
            ', '.join(lost),
            f['task'],
        )
    return ''


def progress_key(f):
    """What an agent run must change for it to count as progress."""
    out = [f['spec_landed'], sorted(f['reviews'].items()), sorted(f.get('check_reviews', {}).items())]
    out.append(f.get('recut_asis'))
    out.append(f.get('sort_kind'))
    for pr in (f['spec_pr'] or {}, f['pr'] or {}, f.get('recut_pr') or {}, f.get('plan_pr') or {}):
        out += [pr.get('head'), pr.get('state'), pr.get('tasks')]
    return json.dumps(out)


def D(stage, run=None, note='', bump=None, **extra):
    return dict(stage=stage, run=run, note=note, bump=bump, **extra)


def undelivered(f, p, cfg):
    """The decision for a merged pull request that did not reach the project's main (None when it did): an owned wait
    that names the branch, or a plain wait when GitHub could not say."""
    verdict, why = delivered(p, cfg)
    if verdict == 'yes':
        return None
    return D('human', note=why, say=True, hold=True) if verdict == 'no' else D(f['stage'], note=why)


# Each side of a card keeps its own attempts and review rounds. Nothing resets them: not a push, a new head or a
# stage change. Only `factory release-card` raises the limit, by adding to `more` (or `spec_more`).
SIDES = {'build': ('fails', 'rounds', 'more'), 'spec': ('spec_fails', 'spec_rounds', 'spec_more')}


def task_side(role):
    return 'spec' if role.startswith('spec_') or role in ('recut', 'plan_checker', 'sorter') else 'build'


def wait_reason(text, cfg):
    """The name of the `wait_patterns` entry that matches an agent's output (a failure that is not the task's
    fault), or ''. A pattern that is not a valid regular expression is an error, never a silent no-match."""
    for name, pattern in cfg['wait_patterns'].items():
        try:
            if re.search(pattern, text, re.I):
                return name
        except re.error:
            raise FactoryError('wait_patterns.%s is not a valid regular expression' % name) from None
    return ''


def _time(text):
    return datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


RESET = re.compile(r'limit reached\|(\d{10})\b|reset\w* (?:at )?(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|[+-]\d\d:?\d\d))')


def reset_time(text):
    """The time a tool says its usage limit resets, from the seconds it prints after `limit reached|` or a written
    time with its zone (`resets at 2026-11-22T17:00:00Z`), or None. A clock time with no zone (`5pm`) is not read: it
    could be any computer's."""
    m = RESET.search(text or '')
    if not m:
        return None
    try:
        if m.group(1):
            return datetime.fromtimestamp(int(m.group(1)), timezone.utc)
        written = re.sub(r'([+-]\d\d):(\d\d)$', r'\1\2', m.group(2).replace('Z', '+0000'))
        return datetime.strptime(written, '%Y-%m-%dT%H:%M:%S%z').astimezone(timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


def start_wait(state, cfg, reason, until=None):
    """Put the card in a named wait (state is changed in place). Returns the note, and 'late' when the wait has
    lasted past its deadline. A wait never uses an attempt: only its deadline ends it. A usage limit that said when it
    resets (`until`, if it is still to come) holds the card until then, at most as long as the deadline."""
    t = now()
    state.setdefault('wait_since', fmt(t))
    state['wait_why'] = reason
    state['wait_until'] = fmt(t + timedelta(minutes=cfg['wait_retry_minutes']))
    if until is not None and until > t:
        state['wait_until'] = fmt(min(until, t + timedelta(minutes=cfg['wait_deadline_minutes'])))
    note = 'waiting: %s; retry after %s' % (reason, state['wait_until'])
    late = t - _time(state['wait_since']) > timedelta(minutes=cfg['wait_deadline_minutes'])
    return note, late


def end_wait(state):
    for k in ('wait_why', 'wait_until', 'wait_since', 'waits', 'net_waits'):  # `waits`: an older card's count
        state.pop(k, None)


def waiting_text(state):
    """What a card waiting out a failure that is not its fault says, or '' when it is not waiting now."""
    until = state.get('wait_until')
    if not until or _time(until) <= now():
        return ''
    return 'waiting: %s; retry after %s' % (state.get('wait_why', 'a wait'), until)


def out_of_attempts(st, n, cfg, side, builds=0):
    """Why `side` of card #n may not go back to its author again, or ''. `builds`: all the builds the card has had."""
    fails, rounds, more = SIDES[side]
    extra = st.get(more, 0) + (1 if st.get('other_' + side) else 0)  # the other family's one run is on top
    if st.get(rounds, 0) >= cfg['max_review_rounds'] + extra:
        return 'the %s side was not approved after %d of %d review rounds (%d attempts used)' % (
            side,
            st[rounds],
            cfg['max_review_rounds'] + extra,
            max(st.get(fails, 0), builds if side == 'build' else 0),  # a re-cut gave fresh attempts, not fewer builds
        )
    if st.get(fails, 0) >= cfg['max_failures'] + extra:
        made = builds if side == 'build' and builds > st[fails] else 0  # the runs that were given back count here
        return 'the %s side has used %d of %d attempts%s' % (
            side,
            st[fails],
            cfg['max_failures'] + extra,
            ' (%d builds started)' % made if made else '',
        )
    return ''


READBACK_HELD = (
    'the read-back named callers the code on main does not show, twice: accept the build as it is, or drop it'
)


def wants_readback(f, cfg):
    """A normal build of a task with paths asks for a read-back once: not a small or urgent card, not a re-cut, and not
    when the owner's settings say `readback: off` (a manifest is never read for it)."""
    return bool(
        cfg.get('readback', 'on') != 'off'
        and f.get('kind') not in ('small', 'urgent')
        and f.get('manifest_paths')
        and not f['state'].get('recut_landed')
    )


AUTHOR = {'build': 'builder', 'spec': 'spec_writer'}  # the role that does a side's work


def park(why, side, stage, **kw):
    """The card waits for a person, who picks one of three plain choices (`factory release-card --choice`)."""
    return D('human', note=why, parked=side, parked_from=stage, **kw)


STOPPED_TODO = 'Open the card, deal with what it says, then it carries on; or close it if it is not wanted'


def park_reason(state, n, cfg):
    """Why a card waits for a person, in words, from its own state: the page shows it when the decision carries no
    note (a card already parked has none). Never blank."""
    if state.get('parked_why') == 'wait':
        return 'it waited past its deadline for %s' % (state.get('wait_why') or 'something outside the task')
    if state.get('parked_why') == 'unguarded':
        return 'a review was made by a run that did not finish its guard check, so it is not counted'
    if state.get('parked_why') == 'planless':
        return 'its task is not found in the plan on main (%s)' % (state.get('wait_why') or 'moved or gone')
    if state.get('parked_why') == 'plan':
        return 'the plan was not finished after %d checked rounds' % cfg['plan_rounds_notice']
    if state.get('parked_why') == 'dropped_dep':
        return 'it needs %s, which was dropped' % ', '.join('#%s' % d for d in state.get('dropped_deps') or [])
    side = state.get('parked')
    why = out_of_attempts(state, n, cfg, side) if side in SIDES else ''
    if not why and state.get('human_why'):  # a card sorted again or sent to a person says why, and what to do
        return '%s. %s' % (str(state['human_why']).rstrip('. '), STOPPED_TODO)
    if not why and state.get('refused_lines'):  # parked after its changes were refused: the last one, in plain words
        return '%s. %s' % (state['refused_lines'][-1].rstrip('.'), STOPPED_TODO)
    if state.get('parked_why') == 'blocked':
        return "the kit's own guard stopped its run (%s). %s" % (state.get('blocked_why') or 'a block', STOPPED_TODO)
    return why or 'a person has to look at it. %s' % STOPPED_TODO


def allowed_choices(state, cfg=None):
    """The choices a parked card has, in the order offered: the one place that decides it, for the park comment, the
    page's buttons and the release refusals."""
    if state.get('parked_why') in ('wait', 'closed', 'arrangement', 'unguarded', 'blocked', 'planless'):  # no attempt
        return ['drop', 'retry']
    if state.get('parked_why') == 'dropped_dep':
        return ['drop', 'restore']
    if state.get('parked_why') in ('advisory', 'inherited', 'readback'):  # no blocker, a predecessor's defect, or a
        return ['drop', 'accept']  # read-back that named callers the code does not show
    if state.get('parked_why') == 'plan':  # a plan after six checked rounds
        if cfg is not None and cfg.get('approval_source') != 'records':
            return ['drop', 'more']  # only the owner's record can waive the checker's questions: not under `review`
        return ['drop', 'accept', 'more']
    out = ['drop']
    if not (state.get('simpler_cut') or state.get('recut_landed')):
        out.append('simpler')
    if not state.get('more_used'):
        out.append('more')
    return out


def ladder_end(f, side, stage, why, bump=(), **kw):
    """A side is out of attempts. The first time, the other model family runs the same job once (its run is one more
    attempt than the limit, see out_of_attempts); after that the card parks for a person."""
    then = (KINDS.get(f.get('kind')) or {}).get('then')
    if then in ('person', 'change'):  # an urgent or small card has one attempt: no re-cut, no other family
        if then == 'change':
            return D('human', note='%s; it is sorted again as a change' % why, kind='change', bump=bump, **kw)
        return park(why, side, stage, bump=bump, **kw)
    if side == 'build' and not f['state'].get('recut_used'):  # first the planning side re-cuts the task, once
        note = 'out of attempts, so the planning side re-cuts the task once: ' + why
        return D(stage, run='recut', note=note, recut=True, bump=bump, **kw)
    if f['state'].get('other_' + side):
        if side == 'spec' and not f['state'].get('decided_spec'):  # the planning side decides once before the park
            note = 'the planning side looks at the spec once more before it is parked: ' + why
            return D(stage, run='spec_reviewer', note=note, decide='spec', bump=bump, **kw)
        return park(why, side, stage, bump=bump, **kw)
    note = 'out of attempts, so the other model family tries once: ' + why
    return D(
        stage,
        run='recut' if f.get('recutting') and side == 'spec' else AUTHOR[side],
        note=note,
        other=side,
        bump=bump,
        **kw,
    )


def back(f, cfg, stage, run, bump, note='', **kw):
    """Return the work to its author, counting one attempt; at the side's limit the other family tries once, and
    after that the card parks instead."""
    side = task_side(run)
    st = dict(f['state'])
    seen = [*st.get('trees', []), f['head_tree']][-3:] if f.get('head_tree') else st.get('trees', [])
    kw['trees'] = seen  # the files the last three failed heads held
    if len(seen) == 3 and seen[0] == seen[2] != seen[1]:  # back to what it was two attempts ago: a person looks
        return park(circling.returned(), side, stage, bump=bump, **kw)
    for k in (bump,) if isinstance(bump, str) else bump:
        st[k] = st.get(k, 0) + 1
    why = out_of_attempts(st, f['number'], cfg, side, f.get('builds_made', 0))
    if why:
        return ladder_end(f, side, stage, '%s (last: %s)' % (why, note) if note else why, bump=bump, **kw)
    return D(stage, run=run, note=note, bump=bump, **kw)


FLAKY = re.compile(r'time[ds]? ?-?out|rate.?limit|network|connection (?:reset|refused|aborted)|temporar', re.I)


def signature(f):
    """What two failures are compared by: the tag of the first failing line, or '' for a failure a flaky tool makes on
    its own (a timeout, a rate limit, a network error), which is never "the same failure" however often it comes."""
    return '' if FLAKY.search(f.get('fail_text', '')) else f.get('fail_line', '')


def failed_head(f, head):
    """True when `head` is the one an attempt failed on, and still counts as failed: a head the checks failed on, and
    that they now pass (a later result of the same checks decides, as everywhere), does not: nothing is re-run on it."""
    st = f['state']
    return head == st.get('failed_head') and not (st.get('failed_by') == 'checks' and f['checks'] == 'pass')


def checks_failed(f, cfg, stage, run, fails, head):
    """The checks failed on `head`. The same first failing line as the attempt before skips what is left of this rung:
    the card moves up the ladder with that line as the reason."""
    line = signature(f)
    if line and line == f['state'].get('last_fail_line'):
        why = 'the same failure twice: ' + f.get('fail_text', line)
        return ladder_end(f, task_side(run), stage, why, bump=fails, failed_head=head, failed_by='checks')
    note = 'the checks still fail (version %s)' % head[:12]
    return back(
        f,
        cfg,
        stage,
        run,
        fails,
        note,
        failed_head=head,
        failed_by='checks',
        last_fail_line=line,
        fail_text=f.get('fail_text', ''),
    )


def owner_wait(f, d):
    """(waiting kind, the version waited on) for a card waiting on a person to merge or approve, read from the runner's
    state as well as this pass's decision (at stage/human the decision no longer carries it); ('', '') otherwise."""
    st = f['state']
    kind = d.get('waiting') or st.get('waiting') or ''
    return kind, d.get('waiting_head') or st.get('waiting_head') or ''


def merge_wait(pr, cfg, here, owner=False, reviewed=True):
    """Approved and green: the merge job lands it in job mode, a person in person mode; an owner's approval needs a
    person in either. The approved head is kept, so a new head sends the card back. A spec let through with no review
    says so."""
    wait = dict(waiting='merge', waiting_pr=pr['number'], waiting_head=pr['head'])
    said = 'approved on %s' if reviewed else 'no review needed (spec_review: %s) on %%s' % cfg['spec_review']
    if owner:
        where = (  # with the owner's records, approval is given on the page, never on the pull request
            'on the page' if cfg.get('approval_source') == 'records' else 'PR #%d on GitHub' % pr['number']
        )
        return D(
            'human',
            note=(said + '; %s needs an owner to approve %s%s')
            % (
                pr['head'][:12],
                'owner_approval: every'
                if cfg.get('owner_approval') == 'every' and here == 'review'
                else 'the risk table',
                where,
                '' if cfg.get('merge_mode') == 'job' else ' and merge it',
            ),
            **wait,
        )
    if cfg.get('merge_mode') == 'job':
        after = ' once the cut-over is done (factory cutover)' if cfg.get('adoption') == 'observe' else ''
        note = (said + '; the merge job lands PR #%d' + after) % (pr['head'][:12], pr['number'])
        return D(here, note=note, landing=(pr['number'], pr['head']))  # for the runner: whose review it waits on
    return D('human', note=(said + '; waiting for a person to merge PR #%d') % (pr['head'][:12], pr['number']), **wait)


def decide(f, cfg):
    """The next step of a card. Its reviews are read by the blocker rule from the facts as given."""
    f = reviewed(f, cfg)
    d = _decide(f, cfg)
    return dict(d, **{k: f[k] for k in ('advisory', 'flags') if f.get(k)})


def _decide(f, cfg):
    cfg = kind_cfg(f.get('kind'), cfg)  # a card of an unplanned kind runs under that kind's bound
    acc = {k: (v or '').lower() for k, v in cfg['accounts'].items()}
    st, pr, sp, stage = f['state'], f['pr'], f['spec_pr'], f['stage']
    agents = {acc[k] for k in AGENT_ACCOUNTS if acc.get(k)}
    if cfg.get('merge_mode') == 'job':
        agents.discard(acc.get('merger', ''))  # in job mode the merge credential is the one that merges
    active = f['active']
    spec_phase = not f['spec_landed']

    def human(why, **kw):
        return D('human', note=why, **kw)

    if stage == 'done':
        return D('done')
    for p in (sp, pr):
        if p and p['merged'] and p['merged_by'] in agents:
            return human(
                'PR #%d was merged by the agent account %s; only a person or the merge job merges'
                % (p['number'], p['merged_by'])
            )
    if pr and pr['merged']:
        return undelivered(f, pr, cfg) or D(
            'done', note='PR #%d merged by %s' % (pr['number'], pr['merged_by'] or 'unknown')
        )
    if f.get('asked'):  # the card's own question waits for the owner: only this card waits
        return D('human', note=f['asked'], hold=True)
    if f.get('tampered'):  # nothing the card's state says can be trusted: a person decides, in words
        who = ', '.join(x or 'an account that cannot be named' for x in f['tampered'])
        return D(
            'human',
            note="the card's record of its attempts was edited by %s, not by the factory, so none of it is trusted; "
            'a person looks at it, and choosing to try again starts a clean record that keeps the attempts counted '
            'from the history' % who,
            say=True,
            hold=True,
        )
    if f.get('removed'):  # a comment of the record was deleted: the card waits for a person, in words
        return D(
            'human',
            note="part of this card's record was removed (%s), so what it says about its attempts cannot be "
            'trusted; a person looks at it, and choosing to try again starts a clean record that keeps the larger '
            'count' % ', '.join(f['removed']),
            say=True,
            hold=True,
        )
    if f.get('outsiders'):  # at every stage: an edit by an outsider or an agent after intake stops the card too
        return D(
            'human',
            note='the card text was written or edited by %s without write access, or by an agent; no agent reads it '
            'until a person with write access checks it and comments FACTORY TRUST' % ', '.join(f['outsiders']),
            say=True,
        )
    if f.get('is_plan'):
        d = plan_step(f, cfg)
        if d['stage'] != 'human' and st.get('waiting'):
            d.update(waiting='', waiting_pr=0, waiting_head='')
        return d
    if f.get('reqs_read') and f.get('reqs') is None and st.get('req_sig'):
        why = (  # the task the card was built for is not found now: a person decides, not a guess
            'the wave files on main fail their check (%s)' % f['plan_invalid']
            if f.get('plan_invalid')
            else 'the task of this card is in no wave file now (moved or gone)'
        )
        return park(
            why
            + ': put the task back or fix the plan, then choose retry; it is held again while the task is not found',
            'build' if f['spec_landed'] else 'spec',
            stage,
            parked_why='planless',
            wait_why=f.get('plan_invalid') or 'moved or gone',
        )
    changed = requirements_changed(f)
    if not changed and stage in ('gate', 'review', 'human') and active and active['state'] == 'open':
        if (
            brief_guard.compare(f.get('brief_seen'), f.get('brief_sig')) == 'moved'
        ):  # the reviewers judged another brief
            changed = ['brief']
    if changed:
        return reopen(f, cfg, changed)
    if stage == 'human' and st.get('parked_why') == 'inherited' and 'landed' in (f.get('defect_status') or {}).values():
        side = st.get('parked') or 'build'  # the defect card landed: the author goes on once, with no round counted
        note = 'main now holds the fix for the defect this card was held for: merge main into the branch and push'
        return D(side, run=AUTHOR[side], note=note, parked='', parked_from='', parked_why='', waiting='')
    if stage == 'human':
        if st.get('waiting') == 'merge':
            here = 'spec' if spec_phase else 'gate'
            done = dict(waiting='', waiting_pr=0, waiting_head='')
            if not spec_phase and sp and st.get('waiting_pr') == sp['number']:
                return D('build', note='spec %s landed' % f['spec_tid'], **done)
            if active and active['state'] == 'open':
                need, _ = review_need(f, cfg, spec_phase)
                tid = f['spec_tid'] if spec_phase else f['task']
                if (
                    active['head'] != st.get('waiting_head')
                    or f['checks'] != 'pass'
                    or (
                        not build_ready(f, cfg, acc)
                        if not spec_phase
                        else any(f['reviews'].get(a) != 'approved' for a in need)
                    )
                    or task_line_problem(active, tid)  # a body edited after approval, which the merge job refuses
                ):
                    return D(here, note='the PR head, body, checks or reviews changed after approval', **done)
        if st.get('waiting') == 'merge' and f.get('approved'):  # the owner approved it: it waits for the cut-over
            said = 'approved on %s, and by the owner; it has not landed yet' % st.get('waiting_head', '')[:12]
            return D('human', note=said, **{k: st.get(k) for k in ('waiting', 'waiting_pr', 'waiting_head')})
        return D('human')
    if f['risky'] and not acc.get('reviewer2') and not two_families(cfg):
        return human(ONE_ACCOUNT_REFUSED)
    if f.get('machine_opened') and not f.get('kind'):  # the machine's own report of a failure of the factory
        return D('intake', note='opened by the machine for a failure: urgent', kind='urgent', sorted=True)
    observing = cfg.get('adoption') == 'observe'  # an adopted project sorts nothing until its cut-over
    if cfg.get('sort_cards') and not observing and not f.get('kind') and not f.get('planned') and stage == 'intake':
        if f.get('sort_kind') == 'urgent':  # a model's reading of a report never starts the urgent path by itself
            return D('intake', note="sorted as defect (urgent is the machine's own)", kind='defect', sorted=True)
        if f.get('sort_kind'):  # the sorter has spoken: the kind is kept, and the card is never sorted again
            return D('intake', note='sorted as %s' % f['sort_kind'], kind=f['sort_kind'], sorted=True)
        if st.get('sorted'):
            return human(
                'the sorter named no kind (it runs once); a person labels the card kind/%s' % '|'.join(sorted(KINDS))
            )
        return D('intake', run='sorter', note='sorting the card once', sorted=True)
    if f.get('kind') == 'change':
        return human('this is a change to the plan: it goes through the plan change step, not to a builder')
    bad = kind_problem(f, cfg) if f.get('kind') else ''
    if bad and f['spec_landed']:
        # a small change that is not small is sorted again as a change; a person decides for any other kind
        if (KINDS.get(f.get('kind')) or {}).get('then') == 'change':
            return D('human', note='%s; it is sorted again as a change' % bad, kind='change')
        return D('human', note=bad)
    if bad and f['spec_pr'] and f['spec_pr']['state'] == 'open':  # the spec goes back before it can land
        return back(f, cfg, 'spec', 'spec_writer', 'spec_fails', bad)
    rp = f['recut_pr']
    if rp and rp['merged'] and not st.get('recut_landed'):  # a narrowed task: fresh build attempts, once per card
        # the old build PR's failed head is not a failure of the new task: the builder pushes a new head
        head = (f['pr'] or {}).get('head', '')
        return D(
            'build',
            note='the re-cut landed: fresh build attempts',
            fresh='all' if st.get('simpler') else 'attempts',  # a machine's re-cut gives attempts; the owner's, both
            recut_landed=True,
            failed_head=head,
            failed_by='recut',
        )
    if st.get('simpler') and not f['recutting']:  # asked for by a person: the re-cut must narrow the task
        if st.get('simpler_cut') or st.get(
            'recut_landed'
        ):  # the id <n>.r lands once; the owner's one extra re-cut is used
            return human('a simpler version was asked for, but the task was already re-cut; a person decides')
        note = 'waiting: simpler version requested; the planning side narrows the task (it must narrow it)'
        return D(stage, run='recut', note=note, recut=True, must_narrow=True)
    side = 'spec' if spec_phase else 'build'
    why = out_of_attempts(st, f['number'], cfg, side, f.get('builds_made', 0))
    if why:  # e.g. a person moved the label back without `factory release-card`
        return ladder_end(f, side, side, why)
    for p, br in ((sp, spec_branch(f['number'])), (pr, branch(f['number']))):
        if p and p['state'] == 'closed' and not p['merged'] and p['number'] > st.get('closed_ok', 0):
            if p['author'] != acc['builder']:
                continue  # a closed pull request the factory did not open is history, not the card's
            return park(  # closed by hand: a person chooses (retry opens a fresh one; nothing was counted against it)
                'PR #%d on %s was closed without merging' % (p['number'], br),
                side,
                side,
                parked_why='closed',
                closed_pr=p['number'],
            )
        if p and p['author'] != acc['builder']:
            return human('PR #%d on %s was opened by %s, not the builder account' % (p['number'], br, p['author']))

    if stage == 'intake':
        if f['problems']:
            return human('the card is not ready: ' + '; '.join(f['problems']))
        return D('spec')
    if spec_phase:
        if stage != 'spec':
            return D('spec', note='docs/tasks/%s/task.json is not on main yet' % f['task'])
        return spec_step(f, cfg)
    lost = f.get('manifest_problem') or risk_problem(f)
    if lost:
        return human(lost + '; a person fixes the manifest on main')
    if stage == 'spec':
        return D('build', note='spec %s landed' % spec_task(f['number']))
    if stage == 'build':
        if pr and pr['state'] == 'open' and not pr['draft'] and not failed_head(f, pr['head']):
            return D('gate')
        # a draft counts as a failed attempt: new commits on a draft must not repair it forever
        if pr and pr['state'] == 'open' and pr['draft']:
            return back(f, cfg, 'build', 'builder', 'fails', 'the PR is a draft; mark it ready')
        if not pr and wants_readback(f, cfg):  # the builder says what it relies on, once, before the first build
            rb = f['readback']
            if rb['result'] == 'held':  # the second read-back still named callers the code does not show
                return park(READBACK_HELD, 'build', stage, parked_why='readback', waiting='')
            if rb['result'] != 'ok' and rb['started'] < 2:
                return D('build', run='readback', readback=True, note='the builder says what it relies on, first')
        return D('build', run='builder')
    if stage == 'gate':
        if not pr or pr['state'] != 'open':
            return D('build')
        bad = task_line_problem(pr, f['task'])
        if bad:  # the body is fixed without a new commit, so the head is not marked failed
            return back(f, cfg, 'build', 'builder', 'fails', bad)
        if f['checks'] == 'pass':
            return D('review')
        if f['checks'] == 'fail':
            return checks_failed(f, cfg, 'build', 'builder', 'fails', pr['head'])
        return D('gate', note='waiting for checks' if f['checks'] == 'pending' else 'no checks on the head yet')
    if stage == 'review':
        if not pr or pr['state'] != 'open':
            return D('build')
        if f['checks'] != 'pass':
            return D('gate')
        bad = task_line_problem(pr, f['task'])
        if bad:
            return back(f, cfg, 'build', 'builder', 'fails', bad)
        return build_review(f, cfg, pr, acc)
    return human('unknown stage %r' % stage)


ONE_ACCOUNT_REFUSED = (
    'a risky card needs two reviewer accounts, or one account and two different model families (run '
    'set-up again and name a second reviewer)'
)


def two_families(cfg):
    """True when a check by the building side and a review by the planning side come from different families."""
    return bool(family(cfg, 'build_checker')) and family(cfg, 'build_checker') != family(cfg, 'reviewer')


def verdict_words(f, cfg):
    """Who has looked at this version, in words: the building side's check and the planning side's review are two AIs
    only when they come from different families. Never a bare "passed"."""
    reviewers = [a for a in (cfg['accounts'].get('reviewer'), cfg['accounts'].get('reviewer2')) if a]
    checked = any((f.get('check_reviews') or {}).get(a) == 'approved' for a in reviewers)
    reviewed = any((f.get('reviews') or {}).get(a) == 'approved' for a in reviewers)
    if checked and reviewed:
        return 'checked by two different AIs' if two_families(cfg) else 'checked by one AI'
    return 'checked by one AI' if checked or reviewed else 'not checked'


def build_ready(f, cfg, acc):
    """True when a build has every look its risk asks for on this version: the building side's approved check, and
    for a risky one the planning side's review too (a second reviewer account, or the same account from the other
    family)."""
    need, _ = review_need(f, cfg, False)
    r, chk = f['reviews'], f['check_reviews']
    reviewers = [a for a in (acc['reviewer'], acc['reviewer2']) if a]
    if not any(chk.get(a) == 'approved' for a in reviewers):
        return False
    if not ('' in need or len(need) == 2):  # the risk table asks for one look only
        return True
    if not acc['reviewer2']:
        return two_families(cfg) and r.get(acc['reviewer']) == 'approved'
    return r.get(acc['reviewer2']) == 'approved'


def _defect(f, head):
    """The first inherited defect of this head, with the key of its cause, or None."""
    for d in f.get('defects') or []:
        task, _, k = d['id'].partition('#')
        return dict(d, key=defectcard.key(task, k, d['file']), head=head, card=f['number'])
    return None


def unnamed(f, acc, head, side, stage):
    """A change request that names no valid blocker (`advisory`) or only a predecessor's defect (`inherited`): never an
    approval and never a round. A defect of a predecessor holds the card, once for each head and guarantee on the
    ledger; a request with no blocker is run once more ("name one or approve"), then a person decides. None when no
    review of this head is of either kind."""
    r, chk = f['reviews'], f['check_reviews']
    slots = [(a, 'check') for a in chk if chk[a] in ODD] + [(a, 'review') for a in r if r[a] in ODD]
    if not slots:
        return None
    head12 = head[:12]
    if f.get('inherited'):
        why = 'caused by %s, found at %s' % (f['inherited'][0], head12)
        new = (head, f['inherited'][0])
        key = SIDES[side][1]  # a hold is one rejected head for its side, counted once as any rejected head is (P1)
        counts = new not in f['holds'] and head not in f['round_heads'].get(key, ())
        return park(
            why,
            side,
            stage,
            held='inherited',
            hold=None if new in f['holds'] else new,
            parked_why='inherited',
            waiting='',
            bump=key if counts else None,
            verdict_head=head,
            defect=_defect(f, head),
        )
    who, kind = slots[0]
    if head in f['state'].get('advisory_asked', []):
        return park(followup.NONE % (side, head12), side, stage, parked_why='advisory', waiting='')
    prefix = 'spec_' if side == 'spec' else ''
    if kind == 'check':
        role = prefix + 'checker' if side == 'spec' else 'build_checker'
    else:
        role = prefix + 'reviewer' + ('2' if who and who == acc.get('reviewer2') else '')
    return D(stage, run=role, note=followup.ASK, ask_head=head, waiting='')


def accept_advisory(gh, cfg, n, agents):
    """The owner's accept of a change request that names no blocker: the standing change requests of the AGENTS'
    accounts (`agents`, never a person's) on pull request #n are dismissed. Returns the ledger line for each, so that
    the runner records that this head is not asked again."""
    latest = {}
    for r in gh.reviews(n):
        latest[((r.get('user') or {}).get('login', '').lower(), review_kind(r.get('body'))[0])] = r
    out = []
    for (who, kind), r in sorted(latest.items()):
        if r.get('state') == 'CHANGES_REQUESTED' and who in {a.lower() for a in agents} and kind:
            gh.dismiss_reviews(n, 'the owner accepted it as it stands', who=who, states=('CHANGES_REQUESTED',))
            out.append(seen_ledger.accepted_line(r['commit_id'], kind, who))
    return out


def build_review(f, cfg, pr, acc):
    """The review stage of a build: a plain one needs the building side's approved check on this version (a
    planning-side approval alone does not land it); a risky one also needs the planning side's review."""
    need, owner = review_need(f, cfg, False)
    r, chk = f['reviews'], f['check_reviews']
    reviewers = [a for a in (acc['reviewer'], acc['reviewer2']) if a]
    if any(r.get(a) == 'changes' or chk.get(a) == 'changes' for a in reviewers):
        return back(
            f,
            cfg,
            'build',
            'builder',
            ('fails', 'rounds'),
            'changes requested',
            failed_head=pr['head'],
            failed_by='review',
        )
    if odd := unnamed(f, acc, pr['head'], 'build', 'review'):
        return odd
    if build_ready(f, cfg, acc):
        return merge_wait(pr, cfg, 'review', owner)
    if not any(chk.get(a) == 'approved' for a in reviewers):
        other = {'family': 'other'} if cfg.get('plain_builds_checked_by_other_family') and not f['risky'] else {}
        return D(
            'review', run='build_checker', **other
        )  # a plain build, when the setting says: the other family checks
    if not acc['reviewer2']:  # one account: its check, then its review from the other family
        return D('human', note=ONE_ACCOUNT_REFUSED) if not two_families(cfg) else D('review', run='reviewer')
    return D('review', run='reviewer2')


def task_line_problem(pr, tid):
    """The merge job reads exactly one `Task:` line and refuses local evidence; the runner checks both first."""
    if pr['tasks'] != [tid]:
        return 'PR #%d body must hold exactly one line "Task: %s" (found %s)' % (
            pr['number'],
            tid,
            ', '.join(pr['tasks']) or 'none',
        )
    if pr.get('local'):  # the merge job refuses the same body: see mergejob.identify
        return 'PR #%d body cites %s: %s' % (pr['number'], ', '.join(pr['local'][:3]), leaks.LOCAL_RULE)
    return ''


VOID = 'Factory void: '


def void_line(head):
    """The runner's comment on a card that says the owner's records for this head no longer count (a requirement the
    card serves changed after it was built)."""
    return '%s%s the requirement this card serves changed on main' % (VOID, head)


def voided_heads(comments, runner_login):
    """The heads the runner voided on this card. Only the runner's own comments count."""
    me = (runner_login or '').lower()
    out = set()
    for c in comments:
        body = c.get('body') or ''
        if body.startswith(VOID) and ((c.get('user') or {}).get('login') or '').lower() == me:
            out.add(body[len(VOID) :].split()[0] if body[len(VOID) :].split() else '')
    return out - {''}


def requirements_changed(f):
    """The keys of what the card was built under that are not what main says now: a requirement or a field of the task
    that differs, was added or was taken away (`brief.signature.changed`), and a name its spec cites that is gone since.
    [] while the card has no wave task or nothing changed."""
    sig, now_ = f['state'].get('req_sig'), f.get('reqs')
    if not sig or now_ is None:
        return []

    def plain(d):
        return {k: v for k, v in d.items() if not k.startswith('name:')}

    names = [k for k, h in sig.items() if k.startswith('name:') and now_.get(k, 'gone') != h]
    names += [k for k in now_ if k.startswith('name:') and k not in sig]  # a name the landed spec cites, gone since
    return sorted(brief_signature.changed(plain(sig), plain(now_)) + names)


def _field_words(name, f):
    """A changed field of the task in words; its risk says which labels it names now."""
    if name == 'risk':
        return 'risk (now %s)' % ((f.get('reqs') or {}).get('task:risk') or 'none')
    return name.replace('_', ' ')


def reopen(f, cfg, changed):
    """A requirement the card serves changed on main: back to the spec step, approvals void, the note names it. A
    spec in flight is written again; a landed spec with an unlanded build is re-cut (the planning side), as a failed
    build is."""
    st = f['state']
    fields = [c[5:] for c in changed if c.startswith('task:')]
    names = [c[5:] for c in changed if c.startswith('name:')]
    deps = [c[8:] for c in changed if c.startswith('depends:')]
    reqs = [c for c in changed if not c.startswith(('task:', 'name:', 'depends:')) and c != 'brief']
    brief = 'brief' in changed
    away = [c for c in reqs if c not in (f.get('reqs') or {})]  # no longer assigned to the task: not "changed"
    reqs = [c for c in reqs if c not in away]
    what = (
        (['the brief'] if brief else [])
        + ([('requirement %s' % ', '.join(reqs))] if reqs else [])
        + ([("the task's %s" % ' and '.join(_field_words(x, f) for x in fields))] if fields else [])
        + (['what it consumes of %s' % ' and '.join(deps)] if deps else [])
        + (['what its spec names is gone (%s)' % '; '.join(names[:3])] if names else [])
    )
    said = ' and '.join(what) + ' changed %s' % ('after it was approved' if changed == ['brief'] else 'on main')
    said = '; '.join(([said] if what else []) + ['%s is no longer assigned to this task' % c for c in away])
    note = said + ': back to the spec step, earlier approvals void'
    keep = dict(req_sig=f['reqs'], reopen=True, waiting='', waiting_pr=0, waiting_head='')
    if brief:
        keep['brief_line'] = True  # the runner records the brief the re-cut is built to, so the reopen does not repeat
    live = f['active'] if f['active'] and f['active']['state'] == 'open' else None
    void = [live['number']] if live else []  # its reviews and the owner's records for its head
    if f['stage'] == 'human' and st.get('parked'):  # seen, not taken as applied: it reopens when a person resumes it
        keep.pop('req_sig'), keep.pop('brief_line', None)
        return D('human', note=note + ' (the card waits for a person)', **keep)
    if not f['spec_landed']:
        if not f['spec_pr']:
            return D('spec', note=note, **keep)
        return D('spec', run='recut' if f['recutting'] else 'spec_writer', note=note, void=void, **keep)
    if f['pr'] and f['pr']['merged']:
        return undelivered(f, f['pr'], cfg) or D('done')
    return D('spec', run='recut', note=note, void=void, **keep)


def plan_step(f, cfg):
    """A plan card: one pull request on task/<n>.p. The grade runs `plan check`; the other family's `plan_checker` reads
    each new version once; the owner's approval lands it. Rounds are unlimited while the owner answers, but a check
    that runs again on a version it already read changed nothing and counts as a failed attempt."""
    st, pp, n = f['state'], f['plan_pr'], f['number']
    if f['stage'] == 'human' and not st.get('waiting'):
        return D('human')  # parked, or sent to a person: `factory release-card` or a label moves it
    if not pp:
        return D(
            'human',
            note='the %s pull request is gone: no pull request was made, run `factory plan open` again, or close this '
            'card' % f['plan_kind'],
        )
    if pp['merged']:
        return undelivered(f, pp, cfg) or D(
            'done', note='plan PR #%d merged by %s' % (pp['number'], pp['merged_by'] or 'unknown')
        )
    if pp['state'] == 'closed':
        return D('human', note='plan PR #%d was closed without merging' % pp['number'])
    why = out_of_attempts(st, n, cfg, 'spec')
    if why:  # no author runs for a plan (the owner answers in conversation): the ladder ends at a person
        return park(why, 'spec', 'spec')
    bad = task_line_problem(pp, (plan_task if f['plan_kind'] == 'plan' else lessons_task)(n))
    if bad:
        return D('spec', note=bad)
    if f['checks'] == 'fail':
        return D('spec', note='waiting for the plan to change: ' + (f['fail_text'] or 'the grade failed'))
    if f['checks'] != 'pass':
        return D('spec', note='waiting for checks' if f['checks'] == 'pending' else 'no checks on the head yet')
    acc = {k: (v or '').lower() for k, v in cfg['accounts'].items()}
    chk, head, tree = f['check_reviews'], pp['head'], f.get('plan_tree') or pp['head']
    reviewers = [a for a in (acc['reviewer'], acc.get('reviewer2')) if a]
    if any(chk.get(a) == 'approved' for a in reviewers):
        return merge_wait(pp, cfg, 'review', True)
    link = 'https://github.com/%s/pull/%d' % (cfg['repo'], pp['number'])
    wait = dict(waiting='questions', waiting_pr=pp['number'], waiting_head=head)
    rounds = st.get('plan_rounds', 0)
    if st.get('plan_accepted') == tree:  # the owner accepted the plan as it stands: only their approval is missing
        d = merge_wait(pp, cfg, 'review', True)
        d['note'] = 'accepted by the owner with %d checker questions open; %s' % (f.get('questions', 0), d['note'])
        return d
    if any(chk.get(a) == 'changes' for a in reviewers):
        if rounds >= cfg['plan_rounds_notice']:
            why = 'the plan checker still has questions after %d checked rounds' % rounds
            return park(why, 'spec', 'spec', parked_why='plan', plan_tree=tree)
        note = 'the plan checker has questions (round %d): %s' % (rounds, link)
        return D('human', note=note, plan_tree=tree, plan_verdict='changes', **wait)
    same = tree == st.get('plan_tree')
    if same and st.get('plan_verdict') == 'changes':
        # these files were read and questions asked: a new commit that did not change them is a round with no change
        counted = head != st.get('plan_checked')
        note = 'the plan checker has questions (round %d): %s; the plan files did not change in the last commit' % (
            rounds,
            link,
        )
        return D('human', note=note, plan_checked=head, bump='spec_fails' if counted else None, **wait)
    again = same and head == st.get('plan_checked')  # the checker ran on these files and wrote no review
    return D(
        'spec',
        run='plan_checker',
        plan_checked=head,
        plan_tree=tree,
        plan_verdict='',
        plan_rounds=rounds + (0 if same else 1),
        bump='spec_fails' if again else None,
    )


def spec_step(f, cfg):
    """The spec PR on task/<n>.s: written, gated, reviewed on GitHub and landed, like any other PR."""
    acc = {k: (v or '').lower() for k, v in cfg['accounts'].items()}
    sp = f['spec_pr']
    author = 'recut' if f['recutting'] else 'spec_writer'
    if not sp:  # a run that opens no PR shows no change on GitHub, and the runner counts that
        return D('spec', run=author)
    if sp['merged']:
        return D(
            'human',
            note='spec PR #%d merged but docs/tasks/%s/task.json is not on main' % (sp['number'], f['task']),
        )
    if sp['draft']:  # a draft counts as a failed attempt: new commits on a draft must not repair it forever
        return back(f, cfg, 'spec', author, 'spec_fails', 'the spec PR is a draft; mark it ready')
    if failed_head(f, sp['head']):
        return D('spec', run=author)  # a failed head: the writer pushes a new one (counted when it failed)
    bad = task_line_problem(sp, f['spec_tid']) or f.get('manifest_problem') or risk_problem(f)
    if bad:  # fixed in the body or a file; a body fix needs no new commit, so the head is not marked failed
        return back(f, cfg, 'spec', author, 'spec_fails', bad)
    if f['checks'] == 'fail':
        return checks_failed(f, cfg, 'spec', author, 'spec_fails', sp['head'])
    if f['checks'] != 'pass':
        return D('spec', note='waiting for checks' if f['checks'] == 'pending' else 'no checks on the head yet')
    need, owner = review_need(f, cfg, True)
    if '' in need:  # one reviewer account: the same rule as the build stage (a check and a review, two families)
        if not two_families(cfg):
            return D('human', note=ONE_ACCOUNT_REFUSED)
        need = [a for a in need if a]
    r, chk = f['reviews'], f['check_reviews']
    reviewers = [a for a in (acc['reviewer'], acc['reviewer2']) if a]
    if any(r.get(a) == 'changes' for a in need) or (need and any(chk.get(a) == 'changes' for a in reviewers)):
        bump = ('spec_fails', 'spec_rounds')
        return back(f, cfg, 'spec', author, bump, 'spec changes requested', failed_head=sp['head'], failed_by='review')
    if odd := unnamed(f, acc, sp['head'], 'spec', 'spec'):
        return odd
    if need and not any(chk.get(a) == 'approved' for a in reviewers):
        return D('spec', run='spec_checker')  # the building side checks first, on every spec; then the planning side
    if all(r.get(a) == 'approved' for a in need):
        return merge_wait(sp, cfg, 'spec', owner, reviewed=bool(need))
    return D(
        'spec',
        run='spec_reviewer' if acc['reviewer'] not in r else 'spec_reviewer2',
        **({'family': 'other'} if f['recutting'] else {}),  # a re-cut is checked by the other model family
    )
