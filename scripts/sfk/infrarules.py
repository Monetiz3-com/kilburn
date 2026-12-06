"""What needs a second, separate yes, decided from the plan alone: the delete or replace of a data store or a DNS
zone, by its resource type and its action, and the widening of access, by the type and the attribute the list names.
The list is `infra/refused.json`, data the owner can read; a resource type, attribute, action or part it does not
hold is not here but unknown (`plan.read`), which needs the second yes too, apart from a cost nobody can read: but the
creation of a kind it does not know, outside the families the list names, is only said. A pure function of the plan
and the list."""

import json
from pathlib import Path

from infra import reading

UNREAD = 'this plan changes something Kilburn does not know how to read: %s; a second yes is needed'
RULES = json.loads(Path(__file__).resolve().parent.parent.joinpath('infra', 'refused.json').read_text(encoding='utf-8'))


def known():
    """Every resource type the reader understands: the list's own, the data stores, the safeguards and the types checked
    for access."""
    return set(RULES['known']) | set(RULES['stores']) | set(RULES['guard']) | {w['type'] for w in RULES['wide']}


def open_to(prefix, private, ports):
    """Whether a range this large (public, or private, which never asks) is open to the ports of its rule: 8 bits or
    fewer always, 16 or fewer on any port, any size on a management or database port or on every port."""
    hit = ports and (ports == (0, 65535) or any(ports[0] <= p <= ports[1] for p in RULES['ports']))
    return not private and (prefix <= 8 or bool(ports) and prefix <= 16 or bool(hit))


OPEN = {  # how the facts of a value are judged where the list says `by`
    'principal': lambda v, _: any(e == 'Allow' and '*' in p or 'NotPrincipal' in n for e, a, p, n in reading.policy(v)),
    'action': lambda v, _: any(
        'NotAction' in n or e == 'Allow' and {'*', '*:*'} & a for e, a, p, n in reading.policy(v)
    ),
    'cidr': lambda v, rule: any(open_to(*r) for r in reading.ranges(v, rule)),
    'num': lambda v, _: v is None or float(v) == 0,
}


def wide(kind, after):
    """The reasons a resource of this type, as the plan will make it (`after`), widens access, by the list."""
    out = []
    for rule in RULES['wide']:
        value, by = after.get(rule['attr']), rule.get('by')
        if rule['type'] != kind or rule['attr'] not in after or (value is None and not rule.get('none')):
            continue
        if any(after.get(k) != v for k, v in rule.get('also', {}).items()):
            continue
        if OPEN[by](value, after) if by else any(h.lower() in reading.flat(value) for h in rule['has']):
            out.append(rule['why'])
    return out


def in_place(kind, change):
    """([risky attributes], [attributes the list knows nothing of]) a change in place of a data store alters: the names
    whose value differs before and after (or is only known after the apply), never the values. What the provider
    computes (an id, an arn, a status) is neither."""
    names, risky = reading.changed(change), RULES['risky'].get(kind, [])
    return [k for k in names if k in risky], [k for k in names if k not in risky and not reading.computed(k, RULES)]


def opens(after):
    """Whether what a kind the reader does not know is made with opens something: a value of the list's `open`, an
    authorization of NONE, a name with `public`, `external`, `anonymous` or `unauth` that is true, a range as large as
    a rule's ports make it open, a policy that opens."""
    gives = lambda k, v: (  # noqa: E731
        str(v).lower() in RULES['open']
        or 'auth' in k
        and v == 'NONE'
        or any(w in k for w in RULES['exposed'])
        and str(v).lower() in RULES['yes']
    )
    return (
        any(gives(k, v) for k, v in reading.pairs(after))
        or any(open_to(*r) for r in reading.ranges(after, after, ()))
        or any(OPEN[b](d, 0) for d in reading.documents(after) for b in ('principal', 'action'))
    )


def judge(plan, rc):
    """Sorts one change of `resource_changes` into `plan` by what it does. A shape it does not expect raises: the caller
    says the plan could not be read."""
    name, kind, ch, acts = reading.shape(rc)
    if acts in ('no-op', 'read'):
        return
    where = RULES['actions'].get(acts)
    if kind not in known():
        if where == 'made' and not reading.named(kind, RULES['family']) and not opens(ch.get('after') or {}):
            plan['unread'].append(kind)  # said on the first yes, asks no second
        else:
            plan['unknown'].append('%s is a kind of resource the reader does not know (%s)' % (name, kind))
    if where is None:
        plan['unknown'].append('%s has an action the reader does not know (%s)' % (name, acts))
        return
    plan[where].append((name, kind) if where in ('removed', 'replaced') else name)
    if where == 'changed' and kind in RULES['risky']:
        risky, rest = in_place(kind, ch)
        plan['risky'] += [(name, kind, risky)] * bool(risky)
        plan['unknown'] += [
            '%s is changed in place in what the reader does not know (%s)' % (name, ', '.join(rest))
        ] * bool(rest)
    if where != 'removed':
        plan['wide'] += [(name, why) for why in wide(kind, ch.get('after') or {})]
        later = ch.get('after_unknown') or {}
        plan['unknown'] += [
            '%s: %s is not known until the apply' % (name, a) for a in reading.unsure(RULES['wide'], kind, later)
        ]
    if where in ('removed', 'replaced') and kind in RULES['guard']:
        plan['wide'].append((name, 'removes a safeguard: %s' % kind))


def inside(cmd, work=None):
    """The word of a command that names a program in the repository, in any part of it: a relative path, a file of
    `work`, an absolute path under it, or a tool that reads a file of the repository (make, npm). A tool is found on
    the machine, never in the change; '' for none."""
    root = work and Path(work).resolve()
    for w in reading.program(cmd, RULES):
        rel, under = not w.startswith('/'), root and root in Path(root, w).resolve().parents
        if Path(w).name in RULES['inrepo'] or rel and '/' in w or under and (not rel or Path(root, w).exists()):
            return w
    return ''


def needs_second_yes(plan):
    """[plain reasons] a change of this plan needs a second, separate yes; none when it needs only the first."""
    out = [
        '%s is %s: removing or replacing it loses its data, which cannot be recovered' % (n, RULES['stores'][t])
        for key in ('removed', 'replaced')
        for n, t in plan[key]
        if t in RULES['stores']
    ]
    out += [
        '%s %s is changed in place (%s): its data may be lost' % (RULES['stores'][t], n, ', '.join(a))
        for n, t, a in plan.get('risky', [])
    ]
    out += ['%s %s' % (name, why) for name, why in plan['wide']]
    # anything not understood is a second yes, in the words of what was not understood; a cost nobody can read is the
    # cost limit's matter and stays apart
    return out + [UNREAD % u for u in plan['unknown'] if not u.startswith('the cost ')]
