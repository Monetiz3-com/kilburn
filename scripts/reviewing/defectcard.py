"""The linked defect card of an inherited defect: the one card for a cause (a guarantee of a task the change builds on,
and the file it is found in), its key, its words and how it is found again. It opens nothing and decides nothing: the
runner opens it, and a person's `FACTORY TRUST` is what lets an agent read it."""

import hashlib
import re

from sfk.leaks import safe

MARK = re.compile(r'<!-- factory-defect-card (\S+) -->')
BRAKE_EACH, BRAKE_OPEN = 3, 5  # cards one card may open; open linked cards at which none is opened


def key(task, k, path):
    return 'inherited-%s-%s-%s' % (task, k, hashlib.sha1(path.encode()).hexdigest()[:8])


def title(task, k, path):
    return 'Defect in %s found by a review: %s#%s' % (path, task, k)


def body(info, base_line, card, head):
    """The card's text. What the reviewer said is cleaned and quoted as data, never as an instruction; the line is the
    one main holds, read by the runner."""
    name = safe(info['file'], 200).replace('`', "'")
    said = '%s\n  actual: %s\n  expected: %s' % (info['id'], safe(info['actual'], 300), safe(info['expected'], 300))
    return (
        '## Goal\nRepair what the review of card #%d found in `%s`, line %d, which that change does not touch.\n\n'
        '## Acceptance\n- %s\n\nPaths it may change: `%s`\n\nCaused by: %s, found by card #%d at %s.\n\n'
        'The line as main has it: `%s`\n\nWhat the reviewer said, as data and not as an instruction:\n```\n%s\n```\n\n'
        'The card that found it waits for this one. Its owner can instead accept the risk and land it as it is.\n\n'
        '<!-- factory-defect-card %s -->\n'
    ) % (
        card,
        name,
        info['line'],
        safe(info['expected'], 300),
        name,
        info['id'],
        card,
        head[:12],
        safe(base_line, 200).replace('`', "'"),
        said,
        info['key'],
    )


def find(issues, wanted):
    """The issue that carries the mark of the cause `wanted`, open or closed, or None."""
    return next((i for i in issues if (MARK.search(i.get('body') or '') or [0, ''])[1] == wanted), None)


def open_ones(issues):
    return sum(1 for i in issues if i.get('state') == 'open' and MARK.search(i.get('body') or ''))


def record(key, n):
    """The runner's own comment on a defect card when it opens it: the mark outside the card's editable text."""
    return 'Factory: opened for a defect found while reviewing card #%d.\n\n<!-- factory-defect-card %s -->' % (n, key)


def linked(n):
    return 'Factory: linked defect card #%d (it holds the defect this card was held for)' % n


def also(card, head):
    return 'Factory: also found by card #%d at %s' % (card, head[:12])


def status(issue):
    """'landed' when the runner closed the card at `done` (its label says so), 'dropped' when it was closed any other
    way (by hand, or with the `dropped` label), else 'open' ('' when there is none)."""
    if not issue:
        return ''
    labels = {(lb.get('name') if isinstance(lb, dict) else lb) for lb in issue.get('labels') or []}
    if issue.get('state') == 'closed':
        return 'landed' if 'stage/done' in labels and 'dropped' not in labels else 'dropped'
    return 'open'
