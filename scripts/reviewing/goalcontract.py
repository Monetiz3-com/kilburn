"""The goal contract of a plan: a section of `docs/plan/requirement.md` that says what must never happen, where the
result runs, who judges it and what that judge sees. This only reads and words; whether a plan is refused for it is
decided in `sfk/plan.py` (`check`, which asks for it at `plan check`, `plan open` and the plan card's gate, never in the
queue's pass)."""

import re

HEAD = re.compile(r'^ {0,3}##\s+goal contract\s*$', re.I)
ANY_HEAD = re.compile(r'^ {0,3}#+\s')
LINE = re.compile(r'^\s*[-*]\s*([^:]+?)\s*:\s*(.*?)\s*$')
REQUIRED = ('Prohibited outcome', 'Environment', 'Final observer', 'Deciding observation')
PLACEHOLDER = re.compile(
    r'(<[^<>]*>|tbd|tba|todo|none|nothing|unknown|n/?a|n\.a|[-?.\u2026]+)[\s.!?,;:\u2026]*', re.I
)  # `tbd!`, `?`, `...` and the rest of what a template left
FILE = 'docs/plan/requirement.md'
SAID = (
    'Add a "## Goal contract" section to %s with four lines: Prohibited outcome, Environment, Final observer and '
    'Deciding observation.' % FILE
)


def is_placeholder(value):
    """True for no value: empty, `TBD`, `none`, `n/a`, `-` or a `<...>` fill-in."""
    return not (value or '').strip() or PLACEHOLDER.fullmatch(value.strip()) is not None


def contract(text):
    """(line number of the heading or 0, {label: (line number, value)}) of the section, read outside fenced blocks."""
    start, inside, found, fenced = 0, False, {}, False
    for n, line in enumerate((text or '').splitlines(), 1):
        if line.strip().startswith(('```', '~~~')):
            fenced = not fenced
        elif fenced:
            continue
        elif HEAD.match(line):
            start, inside = start or n, True
        elif ANY_HEAD.match(line):
            inside = False  # a later heading ends the section
        elif inside and (m := LINE.match(line)):
            found.setdefault(m.group(1).lower(), (n, m.group(2)))
    return start, found


def present(text):
    return contract(text)[0] > 0


def problems(text):
    """The problems of the section: the one sentence when it is missing, else one line for each required label that
    is missing or holds no value, and for a Number that holds no digit."""
    start, found = contract(text)
    if not start:
        return ['%s:1: %s' % (FILE, SAID)]
    out = []
    for label in REQUIRED:
        n, value = found.get(label.lower(), (start, ''))
        if is_placeholder(value):
            out.append('%s:%d: goal contract: "%s" is missing or has no value on the same line' % (FILE, n, label))
    if 'number' in found and not re.search(r'\d', found['number'][1]):
        out.append('%s:%d: goal contract: "Number" holds no digit' % (FILE, found['number'][0]))
    return out
