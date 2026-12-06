"""status: where every card is and why it waits. health: does finished work land on main (the LAND ON MAIN rule).
Each reading has a limit; any reading over its limit, or any reading that cannot be taken, fails."""

import json
import re
from datetime import datetime, timezone

from sfk import flow
from sfk.common import FactoryError, fmt, git, merge_halted, now

NON_PRODUCT = ('docs/', '.github/', '.factory/')
CUSTODY = ('wip/', 'review/', 'task/')
DISPOSITIONS = '.factory/dispositions.json'  # on main: {"refs": {"<branch>": "<why it never needs a PR>"}}
NEVER_MERGE = re.compile(r'(?i)\b(?:never[- ]merge|do[- ]not[- ]merge|ci[- ]only)\b')
PATH_TO_MAIN = re.compile(r'(?i)\bpath to main\b|\blands? (?:via|after|with) #\d+')
DECISION = 'decision'  # issue label: a design choice that blocks a build
DEFAULT_LINE = re.compile(r'(?im)^default:[ \t]*\S')
PR_MAX_AGE = 2 * 86400
PR_MAX_LINES = 400
DECISION_DUE = 86400
PRUNE_AFTER = 7 * 86400
LIMITS = {
    'days_since_merge_to_main': 2,
    'never_merge_prs': 0,
    'stale_drafts': 0,
    'prs_with_no_path_to_main': 0,
    'custody_refs_without_pr': 0,
    'unpushed_commits_over_2h': 0,
    'open_prs_over_2_days': 0,
    'prs_over_400_lines': 0,
    'decisions_past_deadline': 0,
    'decisions_without_default': 0,
    'merged_branches_not_pruned': 0,
}


def status(gh, cfg, out=print, root=None):
    from sfk import runner

    me = gh.login()
    reqs, consumed = (runner.reqs_reader(root, cfg), runner.consumed_reader(root, cfg)) if root else (None, None)
    rows = []
    for issue in gh.issues(cfg['label']):
        f = flow.facts(gh, cfg, issue, me, reqs=reqs, consumed=consumed)  # the runner's own reading of the plan
        d = flow.decide(f, cfg)
        pr = next((x for x in (f['pr'], f['spec_pr'], f['plan_pr']) if x and x.get('state', 'open') == 'open'), f['pr'])
        rows.append(
            (
                issue['number'],
                f['stage'],
                ('#%d' % pr['number']) if pr else '-',
                f['checks'],
                ','.join(
                    ['%s:%s' % kv for kv in sorted(f['reviews'].items())]
                    + ['check %s:%s' % kv for kv in sorted((f.get('check_reviews') or {}).items())]
                )
                or '-',
                flow.waiting_text(f['state'])
                or (d['note'] or d['run'] or '')
                + ('; re-cut: ' + flow.recut_answer(f) if flow.recut_answer(f) else ''),
            )
        )
    out('%-6s %-7s %-6s %-8s %-30s %s' % ('card', 'stage', 'pr', 'checks', 'reviews', 'next'))
    for r in rows:
        out('#%-5d %-7s %-6s %-8s %-30s %s' % r)
    from management import waiting

    for line in waiting.lines(gh, cfg, root) if root else ():  # the page cut nothing from the terminal
        out(line)
    from sfk import queue

    for key, why in sorted(queue.waiting_reasons(root, cfg, gh).items()) if root else ():
        out('%s: %s' % (key, why))  # why each task that waits waits
    return rows


def is_product(path):
    return not path.startswith(NON_PRODUCT) and not path.endswith('.md')


def _ts(text):
    return datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp() if text else None


