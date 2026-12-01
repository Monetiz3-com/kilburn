"""An old plan's own ids, carried over beside the kit's. The owner's id pattern is the owner's own text, so it is never
run in this process: one runner starts a child with a time limit, and every use of the pattern (the search for a
match, the collision with the kit's ids, the reading of each line) goes through it. A pattern that is too long, starts
with a flag, is not a pattern or is too slow on the text stops the conversion before anything is stored. Words and
reading only: the `(was X)` mark is written by the old-plan reader's `prepare`."""

import json
import re
import sys
import unicodedata

from sfk.common import FactoryError, run

SECONDS = 5  # the time a pattern may take over a whole plan
MOST_PATTERN = 200  # the length of a pattern that is read
FLAG = re.compile(r'\(\?[a-zA-Z-]+[:)]')  # an inline flag such as (?i): not read on every Python
KIT = re.compile(r'r-\d+')  # the kit's own id shape, after NFKC and case folding
CHILD = r"""
import json, re, sys
d = json.load(sys.stdin)
pat, kit, text = d['pattern'], d['kit'], d['text']
try:
    own = re.compile(pat) if pat else None
    rx = re.compile('(?:%s)|(?:%s)' % (pat, kit) if pat else kit)
except re.error as e:
    sys.exit(print(json.dumps({'error': str(e)})))
ADDR = r'\((?:[^()]|\([^()]*\))*\)'  # the address of a link, with one level of brackets inside
SKIP = re.compile(r'!\[[^\]]*\]' + ADDR + r'|\]' + ADDR + r'|\[[^\]]*\]\[[^\]]*\]|^\s*\[[^\]]*\]:\s*\S+')
try:
    link = re.compile(r'(?<!!)\[(%s)\]%s' % (pat or kit, ADDR))
except re.error:
    link = None
hits = [m.group(0) for m in own.finditer(text) if m.group(0)][:2000] if own else []
lines = []
for line in text.splitlines():
    line = link.sub(lambda m: m.group(1), line) if link else line
    spans = [m.span() for m in SKIP.finditer(line)]
    hit = lambda m: m.end() > m.start() and not any(m.start() < b and a < m.end() for a, b in spans)
    found = [m.span() for m in rx.finditer(line) if hit(m)]
    lines.append([line, found])
print(json.dumps({'hits': hits, 'lines': lines}))
"""


def scan(text, pattern, kit):
    """(the matches of the owner's pattern in `text`, [(a line, the places in it where an old id is)]): the owner's
    pattern and `kit` (the kit's own id shape) are read in a child with a time limit; an id in a link's own address,
    an image and a reference link are left as they were, and `[PAY-2](address)` is read as the id."""
    if len(pattern) > MOST_PATTERN:
        raise FactoryError('Your id pattern is longer than %d characters: use a simpler one.' % MOST_PATTERN)
    if FLAG.match(pattern):
        raise FactoryError(
            'Your id pattern starts with a flag such as (?i): leave it out and write both spellings, as [Pp]ay-\\d+.'
        )
    r = run(
        [sys.executable, '-I', '-c', CHILD],
        stdin=json.dumps({'pattern': pattern, 'kit': kit, 'text': text}),
        timeout=SECONDS,
    )
    if r.returncode == 124:
        raise FactoryError('Your pattern is too slow on this text: use a simpler one.')
    try:
        got = json.loads(r.stdout)
    except ValueError:
        raise FactoryError('I could not start the reader on this computer, so your pattern was not read.') from None
    if 'error' in got:
        raise FactoryError('Your id pattern is not a pattern I can use (%s).' % pattern)
    return got['hits'], [tuple(x) for x in got['lines']]


def pattern_refusal(text, pattern):
    """The one sentence that refuses the owner's id pattern for this text (it matches nothing, is not usable, is too
    slow, or matches the kit's own ids), or '' when there is none or it is fine."""
    if not pattern:
        return ''
    try:
        hits = scan(text, pattern, 'R-0')[0]
    except FactoryError as e:
        return str(e)
    if not hits:
        return 'Your pattern matched no requirement: I keep nothing and say so.'
    if any(KIT.fullmatch(unicodedata.normalize('NFKC', h).casefold()) for h in hits):
        return (
            "Your plan's own ids look like the kit's (R-3 would mean two things): give them another shape, "
            'or ask me to number them afresh.'
        )
    return ''
