"""lookscan: set-up's look for secrets in the files a project tracks, fast, with a line of progress and a bound.

`holds` gives the answer of the core's one rule for a secret (`freshstart.leaving.value_secret`), but that rule runs
only on a file that holds a literal it needs (a test on bytes): most files of a large project hold none; a file named
like a credential file is found by its name. `look` reads the files and
counts what it did not read, so that a "none found" is never said over files nobody read. It only finds; what to
withhold or refuse is decided in the core."""

import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, TimeoutError
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

from freshstart import leaving
from freshstart.signscan import checkout_name

from sfk import adapters
from sfk.common import run

# in lower case: the literals the patterns need (`in` on bytes runs at memory speed, a regex of them does not)
_ANCHORED = (
    b'ghp_ gho_ ghu_ ghs_ ghr_ github_pat_ sk-ant- sk-proj- akia asia sk_live_ rk_live_ xox pypi- authorization '
    b'aiza eyj'
).split()  # for the patterns of the core that go by a value
_SHAPED = (
    b'sk- sk_test_ rk_test_ glpat- npm_ hf_ accountkey= hooks.slack.com bearer basic -----begin mii b3blbn mhccaq '
    b'mc4caq'
).split()  # for the shapes of `secretshapes`
_WORDS = b'password passwd secret token key _auth credential'.split()
# a secret's name (`leaving.SETTING` reads it) then `=` or `:`: only a file with one goes to the full rule
NAME = re.compile(rb'(?:password|passwd|secret|token|key|_auth|credential)[\w.-]*["\']?[ \t]*[=:]')
# one regex each: a regex of the three is slow
SPECIAL = [re.compile(x) for x in (rb'sg\.[a-z0-9_-]{16}', rb'sk[0-9a-f]{32}', rb'://[^\s:/@]*:[^\s:/@]{3,}@')]
EVERY = 5  # seconds between two lines of progress
SECONDS, BYTES = 300, 5000000  # the defaults of `tracked_look_seconds` and `tracked_look_bytes`
FOUND_SHOWN = 5  # tracked files that look like secrets named one by one; the rest are counted


def holds(data):
    """Whether `data` (a file's bytes) holds a secret, as `leaving.value_secret` says of its text: that one rule, run
    only on a file that holds a literal the rule needs."""
    # a letter that folds to an ASCII one (a long s, the Kelvin sign) is read as the rule reads it: folded
    low = data.lower() if data.isascii() else data.decode('utf-8', 'replace').casefold().replace('ı', 'i').encode()
    if (
        any(n in low for n in _ANCHORED + _SHAPED)
        or b'aws' in low
        and b'secret' in low
        or any(rx.search(low) for rx in SPECIAL)
        or any(n in low for n in _WORDS)
        and NAME.search(low)
    ):
        return bool(leaving.value_secret(data.decode('utf-8', 'replace')))
    return False


class Look:
    """What a look at the tracked files found and what it left unread: names only, never a value."""

    def __init__(self):
        self.found, self.big, self.binary, self.unopened, self.read, self.total, self.stopped = [], [], [], [], 0, 0, 0

    def unread(self):
        return len(self.big) + len(self.binary) + len(self.unopened) + self.stopped


def _part(job):
    """One chunk of files, read where it runs: (what holds a secret, the number read, too big, binary, not openable)."""
    root, names, head, over = job
    got = [[], 0, [], [], []]
    for name in names:
        if leaving.named(name):
            got[0].append(name)
            continue
        try:
            with open(Path(root) / name, 'rb') as f:
                data = f.read(head if over is None else over + 1)
        except OSError:
            got[4].append(name)
            continue
        if over is not None and len(data) > over:
            got[2].append(name)
        elif b'\0' in data[:4096]:
            got[3].append(name)
        else:
            got[1] += 1
            if holds(data):
                got[0].append(name)
    return got


_MEMO = []  # [(key, Look)]: the look at one state of the files, kept for the run


def look(root, head=1 << 20, over=None, seconds=None, say=None, jobs=4, chunk=100):
    """`_look`, once for the same files: a set-up that asks about one numbered line asks again, and the same files, read
    the same way, are the same look (the minutes a large project takes are not spent twice). The files are known by the
    index and by the size and time of each one that differs from it; a folder with no repository is read each time."""
    state = checkout_name(root)
    key = (str(root), state, head, over, seconds)
    if state and _MEMO and _MEMO[0][0] == key:
        return _MEMO[0][1]
    out = _look(root, head, over, seconds, say, jobs, chunk)
    _MEMO[:] = [(key, out)] * bool(state)
    return out


