"""A pull request as a card reads it (`pick_pr`), and whether its merge reached the project's own main branch
(`delivered`): GitHub's own answer, the base of the pull request against the `main` setting, the same for every reader
of a card (the runner, the page, the health reading, the roster and the plan card)."""

from sfk import leaks, tasks


def pick_pr(prs):
    if not prs:
        return None
    p = sorted(prs, key=lambda x: x['number'])[-1]
    return {
        'number': p['number'],
        'state': p['state'],
        'merged': bool(p.get('merged_at')),
        'merged_by': ((p.get('merged_by') or {}).get('login') or '').lower(),
        'base': (p.get('base') or {}).get('ref') or '',
        'author': (p.get('user') or {}).get('login', '').lower(),
        'head': p['head']['sha'],
        'draft': bool(p.get('draft')),
        'tasks': tasks.TASK_LINE.findall(p.get('body') or ''),
        'unproven': tasks.unproven_of(p.get('body')),
        'local': leaks.local_refs(p.get('body') or ''),
    }


def delivered(pr, cfg):
    """('yes', '') for a merged pull request whose base is the project's main branch (the `main` setting), ('no', words)
    when it was merged into another branch, and ('unknown', words) when GitHub gave no base: the card then waits, it is
    never done. Pure: nothing from the runner's computer, so every reader gets the same answer."""
    target, base, n = cfg.get('main', 'main'), pr.get('base') or '', pr['number']
    if not base:
        return 'unknown', 'GitHub could not say which branch PR #%d was merged into, so the card waits' % n
    if base != target:
        return 'no', (
            'PR #%d was merged into %s, not %s (the branch changes land on): open a pull request of this change into %s'
            % (n, base, target, target)
        )
    return 'yes', ''
