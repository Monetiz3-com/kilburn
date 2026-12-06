"""The card, the branch and the pull request of a plan (or lessons, or pack) change, and what is done when GitHub's
answer is lost between them. A card that was made and has no record of a pull request (the run stopped, or the answer
was lost) is kept and taken on by the next run: never closed on a guess, never made twice."""

import os
from pathlib import Path

from sfk import flow
from sfk.common import FactoryError, git, push_to, run

OPENED = '<!-- factory-opened'


def waits(number, ref):
    return (
        'this plan change waits: plan pull request #%s (%s) is still open. Your edits stay as they are; '
        'run `factory plan open` again once that one has landed or been closed' % (number, ref)
    )


def kept_card(gh, cfg, kind):
    """The newest open card of this kind that the kit's own accounts made and that has no record of a pull request
    (anyone can label an issue: a stranger's card is never taken on), or None."""
    ours = {gh.login().lower(), *((cfg['accounts'].get(k) or '').lower() for k in ('merger', 'runner'))} - {''}
    want = flow.PLAN_LABEL if kind == 'plan' else 'lessons'
    for c in sorted(gh.issues_all(cfg['label']), key=lambda c: -c['number']):
        who = ((c.get('user') or {}).get('login') or '').lower()
        if (c.get('state') or 'open') == 'open' and want in flow.label_names(c) and who in ours:
            comments = gh.comments(c['number'])  # a record counts only from the kit's own accounts, as the card does
            if not any(
                OPENED in (x.get('body') or '') and (x.get('user') or {}).get('login', '').lower() in ours
                for x in comments
            ):
                return c
    return None


def branch_of(kind, n):
    return flow.plan_branch(n) if kind == 'plan' else flow.lessons_branch(n)


def look(gh, br):
    """('found', the open pull request on `br`), ('none', None), or ('unknown', None) when the lookup itself failed."""
    try:
        return next((('found', p) for p in gh.prs_for_branch(br) if p.get('state') == 'open'), ('none', None))
    except FactoryError:
        return 'unknown', None


def ours(gh, pr, n):
    """The kit's own pull request for card n: made by the builder account, and it says it is part of the card."""
    return ((pr.get('user') or {}).get('login') or '').lower() == gh.login().lower() and 'Part of #%d' % n in (
        pr.get('body') or ''
    )


def same_tree(root, br, tmp):
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (br, br), check=False)
    there = git(root, 'rev-parse', '-q', '--verify', 'refs/remotes/origin/%s^{tree}' % br, check=False).stdout.strip()
    return bool(there) and there == git(root, 'rev-parse', tmp + '^{tree}').stdout.strip()


def unknown(n, again, why=''):
    return FactoryError(
        'the pull request may or may not have been opened%s; card #%d is kept and your files are as you left them: run '
        '%s again and it takes the pull request on if it is there' % (' (%s)' % why if why else '', n, again)
    )


def recorded(gh, n, pr, br, out):
    gh.comment(n, 'Factory: opened pull request #%d for this card.\n\n%s %d -->' % (pr['number'], OPENED, pr['number']))
    out('opened card #%d and pull request #%d on %s' % (n, pr['number'], br))
    return n, pr['number']


def take_on(gh, kind, kept, out):
    """Nothing is changed in the working folder and a card was kept: its pull request, if the kit made it, is taken on
    (its files are already on that branch). None when there is none to take on."""
    n = kept['number']
    br = branch_of(kind, n)
    state, pr = look(gh, br)
    if state == 'unknown':
        raise unknown(n, '`factory plan open`')
    return recorded(gh, n, pr, br, out) if state == 'found' and ours(gh, pr, n) else None


