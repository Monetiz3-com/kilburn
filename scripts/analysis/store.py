"""The stored analysis: what a model wrote about the project's code, tied to the exact files it describes, and what
code can say about it with no model. One record per area in `.factory/state/analysis/<area>.json`, never landed and
rebuildable: each holds paragraphs {text, files: [{path, blob}], commit, quotes: [{path, quote}], writer, checker,
verdict}. A blob id is git's own content id of a file. A paragraph is stale when any file it lists is not as it was
when it was written: the same path with another blob id, or a path that is gone and whose blob is nowhere in the tree
(a file renamed with its content kept is fresh; the same path with other content is stale). Nothing here reads a model
and nothing that decides reads this."""

import json
import os
import re
import tempfile
from pathlib import Path

from sfk.common import git

DIR = '.factory/state/analysis'
AREA = re.compile(r'[\w.()~%-]+')  # what a map's area id may be: it is a file name here, so nothing else


def folder(root):
    return Path(root) / DIR


def blobs(root, ref):
    """{path: blob id} of every file `ref` holds: one `git ls-tree`, no model."""
    out = git(root, 'ls-tree', '-r', '-z', ref, check=False).stdout
    return {rest: head.split()[2] for head, _, rest in (x.partition('\t') for x in out.split('\0') if x)}


def write(root, area, record):
    """Keep one area's record: written under a temporary name and renamed, so a stop half way leaves the old one."""
    if not AREA.fullmatch(area or ''):
        raise ValueError('not an area id: %r' % (area,))
    folder(root).mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(folder(root)), prefix='.write-')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(record, f, sort_keys=True)
    os.replace(tmp, str(folder(root) / (area + '.json')))


def read(root, area):
    """The kept record of one area, or None: missing, half written or not the form (it is then not described)."""
    try:
        got = json.loads((folder(root) / (area + '.json')).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    paragraphs = got.get('paragraphs') if isinstance(got, dict) else None
    ok = isinstance(paragraphs, list) and all(
        isinstance(p, dict) and isinstance(p.get('files'), list) and isinstance(p.get('text'), str) for p in paragraphs
    )
    return got if ok else None


CHECKED = ('checked', 'same family')  # the verdicts of a paragraph a checker let stand


def checked(paragraph):
    """True when a checker let the paragraph stand: nothing else is shown to a person or given to a model."""
    return paragraph.get('verdict') in CHECKED


def fresh(paragraph, held):
    """True when it lists a file and every file it lists is as it was: `held` is {path: blob id} of the head. A
    paragraph that lists none is never fresh: nothing would tell it that what it describes changed."""
    if not paragraph['files']:
        return False
    have = set(held.values())
    for f in paragraph['files']:
        path, blob = str(f.get('path')), f.get('blob')
        if (held.get(path) != blob) if path in held else (blob not in have):
            return False
    return True


def status(root, ref, areas):
    """{areas, described, not_described, waiting_check, paragraphs, fresh, stale, by_area} for the map's areas `areas`
    (their ids) at `ref`: the count every report shows beside any analysis text ("N of M areas described"). Only
    paragraphs a checker let stand are counted as described; an area with one that waits for the check is counted in
    `waiting_check`. A record for an area the map does not have is not counted."""
    held, by_area, waiting = blobs(root, ref), {}, 0
    for a in areas:
        got = read(root, a) if AREA.fullmatch(a) else None
        mine = [p for p in (got or {}).get('paragraphs') or [] if checked(p)]
        waiting += got is not None and len(mine) < len(got['paragraphs'])
        if mine:
            by_area[a] = [fresh(p, held) for p in mine]
    flat = [x for v in by_area.values() for x in v]
    return {
        'areas': len(areas),
        'described': len(by_area),
        'not_described': len(areas) - len(by_area),
        'waiting_check': waiting,
        'paragraphs': len(flat),
        'fresh': sum(flat),
        'stale': len(flat) - sum(flat),
        'by_area': by_area,
    }
