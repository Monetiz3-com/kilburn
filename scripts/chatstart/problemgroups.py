"""What `factory plan check` says when it finds many problems: grouped by kind, each kind with its count, its first
three and one sentence of what to do, so that no report is a thousand lines. A few problems are said one by one, as
before. It words what the check found; which problems there are is decided in `sfk/plan.py`."""

import re
from collections import defaultdict

from planning import problemwords

FEW = 12  # up to this many problems are said one by one
SHOWN = 3  # the first of each kind
KINDS = (  # (how a problem of this kind begins, what to do): its own words, never the plan text it quotes
    (
        r'unfinished marker',
        'Replace each TBD, TODO or <fill ...> with the answer, or take the sentence out of the plan.',
    ),
    (r'open question', 'Answer each question or accept it as an assumption, then take it out of "Open questions".'),
    (
        r'requirement \S+ has no task',
        'Give each requirement a task in a wave file, or list it under "Later" with the reason it waits.',
    ),
    (
        r'task \S+ names unknown requirement',
        'Name only requirements that are in the Master PRD, between its two markers.',
    ),
    (
        r'task \S+ names retired requirement',
        'A task may not serve a retired requirement: name a live one, or drop the task.',
    ),
    (r'requirement \S+ is used twice', 'Give each requirement its own id: one id may stand on one line only.'),
    (
        r'task \S+: "creates"',
        'List a new path under "creates" and also under "paths"; a file already on main is not new.',
    ),
    (
        r'task \S+: "[^"]*" matches no file',
        'Fix the path, or, if the task makes it, list it under "creates" as well as "paths".',
    ),
)
OTHER = 'Read the first three, mend that kind of problem in one pass, then check the plan again.'


def kind_of(problem):
    """(the key of a problem's kind, what to do about it): by the words it holds, else by its text with the numbers,
    ids and quoted words taken out."""
    what = (problemwords.PROBLEM_LINE.match(problem) or [0, 0, 0, problem])[3]
    for start, todo in KINDS:
        if re.match(start, what):
            return start, todo
    return re.sub(r'"[^"]*"|\'[^\']*\'|`[^`]*`|[A-Z]+-\d+|\d+', '#', what)[:70], OTHER


def report(bad):
    """The lines `plan check` prints for these problems."""
    if len(bad) <= FEW:
        return ['PROBLEM ' + problemwords.in_words(b) for b in bad]
    groups = defaultdict(list)
    for b in dict.fromkeys(bad):  # each distinct message once
        groups[kind_of(b)].append(b)
    out = [
        'The plan has %d problems of %d kinds. The first %d of each kind are shown.' % (len(bad), len(groups), SHOWN)
    ]
    for (key, todo), items in groups.items():
        out += ['PROBLEM ' + problemwords.in_words(b) for b in items[:SHOWN]]
        out.append(
            '  That kind (%s): %d in all. What to do: %s'
            % (re.sub(r'\\S\+', '...', key).replace('\\', ''), len(items), todo)
        )
    return out


RISKY = re.compile(
    r'(.*?:\d+): task (\S+) changes (\S+), which the kit classes as risky: add "risk/(\w+)" to its "risk" list$'
)
OUTSIDE = re.compile(
    r'(.*?:\d+): task (\S+) changes (\S+?)(?: \(the first file outside it is [^)]*\))?, which no requirement it'
)


def merged(problems):
    """The problems with the two that speak of one task and one path made one: a path that is risky without its label
    and outside the trace of the requirements the task serves is one sentence that says both and what to do for each."""
    risky = {m.groups()[:3]: m.group(4) for x in problems if (m := RISKY.match(x))}
    out, said = [], set()
    for x in problems:
        m = RISKY.match(x) or OUTSIDE.match(x)
        key = m.groups()[:3] if m else None
        if key in risky and any(OUTSIDE.match(y) and OUTSIDE.match(y).groups()[:3] == key for y in problems):
            if key not in said:
                said.add(key)
                out.append(
                    '%s: task %s changes %s, which is risky (add "risk/%s" to its "risk" list) and lies outside the '
                    'trace of the requirements it serves (name the reason in "outside_trace", list it under "creates" '
                    'as well as "paths" if it is new, or add it to the trace)' % (*key, risky[key])
                )
        else:
            out.append(x)
    return out
