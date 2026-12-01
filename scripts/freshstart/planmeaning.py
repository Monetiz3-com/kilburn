"""What the plan check reads of a plan's meaning, and what the as-is facts say of a half-built project: words and lists
only. `factory plan check` looks for a number or a word like shows, returns or refuses in an acceptance line, and for a
risky path with no risk mark; it does not judge whether the acceptance is right. What refuses is `sfk/plan.py`."""

import re
import unicodedata

MOST_LINE = 300  # a longer acceptance line is refused before any word is looked for
WORDS = {'no', 'none', 'zero', 'one', 'two', 'three'}
STEMS = (
    'show return refus reject print list say display appear fail pass creat send sent save open redirect contain '
    'report log writ delet updat accept answer respond block stop exit add remov chang record stor see count '
    'start finish complet run match load link post hid lock mark notif charg pay find exist correct revers idempot '
    'import key handl'
).split()
SEEABLE = re.compile(r'[`"\u201c/]|\b[\w-]+\.[a-z]{1,5}\b')  # a backtick, a quoted string or a path-looking token
NOT_NUMBER = re.compile(r'\b\d{4}-\d{2}-\d{2}\b|\bv?\d+(?:\.\d+){2,}\b|\bv\d+(?:\.\d+)?\b')  # a date, a version
UNREAD = []  # the lines in a language this check does not read; `drain` hands the note out once
HELP = (
    'The check looks for a number or a word like shows, returns, refuses in each acceptance line, and for a risky path '
    'with no risk mark on its task; it does not judge whether the acceptance is right.'
)
EDGE = r'(^|[^A-Za-z0-9_])'  # the start of a word, in a POSIX expression: a Mac's `git grep -E` has no `\b`
END = r'([^A-Za-z0-9_]|$)'
GAPS = {  # the marks of a site the project left open, found by `git grep -E`
    'unimplemented': r'NotImplementedError|unimplemented!|todo!\(',
    'skipped_tests': (
        r'@(unittest\.)?skip|pytest\.mark\.(skip|xfail)|'
        + EDGE
        + r'(xit\(|xdescribe\(|it\.skip\()|t\.Skip\(|#\[ignore\]'
    ),
    'todo': EDGE + '(TODO|FIXME)' + END,
}
SKIPPED = (
    'The kit leaves the skipped tests of your project as they are: it does not un-skip them, and a skipped test is '
    'never evidence that a requirement works. Each is listed in the as-is facts so you can decide what to do with it.'
)


def plain(text):
    """`text` without format and zero-width characters."""
    return ''.join(c for c in text if unicodedata.category(c) not in ('Cf', 'Cc') or c in ' \t')


def drain():
    """The note for the lines this check did not read (once), and forget them."""
    seen, UNREAD[:] = bool(UNREAD), []
    return ['I do not read this language: a person reads this line'] * seen


def gaps(run, ref):
    """{kind: ["path:line", ...]} (at most 20 each) of the open sites `git grep` finds in `ref`; `run` is `git`."""
    out = {}
    for kind, rx in GAPS.items():
        found = run('grep', '-I', '-n', '-E', '-e', rx, ref, check=False).stdout.splitlines()
        parts = [x.split(':', 3) for x in found]
        out[kind] = sorted('%s:%s' % (p[1], p[2]) for p in parts if len(p) > 3)[:20]
    return dict(out, note=SKIPPED)
