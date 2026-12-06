"""Whether a tree is the working tree or a released one, for the tests that a release changes: the public address is
filled in (step 2 of docs/PUBLISHING.md), the notes that give a private run's figure are cleaned, and the change log is
the cleaned one with its entry. Each such test passes in both states and, in each, fails when its rule is broken, so
that a stranger who runs the fast set on the public tree gets no red test on the first day."""

import re

# made in pieces, so this file does not hold them: publish-check reads every tracked text file
MARKS = ['<PUBLIC-' + x + '>' for x in ('REPOSITORY-' + 'ADDRESS', 'RAW-' + 'BASE')]

# What each listed note says before the release. They are made-up figures that the listed patterns match, so that a
# released tree (whose notes are cleaned) can be put back to the state the pattern is for.
FIGURES = {  # keyed by the replacement words, which a note may have for more than one figure
    'is only called "a large private project"': 'is only "about 2 million lines of code"',
    'on a large private project:': 'on a private project of 2 million lines of code:',
    '(a cold build and a rebuild,': '(5 seconds cold, 2 to rebuild,',
    'is quick and light on memory': 'takes about two seconds and 5 MB',
    'a figure that ends in a capital M': 'a figure such as 2M',
    'Of the files checked by hand, no import': 'Of 7 files checked by hand, no import',
    'agreed closely with a plain search': 'agreed with a plain search within 9%',
    'of the files checked by hand, none': 'of 7 files checked by hand, none',
    'of the files the map calls tested and of those it calls untested that were checked by': (
        'of 3 files the map calls tested and 3 it calls untested,'
    ),
    'a small share of real units of work': 'about one real unit of work in ten',
    'a very large folder took minutes': 'a folder of\nfifty thousand files took minutes',
    'of the files checked by hand no import': 'of 7 files checked by hand no import',
    'lets nearly all of them through': 'lets nine in ten through',
    'none wrong in the files read by hand;': 'none wrong in 7 files read by hand;',
    'the files the map\ncalls tested and those it calls untested': (
        '3 files the map calls tested and 3 it calls untested'
    ),
}


def holding(texts):
    """{page: [the lines that hold a placeholder of the public address]} for {page: text}."""
    found = {}
    for name, text in texts.items():
        for line in text.splitlines():
            if any(m in line for m in MARKS):
                found.setdefault(name, []).append(line.strip())
    return found


def is_released(found):
    """A tree is a released one when no page holds a placeholder: the fill step removed them all."""
    return not found


def before_the_release(item, text):
    """The note as it is before the release: with a figure the listed pattern matches. A note that is already cleaned
    gets the made-up figure back in place of its replacement words."""
    if re.search(item['old'], text):
        return text
    assert item['new'] in text, item['note']
    return text.replace(item['new'], FIGURES[item['new']], 1)


def notes_before_the_release(listed, read):
    """{note: its text before the release} for the listed items: a note with several figures gets each one back."""
    texts = {}
    for item in listed:
        texts[item['note']] = before_the_release(item, texts.get(item['note']) or read(item['note']))
    return texts


def changelog_is_cleaned_and_current(cleaned_heads, heads):
    """True when the change log's headings are what the build has before the release (the cleaned text's, except that
    the older block, which only a release may rename, is still headed `[Unreleased]`), or what the release makes of
    them: the cleaned text's with an empty `[Unreleased]` above the releases' entries, newest first and the first
    `[0.9.0]` last, in place of its first heading. After a release `[Unreleased]` is there once."""
    before = ['## [Unreleased]' if h == '## [Between 0.1.0 and 0.3.0]' else h for h in cleaned_heads]
    if heads == before:
        return True
    versions = []  # the releases' own headings, newest first, the first public one (0.9.0) last
    for h in heads[1:]:
        found = re.fullmatch(r'## \[(\d+)\.(\d+)\.(\d+)\] - \d{4}-\d\d-\d\d', h)
        if not found or h in cleaned_heads:
            break
        versions.append(tuple(int(x) for x in found.groups()))
    n = len(versions)
    return (
        n >= 1
        and heads[0] == '## [Unreleased]'
        and versions[-1] == (0, 9, 0)
        and versions == sorted(versions, reverse=True)
        and len(set(versions)) == n
        and heads[1 + n :] == cleaned_heads[1:]
        and heads.count('## [Unreleased]') == 1
    )


def edits_done(root):
    """True when the first release's own edits are in the tree already (a release commit on the working repository,
    before its address is filled): none of the old sentences of the learnings page is left. A note that joined the list
    of figures after that is still to be edited by the release command, and does not change this."""
    from pathlib import Path

    from chatstart import releasewords

    text = (Path(root) / 'docs' / 'LEARNINGS.md').read_text(encoding='utf-8')
    return not any(pair[0] in text for pair in releasewords.LEARNINGS)
