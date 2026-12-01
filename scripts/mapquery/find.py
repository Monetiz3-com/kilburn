"""`map find WORDS`: where in one commit the words are: in the names the map read (a class, a function), in file paths,
and in the text of files (a bounded `git grep` over the commit's own objects, never the working tree). No index is kept:
the names and paths are already in the map, and git is fast at text. The answer is fixed for a commit and the words:
names first, then paths, then text; within each by score, then path, then line. A hit has ALL the words, case ignored,
as plain text (never a pattern). Vendored, generated, copied-in and unreadable files are left out. The text search is
bounded by work (bytes read, hits kept, a time ceiling) and says so when it was cut. A hit on a credential file or on a
line that looks like a secret is listed with its place and without its text."""

import os
import threading
import time

from codemap import MapError, gitio, store
from codemap.query import index, kept_file
from codemap.render import plain
from readers.langs import ALWAYS_SKIPPED, LOCK_FILES

from sfk import hook, leaks

MAX_WORDS, MAX_WORD = 8, 100
KIT_RECORD = '.factory/as-is.json'  # the kit's own record of the project: not the project's code, never a hit
MAX_TEXT_HITS = 2000  # text hits kept before the search stops and says it was cut
MAX_BYTES = 16000000  # what is read from git's output before it is stopped
MAX_SECONDS = 20  # a ceiling for a slow disk: hitting it is said, and is the one thing that can change an answer
MAX_TEXT = 200  # characters of a hit's text
# a hit in one of these folders ranks after the same hit elsewhere
SIDE = set(
    'test tests spec __tests__ fixtures migrations examples e2e playwright documentation smoke-test samples'.split()
)


def words_of(words):
    got = [w.strip().lower()[:MAX_WORD] for w in words if w and w.strip()]
    return got[:MAX_WORDS]


def one_line(text):
    """The text of a hit: one line, no control character (shown as an escape), at most MAX_TEXT characters."""
    text = plain(text.strip())
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 3] + '...'


def shown(path, text):
    """The text of a text hit, or the words that it is withheld: a line of a credential file (`.env`), or any line that
    looks like a secret. The search finds the line; it never prints it."""
    secret = hook.SECRET_PATH.search(path) or any(k == 'secret' for k, _ in leaks.scan_text(text, [], 'builtin'))
    return leaks.SECRET_WITHHELD if secret else text


def name_hits(root, commit, words, kept, cuts):
    path = kept_file(root, commit, 'names.tsv')
    try:
        f = open(path, encoding='utf-8')
    except OSError:
        raise MapError(
            'this map has no names kept (an older reader made it); `factory map build --again` makes it'
        ) from None
    out = []
    with f:
        for row in f:
            p, line, kind, name = row.rstrip('\n').split('\t')
            if kind == 'cut':  # the mark of a file whose names were cut
                cuts.add(store.unesc(p))
            low = name.lower()
            if all(w in low for w in words):
                nm = store.unesc(name)
                last = nm.lower().rpartition('.')[2]
                score = 10 if last in words else 6 if any(last.startswith(w) for w in words) else 3
                out.append((store.unesc(p), int(line), one_line('%s (%s)' % (nm, store.unesc(kind))), score))
    return [('name',) + h for h in out if h[0] in kept]


def path_hits(rows, words):
    out = []
    for path, _n, _a, why, _b, kind, orig in rows:
        low = path.lower()
        if why or orig or not all(w in low for w in words):
            continue
        base = os.path.basename(low)
        stem = base.rpartition('.')[0] or base
        score = sum(3 if w in base else 1 for w in words) + (5 if stem in words else 0) + (1 if kind == 'code' else 0)
        out.append(('path', path, 0, '', score))
    return out


def excludes():
    skip = ['(exclude,glob)**/%s/**' % d for d in sorted(ALWAYS_SKIPPED)] + [
        '(exclude,glob)**/%s' % n for n in sorted(LOCK_FILES)
    ]
    return [':' + s if s.startswith('(') else s for s in skip] + [':(exclude)' + KIT_RECORD]


def text_hits(root, commit, words, kept):
    """([hits], reason the search was cut or '') from `git grep -F -i -I -n` over the commit's objects."""
    args = ['grep', '-z', '-n', '-I', '-i', '-F', '--no-color']
    for k, w in enumerate(words):
        args += ([] if k == 0 else ['--and']) + ['-e', w]
    args += [commit, '--'] + excludes()
    hits, read, cut = [], 0, ''
    start = time.monotonic()
    proc = gitio.start(root, *args)
    timer = threading.Timer(MAX_SECONDS, proc.kill)  # ends git itself: a search that prints nothing is not waited for
    timer.start()
    try:
        while True:
            head = proc.stdout.readline(1 << 16)
            if not head:
                break
            read += len(head)
            if not head.endswith(b'\n'):  # a very long line: its start is kept, the rest is read and dropped
                while True:
                    more = proc.stdout.readline(1 << 16)
                    read += len(more)
                    if not more or more.endswith(b'\n'):
                        break
            parts = head.rstrip(b'\n').split(b'\0', 2)
            if len(parts) == 3 and parts[0].startswith(commit.encode() + b':'):
                path = parts[0][len(commit) + 1 :].decode('utf-8', 'surrogateescape')
                if path in kept:
                    try:
                        n = int(parts[1])
                    except ValueError:
                        continue
                    hits.append(('text', path, n, one_line(shown(path, parts[2].decode('utf-8', 'replace'))), 0))
            if len(hits) >= MAX_TEXT_HITS:
                cut = 'hits'
                break
            if read > MAX_BYTES:
                cut = 'size'
                break
    finally:
        timer.cancel()
        if cut:
            proc.kill()
        proc.stdout.close()
        proc.wait()
    return hits, cut or 'time' * (time.monotonic() - start >= MAX_SECONDS)


def find(root, commit, words, limit=50):
    words = words_of(words)
    if not words:
        raise MapError('say what to look for: `factory map find WORD...`')
    rows = index(root, commit) or []
    kept = {r[0]: r for r in rows if not r[3] and not r[6]}  # files the map read, and not a copy of another
    kind = {p: r[5] for p, r in kept.items()}
    cuts = set()
    hits = [h for h in name_hits(root, commit, words, kept, cuts) + path_hits(rows, words) if h[1] != KIT_RECORD]
    text, cut = text_hits(root, commit, words, kept)
    phrase = ' '.join(words)  # the words together, in order, outrank the same words far apart on a line
    hits += [(k, p, n, t, (2 if kind.get(p) == 'code' else 1) + 3 * (phrase in t.lower())) for k, p, n, t, _s in text]
    order = {'name': 0, 'path': 1, 'text': 2}
    hits.sort(
        key=lambda h: (order[h[0]], -h[4], bool(SIDE & set(h[1].split('/'))), h[1], h[2], h[3])
    )  # code before tests
    return {
        'words': words,
        'commit': commit,
        'cut': bool(cut),
        'cut_reason': cut,
        'names_cut': sorted({h[1] for h in text} & cuts),  # files with a text hit whose names the reader cut
        'total': len(hits),
        'hits': [{'kind': k, 'path': p, 'line': n, 'text': t, 'score': s} for k, p, n, t, s in hits[:limit]],
    }
