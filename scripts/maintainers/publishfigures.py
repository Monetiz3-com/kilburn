"""The figures of a run on a private project that must not be published: the notes listed in `private_figures.json` have
lost theirs, and no text file names a private project and gives a duration, a size or a count in the same paragraph."""

import json
import re
from pathlib import Path

from chatstart import releasewords

from sfk import words

from .publishtext import read_text

MENDING = 'Say it in relative words ("a large private project"), as docs/PUBLISHING.md step 3 does, then check again'
LIST = Path(__file__).with_name('private_figures.json')
FIGURE = re.compile(
    r'\b\d[\d,.]*\s*[kM]?\s*(?:m?s|secs?|seconds?|min\w*|h|hrs?|hours?|[KMGT]i?B|\w*bytes?|files?|areas?|documents?)\b',
    re.I,
)


def paragraphs(text):
    """[(the line a paragraph or item starts on, its words with white space folded)]: a phrase wrapped at the margin is
    still one. A paragraph carries the words of the headings above it until one of the same or a higher level."""
    out, line, heads = [], 1, []
    for chunk in re.split(r'(\n\s*\n|\n(?=\s*(?:[-*]|\d+\.|#{1,6})\s))', text):  # a blank line, an item, a heading
        folded = ' '.join(chunk.split())
        level = len(folded) - len(folded.lstrip('#'))
        heads = [h for h in heads if h[0] < level] + [(level, folded)] if level else heads
        if folded:
            out.append(
                (line + len(chunk) - len(chunk.lstrip('\n')), ' '.join([h[1] for h in heads] + [folded] * (not level)))
            )
        line += chunk.count('\n')
    return out


def findings(root, files):
    """The sentences for the tracked `files` of `root`: a listed note with its figure, a paragraph with a figure."""
    out, notes, extra = [], json.loads(LIST.read_text()), []
    for f in files:
        rel, text = f.relative_to(root).as_posix(), read_text(f) or ''
        extra += releasewords.refusals(rel, text)  # the change log and the learnings page, once released
        for item in notes:
            if item['note'] == rel and re.search(item['old'], text):
                out.append('The note %s still holds a figure from a run on a private project' % rel)
        for n, paragraph in paragraphs(text) if f.suffix in ('.md', '.txt', '.json') else ():
            if 'private project' in paragraph.lower() and FIGURE.search(paragraph):
                out.append('The file %s gives a figure of a private project in the paragraph at line %d' % (rel, n))
    return [words.say(x, 'Everyone who reads the public copy would see it', MENDING) for x in out] + extra
