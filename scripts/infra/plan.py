"""The plan reader: a plan file, in OpenTofu's `show -json` shape, to what it makes, changes, removes and replaces, the
cost the project's cost command saved beside it, and plain words for the page. Everything the reader does not
understand (a part of the plan, a resource type, an action, a cost it cannot read, a plan file it cannot open) is
named in `unknown`, and a plan with anything in it is never offered as fine. The file is read with `tree_read`, which
never follows a link, so a plan file swapped for a link to a credential file reads as nothing and is said."""

import hashlib
import json
import math

from sfk import infrarules as refused
from sfk.common import FactoryError, tree_read

PARTS = {  # the parts of a plan the reader understands
    'format_version',
    'terraform_version',
    'planned_values',
    'resource_changes',
    'resource_drift',
    'output_changes',
    'prior_state',
    'configuration',
    'variables',
    'relevant_attributes',
    'checks',
    'timestamp',
    'applyable',
    'complete',
    'errored',
}

NO_COST = (
    'a kind of resource the reader does not know is made (%s) and there is no cost to bound what it spends: '
    'set the cost command (`infra_cost_cmd`) or give the second yes'
)


def read(path, root):
    """{'made': [names], 'changed': [names], 'removed': [(name, type)], 'replaced': [(name, type)], 'wide': [(name,
    why)], 'risky': [(name, type, [attributes])] of data stores changed in place, 'unknown': [plain strings], 'cost': a
    number or None, 'hash': sha1 of the file}; `path` is in `root`."""
    plan = {k: [] for k in ('made', 'changed', 'removed', 'replaced', 'wide', 'risky', 'unknown', 'unread')}
    plan.update(cost=None, hash='')
    try:
        text = tree_read(root, path)
        data = json.loads(text)
        plan['hash'] = hashlib.sha1(text.encode()).hexdigest()
        if not isinstance(data, dict):
            raise ValueError('it is not a plan')
    except (OSError, ValueError, FactoryError, RecursionError) as e:
        plan['unknown'].append('the plan file %s could not be read (%s)' % (path, type(e).__name__))
        return plan
    try:
        plan['unknown'] += ['a part of the plan the reader does not know: %s' % k for k in sorted(set(data) - PARTS)]
        for rc in data.get('resource_changes') or []:
            refused.judge(plan, rc)
    except Exception:  # whatever shape the file has, it is said and never raised
        plan['unknown'].append('this plan could not be read: a part of it is not in a shape Kilburn knows')
    try:
        saved = tree_read(root, path + '.cost').strip()
        if saved == 'unknown':  # the cost command could not say: that is its answer, not zero
            plan['unknown'].append('the cost of the plan is unknown')
        else:
            cost = float(saved)
            plan['cost'] = cost if math.isfinite(cost) and cost >= 0 else None
            if plan['cost'] is None:
                plan['unknown'].append('the cost saved beside the plan is not a number the reader can use')
    except FileNotFoundError:
        pass
    except (OSError, ValueError, FactoryError):
        plan['unknown'].append('the cost saved beside the plan could not be read')
    if plan['unread'] and plan['cost'] is None:  # with no cost to bound it, what a new kind of resource spends is open
        plan['unknown'].append(NO_COST % ', '.join(sorted(set(plan['unread']))))
    return plan


def words(plan):
    """One plain paragraph for the page, the same for the same plan."""
    names = lambda pairs: ', '.join('%s (%s)' % p for p in sorted(pairs))  # noqa: E731
    counts = tuple(len(plan[k]) for k in ('made', 'changed', 'removed', 'replaced'))
    out = ['This plan makes %d, changes %d, removes %d and replaces %d.' % counts]
    out += ['Removed: %s.' % names(plan['removed'])] * bool(plan['removed'])
    out += ['Replaced: %s.' % names(plan['replaced'])] * bool(plan['replaced'])
    out += [
        'Data stores changed in place: %s.'
        % '; '.join('%s (%s)' % (n, ', '.join(a)) for n, _, a in sorted(plan['risky']))
    ] * bool(plan['risky'])
    out += ['Created, of a kind Kilburn does not read: %s.' % ', '.join(sorted(set(plan.get('unread') or ())))] * bool(
        plan.get('unread')
    )
    out += ['Opens access or weakens a safeguard: %s.' % '; '.join('%s %s' % w for w in sorted(plan['wide']))] * bool(
        plan['wide']
    )
    out.append('Cost: %.2f.' % plan['cost'] if plan['cost'] is not None else 'Cost: unknown, so it needs you.')
    out += ['Not understood, so it needs you: %s.' % '; '.join(sorted(plan['unknown']))] * bool(plan['unknown'])
    return ' '.join(out)