def local_readings(root, main, t, cfg=None):
    """Readings from git alone. Remote-tracking refs are refreshed first, so a deleted branch is not counted."""
    git(root, 'fetch', '-q', '--prune', 'origin')
    log = git(root, 'log', 'refs/remotes/origin/' + main, '--first-parent', '--format=@%ct', '--name-only').stdout
    merge, product, stamp = None, None, None
    for ln in log.splitlines():
        if ln.startswith('@'):
            stamp = int(ln[1:])
            merge = merge or stamp
        elif ln.strip() and is_product(ln.strip()) and product is None:
            product = stamp
    old = [
        ln.split()[0]
        for ln in git(root, 'log', '--branches', '--not', '--remotes', '--format=%h %ct').stdout.splitlines()
        if t - int(ln.split()[1]) > 2 * 3600
    ]
    refs = []
    from adoption import adopt

    adopted = cfg is not None and cfg.get('project') == 'existing'  # its old team's branches are not the factory's
    for ln in git(
        root, 'for-each-ref', 'refs/remotes/origin', '--format=%(refname:short)\t%(committerdate:unix)\t%(authorname)'
    ).stdout.splitlines():
        name, ct, who = ln.rsplit('\t', 2)
        name = name[len('origin/') :]
        if adopted and who.lower() not in adopt.accounts(cfg):
            continue
        if name.startswith(CUSTODY) and t - int(ct) > 24 * 3600:
            refs.append(name)
    raw = git(root, 'show', 'refs/remotes/origin/%s:%s' % (main, DISPOSITIONS), check=False)
    try:
        disposed = (json.loads(raw.stdout) if raw.returncode == 0 else {}).get('refs') or {}
    except (ValueError, AttributeError):
        raise FactoryError('%s on %s is not a JSON object with "refs"' % (DISPOSITIONS, main)) from None
    if not isinstance(disposed, dict):  # a string or list would exempt branches by substring or crash
        raise FactoryError('%s on %s: "refs" must map branch names to reasons' % (DISPOSITIONS, main))
    branches = set()  # the remote's own heads: a narrowed fetch (single-branch clone) leaves no tracking refs to read
    for ln in git(root, 'ls-remote', '--heads', 'origin').stdout.splitlines():
        name = ln.split('\t', 1)[-1][len('refs/heads/') :]
        if name not in (main, 'HEAD', '') and name not in disposed:
            branches.add(name)
    return {
        'remote_branches': branches,
        'days_since_merge_to_main': round((t - merge) / 86400.0, 1) if merge else None,
        'days_since_product_change_on_main': round((t - product) / 86400.0, 1) if product else None,
        'unpushed_commits_over_2h': old,
        'custody_refs_older_than_24h': [r for r in refs if r not in disposed],
    }


def _older(stamp, t, limit):
    """A missing or malformed time cannot be read, so it counts as over the limit."""
    try:
        ts = _ts(stamp) if isinstance(stamp, str) else None
    except ValueError:
        ts = None
    return ts is None or t - ts > limit


