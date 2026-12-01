"""History: which files change together, which change most, and what is too big. Every window is anchored to the
commit being mapped (its own committer date and a count of commits), never the clock, so the same commit gives the same
answer on any day. Per-commit file lists are kept in the cache and only commits not yet seen are asked of git, so a
rebuild reads the new commits and no more. No rename detection. Ceilings: git gets CEILING seconds and a commit that
touches more than MASS files is counted, not paired; past a ceiling the history is skipped and the map says so."""

import json
import subprocess
import tempfile

from . import gitio

DAYS, MAX_COMMITS, MASS = 365, 20000, 40
MIN_TIMES, MIN_SHARE, PARTNERS, MAX_PAIRS = 5, 0.3, 5, 2000000
CEILING = 90  # seconds for each git call


def key(sha):
    return 'hist:1:' + sha


def _git(root, args, stdin=None):
    argv, env = gitio.command(root, '-c', 'core.quotepath=false', *args)
    r = subprocess.run(argv, capture_output=True, env=env, stdin=stdin or subprocess.DEVNULL, timeout=CEILING)
    if r.returncode != 0:
        raise OSError('git %s failed' % args[0])
    return r.stdout.decode('utf-8', 'replace')


def collect(root, cache, commit, live):
    """{'meta', 'changes': {path: n}, 'pairs': {path: [(partner, times, share)]}} for the files in `live`."""
    meta = {
        'used': False,
        'days': DAYS,
        'commits': 0,
        'new': 0,
        'mass_skipped': 0,
        'pairs_dropped': 0,
        'shallow': False,
    }
    out = {'meta': meta, 'changes': {}, 'pairs': {}}
    try:
        when = int(_git(root, ['show', '-s', '--format=%ct', commit]).strip())
        meta['shallow'] = _git(root, ['rev-parse', '--is-shallow-repository']).strip() == 'true'
        shas = _git(
            root, ['rev-list', '--no-merges', '-n', str(MAX_COMMITS), '--since=%d' % (when - DAYS * 86400), commit]
        ).split()
        missing = [s for s in shas if cache.get(key(s)) is None]
        want = set(missing)
        if missing:
            with tempfile.TemporaryFile() as feed:
                feed.write('\n'.join(missing).encode() + b'\n')
                feed.seek(0)
                log = _git(
                    root,
                    ['log', '--stdin', '--no-walk=unsorted', '--name-only', '--no-renames', '-z', '--format=%x00%H'],
                    feed,
                )
            got, sha, first = {}, None, False
            tokens = log.split('\0')  # a name can hold anything but NUL: an empty token starts a commit, then its id
            i = 0
            while i < len(tokens):
                if tokens[i] == '':
                    if i + 1 >= len(tokens):
                        break
                    sha, first, i = tokens[i + 1], True, i + 2
                    got[sha] = []
                    continue
                if sha is not None:
                    got[sha].append(tokens[i][1:] if first else tokens[i])  # the first name follows a line break
                    first = False
                i += 1
            cache.put(
                [
                    (key(s), json.dumps({'n': len(f)} if len(f) > MASS else {'f': f}))
                    for s, f in got.items()
                    if s in want
                ]
            )
            meta['new'] = len(missing)
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        meta['reason'] = 'took too long' if isinstance(e, subprocess.TimeoutExpired) else 'git could not give it'
        return out
    changes, pairs = out['changes'], {}
    for sha in shas:
        row = json.loads(cache.get(key(sha)) or '{}')
        if 'n' in row:
            meta['mass_skipped'] += 1
            continue
        files = sorted({f for f in row.get('f', []) if f in live})
        for f in files:
            changes[f] = changes.get(f, 0) + 1
        if len(files) >= 2:
            for i, a in enumerate(files):
                for b in files[i + 1 :]:
                    if (a, b) in pairs or len(pairs) < MAX_PAIRS:
                        pairs[(a, b)] = pairs.get((a, b), 0) + 1
                    else:
                        meta['pairs_dropped'] += 1
    cache.trim({key(s) for s in shas}, 'hist:')
    meta.update(used=True, commits=len(shas))
    for (a, b), n in pairs.items():
        share = n / min(changes[a], changes[b])
        if n >= MIN_TIMES and share >= MIN_SHARE:
            for x, y in ((a, b), (b, a)):
                out['pairs'].setdefault(x, []).append((y, n, round(share, 3)))
    for x in out['pairs']:
        out['pairs'][x] = sorted(out['pairs'][x], key=lambda p: (-p[1], p[0]))[:PARTNERS]
    return out
