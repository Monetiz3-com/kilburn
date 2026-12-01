"""The team's own words: `.factory/packs/<pack>/glossary.md`, one entry per line, `term: one plain sentence`.

It lands only through a pack change the owner approves, is read from main, and is bounded. It adds words and lifts
nothing: no gate reads it. The kit's own terms win, and a clash is said. The planner reads it in `factory plan brief`,
with the entries whose term is used in the requirements first."""

import re

MOST_LINES, MOST_LINE = 200, 300
ENTRY = re.compile(r'^([^:\n]{1,60}?):\s+(\S.*)$')
KIT = set(  # the terms of the guide's glossary (docs/HOW-IT-WORKS.md); a test holds the two the same
    'acceptance test;approval;as-is report;building side (secondary);card;check;commit;contract;cut-over;'
    'exact version;gate;go-ahead round;hidden check;ladder;land;landing;landing account;lesson;main;'
    'manifest;master prd;observe mode;owner;parked;planning side (primary);practice mode;prod;'
    'pull request;real mode;record;relay;requirement;review;risky;skills;spec;stage;staging;status page;'
    'task folder;the checks machine;the runner;wait;wave;wave file;'
    'profile;functional spec;trace;pack;server recipe'.split(';')
)


def entries(text):
    """[(line number, term, sentence)] for the entry lines; headings and blank lines are not entries."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        m = ENTRY.match(line.strip())
        if m:
            out.append((n, m.group(1).strip(), m.group(2).strip()))
    return out