def _count(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def _rows(value, what):
    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
        raise FactoryError('%s could not be read' % what)
    return value


def own_branch(pr):
    """The PR's branch name when it lives in this repository (a fork's branch of the same name is another branch)."""
    head, base = pr.get('head') or {}, pr.get('base') or {}
    mine, theirs = (head.get('repo') or {}).get('full_name'), (base.get('repo') or {}).get('full_name')
    return head.get('ref') if mine and mine == theirs else None


def github_readings(gh, main, t, branches=(), cfg=None):
    every = _rows(gh.open_prs(strict=True), 'the open pull requests')
    from adoption import adopt

    def ours(pr):
        return cfg is None or adopt.created_by_factory(pr, cfg, gh.login(), gh)

    prs = [pr for pr in every if ours(pr)]  # a project being adopted has the old process's pull requests: not counted
    if any(not isinstance(pr.get('number'), int) or isinstance(pr.get('number'), bool) for pr in prs):
        raise FactoryError('an open pull request could not be read')
    never, stale, pathless, old, big = [], [], [], [], []
    sizes = gh.open_pr_sizes()
    for pr in prs:
        if _older(pr.get('created_at'), t, PR_MAX_AGE):
            old.append(pr['number'])
        try:
            full = sizes.get(pr['number']) or gh.pr(pr['number'])  # the batch first: not a read for each
        except (FactoryError, ValueError):  # ValueError: a malformed JSON answer
            full = None  # a failed detail read counts as over the limit, like an unreadable one
        full = full if isinstance(full, dict) else {}  # an unreadable PR counts as over the limit
        size = (_count(full.get('additions')), _count(full.get('deletions')))
        if None in size or sum(size) > PR_MAX_LINES:
            big.append(pr['number'])
        labels = ' '.join(lb.get('name', '') for lb in pr.get('labels') or [])
        if NEVER_MERGE.search(pr.get('title') or '') or NEVER_MERGE.search(labels):
            never.append(pr['number'])
        if pr.get('draft') and _older(pr.get('updated_at'), t, 48 * 3600):
            stale.append(pr['number'])
        if (pr.get('base') or {}).get('ref') != main and not PATH_TO_MAIN.search(pr.get('body') or ''):
            pathless.append(pr['number'])
    late, nodefault = [], []
    mine = adopt.accounts(cfg, gh.login()) | {str(o).lower() for o in cfg.get('owners') or []} if cfg else None
    for issue in _rows(gh.issues(DECISION), 'the decision issues'):
        if not isinstance(issue.get('number'), int) or not isinstance(issue.get('body') or '', str):
            raise FactoryError('a decision issue could not be read')
        if mine is not None and ((issue.get('user') or {}).get('login') or '').lower() not in mine:
            continue  # the old process's decision issue: its team's to answer, not the factory's deadline
        if _older(issue.get('created_at'), t, DECISION_DUE):
            late.append(issue['number'])
        if not DEFAULT_LINE.search(issue.get('body') or ''):
            nodefault.append(issue['number'])
    open_heads = {own_branch(p) for p in every} - {None}  # a branch anyone has a pull request on is not left over
    merges = {}  # each branch still on the remote -> the merge times of its PRs into main
    for pr in _rows(gh.merged_prs(), 'the merged pull requests'):
        ref = own_branch(pr)
        if (pr.get('base') or {}).get('ref') != main or ref not in branches or ref in open_heads or not ours(pr):
            continue
        merges.setdefault(ref, []).append(pr.get('merged_at'))
    # overdue when its latest merge is over 7 days old: a branch name reused and merged again is aged from that
    # merge; a merge time that cannot be read fails the branch, so a later readable merge cannot hide it
    left = [
        ref
        for ref, times in merges.items()
        if any(_older(m, t, float('inf')) for m in times) or all(_older(m, t, PRUNE_AFTER) for m in times)
    ]
    return {
        'merged_branches_not_pruned': sorted(set(left)),
        'never_merge_prs': never,
        'stale_drafts': stale,
        'prs_with_no_path_to_main': pathless,
        'open_prs_over_2_days': old,
        'prs_over_400_lines': big,
        'decisions_past_deadline': late,
        'decisions_without_default': nodefault,
    }, gh.pr_heads()


def readings(root, main='main', gh=None, cfg=None):
    """Every LAND ON MAIN reading with its limit. Without GitHub (no repo configured) the PR readings cannot be
    taken, and health fails rather than report a clean result it did not check."""
    t = now().timestamp()
    r = local_readings(root, main, t, cfg)
    if gh is None:
        r['github'] = 'not read: the repository is not set yet, so run set-up'
        heads = None
        r.pop('remote_branches')
    else:
        more, heads = github_readings(gh, main, t, r.pop('remote_branches'), cfg)
        r.update(more)
        r['github'] = 'read'
    r['custody_refs_without_pr'] = (
        [x for x in r.pop('custody_refs_older_than_24h') if x not in heads] if heads is not None else None
    )
    r['merge_job_halted'] = merge_halted(root)
    failing = ['merge_job_halted'] if r['merge_job_halted'] else []  # K1-3: main's tree is not the graded one
    for key, limit in LIMITS.items():
        v = r.get(key)
        n = len(v) if isinstance(v, list) else v
        if n is None or n > limit or (key == 'days_since_merge_to_main' and n >= limit):
            failing.append(key)
    r.update(at=fmt(now()), limits=LIMITS, failing=failing, ok=not failing)
    return r