def _look(root, head=1 << 20, over=None, seconds=None, say=None, jobs=4, chunk=100):
    """A `Look` at the files git tracks in `root`. A file reads to its first `head` bytes, or, with `over` bytes, not
    at all when larger (it is counted); a file with a NUL in its first 4096 bytes is binary and counted; at `seconds`
    the look stops and counts the files it did not open. `say` gets a line of progress every few seconds. A large
    project is read by `jobs` processes, `chunk` files at a time."""
    r = run(['git', 'ls-files', '-z'], cwd=str(root))
    names = [n for n in r.stdout.split('\0') if n] if r.returncode == 0 else []
    out, start = Look(), time.monotonic()
    out.total, last, done, taken = len(names), start, 0, 0
    chunks = [(str(root), names[i : i + chunk], head, over) for i in range(0, len(names), chunk)]
    helpers = min(jobs, os.cpu_count() or 1)
    pool = (
        ProcessPoolExecutor(helpers, initializer=adapters.plain_signals)
        if say and len(names) > 4 * chunk and jobs > 1
        else None
    )
    futures = [pool.submit(_part, c) for c in chunks] if pool else []
    try:
        while done < len(names):
            try:
                part = futures[taken].result(timeout=1) if pool else _part(chunks[taken])
            except TimeoutError:  # a slow chunk: the time and the line of progress are still kept
                part = None
            except BrokenProcessPool:  # the helpers died: the rest is read here, a file at a time
                pool, part = None, _part(chunks[taken])
            if part:
                for mine, got in zip((out.found, None, out.big, out.binary, out.unopened), part):
                    mine is None or mine.extend(got)
                out.read += part[1]
                done += len(chunks[taken][1])
                taken += 1
            now = time.monotonic()
            if seconds and now - start > seconds:
                out.stopped = len(names) - done
                break
            if say and now - last > EVERY:
                last = now
                # the files of every finished chunk, in whatever order they finished: a slow file holds only its own
                real = sum(len(c[1]) for c, f in zip(chunks, futures) if f.done()) if pool else done
                say(
                    'looking for secrets in the files your project tracks: %d of %d files (%d seconds)'
                    % (max(done, real), len(names), now - start)
                )
    finally:
        for f in futures:
            f.cancel()
        pool and pool.shutdown(wait=False)
    return out


def said(lk, seconds, over):
    """The sentence for what a look left unread, or '' when it read every file: the files not read are not clean."""
    if not lk.unread():
        return ''
    parts = [
        '%d %s' % (n, why)
        for n, why in (
            (len(lk.binary), 'not plain text (for example images, archives or a file in another encoding)'),
            (len(lk.big), 'larger than %.1f MB' % (over / 1e6)),
            (len(lk.unopened), 'not openable'),
            (lk.stopped, 'never opened, because the look stopped at its limit of %g seconds' % seconds),
        )
        if n
    ]
    return (
        'I read %d of the %d files your project tracks for secrets; the others were left unread (%s). I do not know '
        'whether those hold any, so "none found" stands only for the files read. To read more, an engineer '
        'can raise tracked_look_seconds or tracked_look_bytes (docs/SETTINGS.md); the rest can be scanned by hand.'
    ) % (lk.read, lk.total, ', '.join(parts))


def progress(text):
    print(text, file=sys.stderr, flush=True)


def tracked_said(root, cfg=None):
    """What set-up says of an existing project: tracked files that hold a secret (names only), what it did not read,
    and what to switch on. The look is bounded by `tracked_look_seconds` and `tracked_look_bytes` of the settings; it
    keeps nothing in the project: set-up writes nothing before the owner's yes."""
    cfg = cfg or {}
    secs, over = cfg.get('tracked_look_seconds', SECONDS), cfg.get('tracked_look_bytes', BYTES)
    lk = look(root, over=over, seconds=secs, say=progress)
    kept = (said(lk, secs, over),) * bool(lk.unread())
    if lk.found:
        more = len(lk.found) - FOUND_SHOWN
        kept += (
            "In the %d of %d tracked files I read, %d look like secrets: %s%s. They are in the project's history, so "
            'each must be rotated (revoked and replaced), not only deleted%s'
            % (
                lk.read,
                lk.total,
                len(lk.found),
                ', '.join(lk.found[:FOUND_SHOWN]),
                ' and %d more' % more if more > 0 else '',
                '; the files not read may hold more' if lk.unread() else '',
            ),
        )
    return kept + (
        'Switch on GitHub secret scanning with push protection for the repository (Settings, Code security): an '
        "agent's own git can skip a local hook, and this is the stop that does not depend on the agent",
    )
