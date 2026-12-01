"""What `publish-check` looks for beyond the files themselves: the owner's private names, read where the owner's own
file is (the working repository a snapshot was made from, never the snapshot), the names of this computer less the
words the owner settled with `drop:`, and the one sentence for a word of those names found in many files. The reading
is `namefold`'s; this words and decides nothing."""

import os
from pathlib import Path

from sfk import leaks, words
from sfk.common import FactoryError

from . import namefold


def listed(root, from_dirs):
    """The owner's private names: from the untracked terms file of each folder in `from_dirs`, of the snapshot's own
    folder when that file is not tracked, and from FACTORY_LEAK_TERMS. A terms file that git tracks in the snapshot is
    not read: `publish-check` reports it as a record of one computer."""
    out = {x for x in os.environ.get('FACTORY_LEAK_TERMS', '').split(',') if x}
    for d in from_dirs:
        out |= set(leaks.listed_terms(d))
    try:
        out |= set(leaks.listed_terms(root))
    except FactoryError:
        pass
    return sorted(out)


def terms(names, from_dirs):
    """The names to look for: `names`, and the names of this computer (unless FACTORY_SCAN_NO_LOCAL=1) less the words
    that the owner's own file, in a folder of `from_dirs`, settled with a `drop: WORD` line."""
    out = set(names)
    if os.environ.get('FACTORY_SCAN_NO_LOCAL') != '1':
        dropped = set().union(*[namefold.parse(namefold.text(d, leaks.TERMS_FILE))[1] for d in from_dirs])
        out |= {n for n in namefold.computer() if namefold.fold(n).strip() not in dropped}
    return sorted(out)


def file_findings(root, found):
    """The sentence for each file of `found` ({file: [(kind, word)]}, as `leaks.scan_paths` gives it)."""
    return [
        words.say(
            'The file %s holds something that should not be published (%s)'
            % (Path(f).relative_to(root), ', '.join(leaks.redact(h) for h in hits)),
            'Everyone who reads the public copy would see it',
            'Remove or replace it, commit, then make the snapshot again',
        )
        for f, hits in sorted(found.items())
    ]