def tree_with(root, tree, changes):
    """The tree `tree` with `changes` ({path: (mode, blob) or None to remove}) applied, made with git's plumbing and no
    index: the id of the new tree, or '' when nothing is left in it."""
    rows = {}
    for line in git(root, 'ls-tree', '-z', tree).stdout.split('\0') if tree else []:
        head, _, name = line.partition('\t')
        if name:
            rows[name] = head.split()
    below = {}
    for path, change in changes.items():
        top, _, rest = path.partition('/')
        if rest:
            below.setdefault(top, {})[rest] = change
        elif change:
            rows[top] = [change[0], 'blob', change[1]]
        else:
            rows.pop(top, None)
    for top, inner in below.items():
        old = rows.get(top)
        made = tree_with(root, old[2] if old and old[1] == 'tree' else '', inner)
        rows.pop(top, None) if not made else rows.update({top: ['040000', 'tree', made]})
    if not rows:
        return ''
    text = ''.join('%s %s %s\t%s\0' % (m, t, sha, name) for name, (m, t, sha) in sorted(rows.items()))
    made = run(['git', '-C', str(root), 'mktree', '-z'], stdin=text)
    if made.returncode:
        raise FactoryError('git could not prepare the change: %s' % made.stderr.strip()[:200])
    return made.stdout.strip()


def commit_of(root, files, message):
    """A commit holding `files` as they are in the working folder, on top of HEAD, made without touching the owner's
    branch, index or files, so a stop at any moment leaves nothing to clean up."""
    changes = {}
    for name in files:
        path = Path(root, name)
        if path.is_symlink():
            blob = run(['git', '-C', str(root), 'hash-object', '-w', '--stdin'], stdin=os.readlink(path)).stdout.strip()
            changes[name] = ('120000', blob)
        elif path.is_file():
            blob = git(root, 'hash-object', '-w', '--', str(path)).stdout.strip()
            changes[name] = ('100755' if os.access(path, os.X_OK) else '100644', blob)
        else:
            changes[name] = None
    tree = tree_with(root, git(root, 'rev-parse', 'HEAD^{tree}').stdout.strip(), changes)
    return git(root, 'commit-tree', tree, '-p', 'HEAD', '-m', message).stdout.strip()


def put_away(root, files):
    """The change lives on the pull request's branch now: the working folder goes back to before the edit."""
    for name in files:
        if git(root, 'cat-file', '-e', 'HEAD:' + name, check=False).returncode == 0:
            git(root, 'restore', '--source=HEAD', '--staged', '--worktree', '--', name, check=False)
        else:
            git(root, 'rm', '-q', '--cached', '--ignore-unmatch', '--', name, check=False)
            Path(root, name).unlink(missing_ok=True)


def open_pull_request(root, cfg, gh, kind, files, out, again, note, kept):
    """The card (the kept one, or a new one), the branch and the pull request for `files`: (card, pull request)."""
    from sfk.plan import PRD, REQUIREMENT

    main = cfg['main']
    body = '## Goal\nApprove this %s change.\n\n## Acceptance\n- the checks pass\n- the owner approves it\n' % kind
    lead = next((f for f in files if f in (PRD, REQUIREMENT)), None) or next(  # the plan's own files name the card
        (f for f in files if not f.startswith(('docs/history/', 'docs/plan/functional/'))), files[0]
    )
    n = (kept or {}).get('number') or gh.create_issue(
        '%s: %s%s' % (kind.title(), lead, ' and %d more' % (len(files) - 1) if len(files) > 1 else ''),
        body + ('\n' + note + '\n' if note else ''),
        [cfg['label'], flow.PLAN_LABEL if kind == 'plan' else 'lessons'],  # a pack change takes the lessons path
    )['number']
    br = branch_of(kind, n)
    tid = flow.plan_task(n) if kind == 'plan' else flow.lessons_task(n)
    commit = commit_of(root, files, '%s change for card #%d' % (kind.title(), n))
    state, pr = look(gh, br) if kept else ('none', None)
    if state == 'unknown':
        raise unknown(n, again)
    if state == 'found' and not (ours(gh, pr, n) and same_tree(root, br, commit)):
        raise FactoryError(waits(pr['number'], br))
    if state == 'none':
        try:
            if not (kept and same_tree(root, br, commit)):  # a kept card's branch may hold these files already
                push_to(root, cfg, commit, br, check=True)
            pr = gh.create_pr(br, main, '%s change' % kind.title(), 'Task: %s\n\nPart of #%d\n' % (tid, n))
        except FactoryError as e:  # the pull request may be open all the same, and a second would be a duplicate
            state, pr = look(gh, br)
            if state != 'found':  # a lookup that finds none may only be behind: the card is kept, not closed
                raise unknown(n, again, e) from e
    put_away(root, files)
    return recorded(gh, n, pr, br, out)
