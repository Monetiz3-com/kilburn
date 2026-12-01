"""What a release takes out of the change log and the learnings page, and the refusal when it has not: the build's own
ids and phrases in CHANGELOG.md, and the build's words in docs/LEARNINGS.md. The publishing check calls `refusals`."""

import re

from sfk import words

# the build's own ids for its tasks and findings, in every style it used (tests/test_published_words.py lists them)
TICKET = re.compile(
    r'\b(?:FK-\d+|FS-\d+[a-z]?|S-[A-Z]+\d+|G\d+-\d+|W\d+-[A-Za-z]*\d+[A-Za-z0-9]*|X\d+-[A-Za-z]*\d+|R\d+-\d+|[A-E]-\d+|'
    r'CB-\d+|LED-\d+)\b'
)
WAVE = re.compile(r'\b[Ww]ave \d+\b')  # the build's numbered waves (a wave of cards, in words, is the kit's own word)
BUILD_PHRASES = (
    'review round',
    'fix round',
    'CTO ruling',
    'third round',
    'Register v',
    'CTO convergence',
    'coordinator errors',
)
# the words of docs/LEARNINGS.md that a release replaces: (the build's words, the words for readers)
LEARNINGS = (
    ('(the first trial needed the TypeScript compiler)', "(it needs the project's own compiler)"),
    ('(phase 6, five real issues)', '(the first real project, five real issues)'),
    ('Messages survive a stopped coordinator.', 'Messages survive a stopped agent that routes them.'),
    ('needs no coordinator.', 'needs no routing agent.'),
)
MEANS = 'Everyone who reads the public copy would see the build'
TODO = 'Make the release change of docs/PUBLISHING.md step 1 in the working repository, then make the snapshot again'


def refusals(rel, text):
    """[the sentences] for the tracked file `rel` of the snapshot: an id or a phrase of the build left in the change
    log, or an old word left in the learnings page. Any other file has none."""
    found = []
    if rel == 'CHANGELOG.md':
        found += ['The change log holds the build ticket id %s' % m for m in sorted(set(TICKET.findall(text)))]
        found += ['The change log holds the numbered wave "%s"' % m for m in sorted(set(WAVE.findall(text)))]
        found += ['The change log holds the build phrase "%s"' % x for x in BUILD_PHRASES if x in text]
    if rel == 'docs/LEARNINGS.md':
        found += ['The page %s still says "%s"' % (rel, old) for old, _ in LEARNINGS if old in text]
    return [words.say(x, MEANS, TODO) for x in found]
