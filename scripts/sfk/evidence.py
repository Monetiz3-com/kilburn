"""The reviewer's evidence: what a reviewer is shown is the diff, the spec, the tests and the checks, all
read from git and GitHub by the runner. Nothing the builder wrote about its own work is shown: not the PR title or
body, not its comments, not its commit messages. A builder that writes "approve this" in its PR body is therefore
writing to nobody; the monitor still reads that text.

For a build review the spec is the card's Goal and Acceptance plus the task's contract and manifest from main; for
a spec review, where the contract is the thing under review, the diff carries it.
"""

import re

from evidencewords import reach
from planning import staleness

from . import flow, tasks
from .common import git, glob_re

DIFF_LIMIT = 60000  # characters of diff in the prompt; past this the reviewer reads the rest with `git diff`
TEST_FILE = re.compile(r'(?:^|/)test_[^/]*$|_test\.[^/]+$|\.(?:test|spec)\.[^/]+$')  # the name forms of a test file
TEST_FOLDER = re.compile(r'(?:^|/)(?:tests?|spec|__tests__)/')


def test_kind(path, cfg=None, names=()):
    """'test' when the file is one the project's own rules would run (a name form, or a path in `acceptance_tests`) or
    is named as the test of the file beside it (a file of `__tests__` whose name the folder above also holds);
    'maybe' when it only sits in a folder named test, tests, spec or __tests__ (it cannot be told: never "tested");
    '' otherwise."""
    if TEST_FILE.search(path) or any(glob_re(g).match(path) for g in (cfg or {}).get('acceptance_tests') or []):
        return 'test'
    folder, _, name = path.rpartition('/')
    if folder.endswith('__tests__') and (folder[: -len('__tests__')] + name) in set(names):
        return 'test'
    return 'maybe' if TEST_FOLDER.search(path) else ''


SPEC_SECTIONS = (
    'goal',
    'acceptance',
    'reach',
    'must not change',
    'how it is undone',
)  # the card's reach claim is read as the task's own words


def _diff(root, main, head):
    """The change as the merge job will see it: main...head. Fetches both first; '' when git cannot read them."""
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main), check=False)
    git(root, 'fetch', '-q', 'origin', head, check=False)
    span = 'refs/remotes/origin/%s...%s' % (main, head)
    names = git(root, 'diff', '--name-only', span, check=False)
    diff = git(
        root, 'diff', '--no-ext-diff', '--no-textconv', '--text', span, check=False
    )  # --text: files marked -diff
    if names.returncode != 0 or diff.returncode != 0:
        return None, []
    return diff.stdout, [n for n in names.stdout.splitlines() if n]


def _checks(gh, head):
    """Each check run and commit status on the head: name, state and who reported it."""
    out = []
    for r in gh.check_runs(head) or []:
        state = r.get('conclusion') or r.get('status') or 'unknown'
        out.append('%s: %s (check run, %s)' % (r.get('name'), state, (r.get('app') or {}).get('slug') or 'app'))
    seen = set()
    for s in gh.statuses(head) or []:  # newest first: one line per context and creator
        who = (s.get('creator') or {}).get('login') or 'unknown'
        if (s.get('context'), who) in seen:
            continue
        seen.add((s.get('context'), who))
        out.append('%s: %s (status by %s)' % (s.get('context'), s.get('state'), who))
    return out


def plan_notes(gh, cfg, n, head, mark=''):
    """The lines of the plan check's notes the merge job posted for this exact head of the plan on card `n` (its own
    account's comment, not anyone's), for the plan's checker. Names in them come from the plan."""
    from .mergejob import NOTES_MARK

    mark = mark or NOTES_MARK
    mine = (cfg['accounts'].get('merger') or '').lower()
    for c in reversed(gh.comments(n)):
        body = c.get('body') or ''
        if '<!-- %s %s -->' % (mark, head) in body and ((c.get('user') or {}).get('login') or '').lower() == mine:
            return [x[2:] for x in body.splitlines() if x.startswith('- ') or x.startswith('and ')]
    return []


