"""The plan on the page: one item per open pull request whose current plan the machine made, for that exact hash."""

import re

from management import pagewords

from sfk import approvals, release
from sfk.common import FactoryError, maker

from . import words

CONTEXT = 'factory/infra-plan'
MARK = '<!-- factory-infra-%s %s %s -->'
KINDS = ('made', 'changed', 'removed', 'replaced')
SEEN = re.compile(r'^<!-- factory-infra-(plan|approved|removal) ([0-9a-f]{40}) ([0-9a-f]+) -->$', re.M)


def plans(gh, cfg, n):
    """[(kind, sha, hash, words)] the machine's own comments on pull request n hold, oldest first."""
    out = []
    for c in gh.comments(n):
        m = SEEN.search(c.get('body') or '')
        if m and ((c.get('user') or {}).get('login') or '').lower() == maker(cfg):
            out.append((m[1], m[2], m[3], c['body'][: m.start()].strip()))
    return out


def removing(root, plan):
    """What in the kept plan needs the second yes ([] for none, or when the plan cannot be read: nothing is offered)."""
    from . import apply

    try:
        return apply.reasons(apply.saved(root, plan))
    except FactoryError:
        return []


def row(gh, cfg, root, n, have, plan, said, landed=False):
    """The page item of a plan that waits for an owner's yes, or None: a plan with its yes (and its second yes where the
    plan needs one) stays only while the owner's hold stands. A landed change says so: its apply waits."""

    from . import apply as applied

    first, second = (plan in {p[2] for p in have if p[0] == k} for k in ('approved', 'removal'))
    data = first and not second and removing(root, plan)  # the second, separate yes comes only after the first
    lost = first and not second and applied.unchecked(gh, cfg, root)  # a spend limit nobody can check needs it too
    more = data or lost
    if first and not more and applied.newest(root, cfg, n, plan) != 'hold':
        return None  # a hold stays on the page: approving again lifts it
    item = {'item': approvals.item('infra', n, plan, *['data'] * bool(more)), 'version': plan}
    title = words.DATA_TITLE if data else words.UNCHECKED_TITLE if lost else words.TITLE
    item.update(values=['approve', 'hold'], title=title % n)
    old = [words.CHANGED] * any(p[0] == 'plan' and p[2] != plan for p in have)
    said = ' '.join(([words.DATA % '; '.join(data)] if data else []) + (lost or [])) or ' '.join(
        old + [said, words.APPROVES]
    )
    said = (words.LANDED % ('second yes' if more else 'yes') + ' ') * landed + said
    return dict(item, sentence=said + ' ' + pagewords.press_sentence(cfg, item))


def items(gh, cfg, root):
    """The page items in the shape release_items has: {item, title, version, values, sentence}: each open pull request
    whose current plan the machine made, and each landed change whose apply still waits for a yes."""
    from . import apply as applied

    out = []
    for pr in gh.open_prs():
        st = release.status_of(gh, pr['head']['sha'], CONTEXT, cfg)
        head = re.match(r'plan ([0-9a-f]{12}):', (st or {}).get('description') or '')
        have = plans(gh, cfg, pr['number']) if head and st['state'] == 'success' else []
        now = [p for p in have if p[0] == 'plan' and p[1] == pr['head']['sha'] and p[2][:12] == head[1]]
        if now and (item := row(gh, cfg, root, pr['number'], have, now[-1][2], now[-1][3])):
            out.append(item)
    for sha in release.main_versions(root, cfg, 1) if cfg.get('infra_apply_cmd') else []:
        keep, gone = applied.walk(gh, cfg, root, sha)
        for v in keep:
            n, plan = applied.marked(gh, cfg, root, v) or (0, '')
            have = plans(gh, cfg, n) if n else []
            said = [p[3] for p in have if p[0] == 'plan' and p[2] == plan]
            if said and (item := row(gh, cfg, root, n, have, plan, said[-1], True)):
                note = ' '.join(
                    words.SUPERSEDED % applied.marked(gh, cfg, root, x)[0] for x, by in gone.items() if by == v
                )
                out.append(dict(item, sentence=(note + ' ' + item['sentence']).strip()))
    return out


def offered(gh, cfg, root):
    return {i['item']: {'version': i['version'], 'values': i['values']} for i in items(gh, cfg, root)}


def apply(gh, cfg, rec, out=print, root=None):
    """The owner's press: it records that this plan hash was approved, on the pull request, and does nothing else."""
    _, n, plan, *data = rec['item'].split('/')
    if (
        rec['value'] == 'hold'
    ):  # the hold is the record itself: the apply reads it, nothing is written on the pull request
        out('infra: ' + (said := words.HOLDING % (plan[:12], int(n))))
        return said
    seen = [p for p in plans(gh, cfg, int(n)) if p[0] == 'plan' and p[2] == plan]
    said = (words.REMOVAL if data else words.APPROVED) % (plan[:12], int(n)) if seen else words.GONE % int(n)
    if seen:
        gh.comment(int(n), '%s\n\n%s' % (said, MARK % ('removal' if data else 'approved', seen[-1][1], plan)))
    out('infra: ' + said)
    if root and (top := release.main_versions(root, cfg, 1)):  # an owner's yes after staging failed twice is the retry
        if release.tries(gh, cfg, top[0], release.STAGING, 'failed') >= 2:
            release.staging(gh, cfg, root, top[0], out, force=True)
    return said


def counts(got):
    """(made, changed, removed, replaced) as numbers, whether the plan reader gives each as a number or a list."""
    return tuple(v if isinstance(v, int) else len(v) for v in (got.get(k) or 0 for k in KINDS))
