"""What a problem of the plan check says in plain words, for the owner. Which problems there are is decided by
`sfk/plan.check_cfg`; this only says one."""

import re

from sfk.words import say

PROBLEM_LINE = re.compile(r'^(\S+?):(\d+): (.+)$', re.S)


def in_words(problem):
    """One problem of `check` as the owner reads it: what happened, what it means and what to do, the file and the
    line in brackets at the end of the first sentence."""
    m = PROBLEM_LINE.match(problem)
    what, where = (m.group(3), ' (%s, line %s)' % (m.group(1), m.group(2))) if m else (problem, '')
    return say(
        'The plan has a problem: %s%s' % (what.rstrip('.'), where),
        'The factory opens no work from a plan with a problem',
        'Fix it in the plan, then check the plan again',
    )