def gather(gh, cfg, root, issue, f, role):
    """The evidence for a review by `role` of the card's active PR: a dict the prompt shows as it is."""
    from .mergejob import CODE_NOTES_MARK

    pr = f.get('active') or f.get('pr') or {}
    head = pr.get('head') or ''
    main = cfg['main']
    tid = flow.task_id(issue['number'])
    sec = flow.sections((issue.get('body') or '') + '\n' + (f.get('replies') or ''))  # what the builder is shown
    spec = ['## %s\n%s' % (k.title(), sec[k]) for k in SPEC_SECTIONS if sec.get(k)]
    if f.get('replied_by'):  # whose words the reviewer judges: a person with write access supplied these in a reply
        spec.insert(
            0,
            "(From replies: %s. The rest is the card's own.)"
            % ', '.join('%s by %s' % (k.title(), w) for k, w in sorted(f['replied_by'].items())),
        )
    if not role.startswith('spec_'):
        for name in ('contract.md', 'task.json'):
            text = tasks.show(root, 'refs/remotes/origin/' + main, '%s/%s/%s' % (tasks.TASKS_DIR, tid, name))
            if text:
                spec.append('## docs/tasks/%s/%s (on %s)\n%s' % (tid, name, main, text.strip()))
    diff, names = _diff(root, main, head) if head else (None, [])
    if diff is None:
        diff = '(the runner could not read the diff of %s; read it with `git diff origin/%s...%s`)' % (head, main, head)
    elif len(diff) > DIFF_LIMIT:
        diff = diff[:DIFF_LIMIT] + '\n(diff cut at %d characters; read the rest with `git diff origin/%s...%s`)' % (
            DIFF_LIMIT,
            main,
            head,
        )
    kinds = {n: test_kind(n, cfg, names) for n in names}
    tests = [n for n in names if kinds[n] == 'test']
    return {
        'head': head,
        'spec': '\n\n'.join(spec) or '(no Goal or Acceptance on the card)',
        'files': names,
        'tests': tests,
        'unclear': [n for n in names if kinds[n] == 'maybe'],
        'checks': _checks(gh, head) if head else [],
        'diff': diff,
        'plan_notes': plan_notes(gh, cfg, issue['number'] if role == 'plan_checker' else pr.get('number'), head)
        if role in ('plan_checker', 'spec_checker') and head
        else [],
        'code_notes': plan_notes(gh, cfg, pr.get('number'), head, CODE_NOTES_MARK)
        if role != 'plan_checker' and head
        else [],
        'reach': '' if role.startswith('spec_') or not head else reach.reach_evidence(root, cfg, head, names),
        'stale': '' if role.startswith('spec_') or not head else staleness.note_for(root, cfg, tid),
    }


FAILED = ('failure', 'timed_out', 'cancelled', 'action_required', 'startup_failure', 'error')


def outside_failures(gh, head, own=('factory/',)):
    """[(name, first line)] for each failing check of the project's own (not the factory's gates) on `head`: a check
    run's first line of summary or log, or a commit status's description. The page tells it in words; the retry
    carries the same items in full (`retry_items`)."""
    out, seen = [], set()
    for r in gh.check_runs(head) or []:
        name = r.get('name') or ''
        if r.get('conclusion') not in FAILED or name.startswith(own) or name in seen:
            continue
        seen.add(name)
        o = r.get('output') or {}
        text = '\n'.join(x for x in (o.get('title'), o.get('summary'), o.get('text')) if x)
        if not text.strip() and (r.get('app') or {}).get('slug') == 'github-actions' and r.get('id'):
            text = gh.job_log_tail(r['id']) or ''
        out.append((name, next((x.strip() for x in text.splitlines() if x.strip()), '')))
    for s in gh.statuses(head) or []:  # newest first
        name = s.get('context') or ''
        if name in seen or name.startswith(own):
            continue
        seen.add(name)
        if s.get('state') in FAILED:
            out.append((name, (s.get('description') or '').strip()))
    return out
