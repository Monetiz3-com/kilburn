"""The scan for what can put a project live: what it reads (`freshstart/deploysigns.py` holds the lists) and what it
could not read. Every place it could not read is an entry "not read: ...", never a "no"."""

import contextlib
import functools
import hashlib
import itertools
import json
import re
import subprocess
import threading
import time
from pathlib import Path

from sfk import common

from . import deploysigns as lists
from . import signkinds
from .surfacenames import few

NO_ORIGIN_FILES = 'not read: the files of the origin (no branch of it was read, so the checkout was)'
SHOWS_NO_BRANCH = 'not read: the origin shows no branch: I have read nothing of it'
NO_BRANCH_HERE = 'not read: the origin has no branch here yet'
COUNTS = {'read': 0, 'of': 0}  # files the last scan read, of those that might say whether anything goes live
FETCH = []  # the number of each careful place (`fetching`) that is open
CACHE = []  # [(key, result)]: what was read at one tip, shared by `signs` and `digest`
TREES = []  # [(key, result)]: which branch of the origin was resolved, for a minute
DAY = 86400
ONCE = []  # [the one result] while a check that asks many times is under `once`
COUNT = itertools.count(1)


@contextlib.contextmanager
def fetching():
    """Around set-up, doctor, the look and the moment a "no" is recorded: the origin is asked and fetched before it is
    read (once for a folder). Anywhere else the remote is not asked: the last fetch is read, and its age is said when
    it is more than a day."""
    FETCH.append(next(COUNT))
    try:
        yield
    finally:
        FETCH.pop()


def once(fn):
    """A check that asks the scan many times (each way out of a stop is tried on changed settings) reads the files once:
    the first result is every later answer while it runs, and is forgotten when it ends. The scan is slow on a large
    project, and the minute it is remembered for is not long enough for such a check."""

    @functools.wraps(fn)
    def run(*a, **k):
        outer = not ONCE
        ONCE.append(None) if outer else None
        try:
            return fn(*a, **k)
        finally:
            ONCE[:] = [] if outer else ONCE

    return run


def waiting(fn):
    """A command where a person waits for a careful answer (set-up, doctor): the origin is fetched when it is read."""

    @functools.wraps(fn)
    def run(*a, **k):
        with fetching():
            return fn(*a, **k)

    return run


def last_fetch(root, ref):
    """The time of the last fetch, from git's own files: the newest of FETCH_HEAD, the ref's reflog and the ref's own
    file (a clone writes the ref and no FETCH_HEAD); None when there is none."""
    times = []
    for name in ('FETCH_HEAD', ref, 'packed-refs'):
        path = Path(root, common.git(root, 'rev-parse', '--git-path', name, check=False).stdout.strip())
        if path.is_file():
            times.append(path.stat().st_mtime)
    log = common.git(root, 'log', '-g', '-1', '--date=unix', '--format=%gd', ref, check=False).stdout
    times += [int(x) for x in re.findall(r'@\{(\d+)\}', log)]
    return max(times) if times else None


def _branch(root):
    """The origin's default branch by what is here: its own HEAD ref (if the branch it names is there), else the only
    branch of it that was fetched, else the only one of the usual names (main, master); '' when that is not clear."""
    head = common.origin_head(root)  # the branch its HEAD names, when it is there
    own = common.git(root, 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin', check=False).stdout.split()
    names = [x.rsplit('/', 1)[-1] for x in own if not x.endswith('/HEAD')]
    usual = [x for x in names if x in ('main', 'master')]
    return head if head else names[0] if len(names) == 1 else usual[0] if len(usual) == 1 else ''


def tree(root, new=False):
    """(the origin's default branch as a ref, or '' to read the checkout; the places not read). Where a person waits
    (`fetching`) the origin is asked, fetched and read; elsewhere the remote is not asked: the local ref is read, and
    its age is said when it is over a day."""
    root = str(root)
    key = (root, FETCH[-1] if FETCH else 0, int(time.time() // 60), new)  # once for a folder in a careful place
    if TREES and TREES[0][0] == key:
        return TREES[0][1]
    TREES[:] = [(key, _tree(root, new))]
    return TREES[0][1]


def _held(root):
    """The entries the folder holds besides git's own folder (a file or a link, ignored or not), in any folder."""
    top = Path(root)
    return sorted(
        p.relative_to(top).as_posix()
        for p in top.rglob('*')
        if (p.is_symlink() or not p.is_dir()) and '.git' not in p.relative_to(top).parts
    )


def ref_ok(root, ref):
    """True when `ref` names a commit here."""
    return common.git(root, 'rev-parse', '--verify', '-q', ref + '^{commit}', check=False).returncode == 0


def keep_branch(root):
    """Where the owner's typed answer is recorded (a write, never a look): the default branch the origin names is kept
    in `refs/remotes/origin/HEAD`, so that doctor and the runner, which ask nothing, read the same branch that was
    read for the answer, and the answer stands for the same files afterwards. A copy whose `origin/HEAD` points at
    another branch than the one the origin names (a branch someone fetched first, a default that was renamed) is put
    right, since that pointer is only where this copy remembers the origin's choice."""
    with fetching():
        if 'origin' not in common.git(root, 'remote', check=False).stdout.split():
            return
        got = common.run(['git', '-C', str(root), 'ls-remote', '--symref', 'origin', 'HEAD'], timeout=20)
        found = re.search(r'^ref: refs/heads/(\S+)\tHEAD$', got.stdout, re.M) if got.returncode == 0 else None
        name = found.group(1) if found and '..' not in found.group(1) else ''  # as the remote itself says it
        if not re.fullmatch(r'[\w][\w./-]*', name) or common.origin_head(root) == name:
            return
        ref = 'refs/remotes/origin/' + name
        common.git(root, 'fetch', '-q', 'origin', check=False)
        if ref_ok(root, ref):
            from setupguard import guard  # a set-up that is refused puts the pointer back, a good one keeps it

            where = common.git(
                root, 'rev-parse', '--path-format=absolute', '--git-path', 'refs/remotes/origin/HEAD', check=False
            ).stdout.strip()
            pointer = Path(where)
            guard.before(pointer, pointer.read_text(encoding='utf-8') if pointer.is_file() else None, yes=True)
            guard.will(pointer, 'ref: %s\n' % ref)
            common.git(root, 'symbolic-ref', 'refs/remotes/origin/HEAD', ref, check=False)


def _tree(root, new=False):
    if 'origin' not in common.git(root, 'remote', check=False).stdout.split():
        return '', []
    from freshstart import older

    if why := older.address_problem(root):  # `origin` was repointed, or never confirmed: what it holds is not read
        return '', [NO_ORIGIN_FILES, 'not read: ' + why]
    out, asked = [], common.run(['git', '-C', root, 'ls-remote', 'origin'], timeout=20) if FETCH else None
    if asked and asked.returncode == 0 and not asked.stdout.strip():  # nothing listed cannot be told from all hidden
        held = _held(root) if new else []
        if new and not held and common.git(root, 'rev-parse', '--verify', '-q', 'HEAD', check=False).returncode:
            return '', []  # the owner said new, and the folder holds no file at all: there is nothing to read
        out += [SHOWS_NO_BRANCH] + [
            'not read: said to be new, but the folder holds %s' % few([common.shown_key(x) for x in held], 3)
        ] * bool(held)
    name = older.trunk(root) if FETCH else _branch(root)
    if not name:  # the remote could not be asked (or was not), and no local ref says: not sure, and said
        out.append('not read: the origin could not be asked which branch is its default')
    ref = 'refs/remotes/origin/' + (name or 'main')
    if FETCH:
        if common.run(['git', '-C', root, 'fetch', '-q', 'origin'], timeout=30).returncode:
            out.append('not read: the origin could not be fetched, so this is as of the last fetch')
    elif (when := last_fetch(root, ref)) is None or time.time() - when > DAY:
        day = time.strftime('%Y-%m-%d', time.gmtime(when)) if when else 'a date this folder does not know'
        out.append('not read: the origin was last fetched on %s: run doctor to look again' % day)
    if not ref_ok(root, ref):
        out += ['not read: the default branch of the origin is not known', NO_ORIGIN_FILES]
        if not common.git(root, 'for-each-ref', 'refs/remotes/origin', check=False).stdout.strip():
            out.append(NO_BRANCH_HERE)  # a new project whose origin holds no commit yet, or a clone with no refs
        ref = ''  # the checkout is read, and the checkout is not the origin's files
    return ref, out


def _state(blob, size):
    """'ok', 'cut' (longer than is read) or 'binary' (a NUL or a byte-order mark: not plain text)."""
    bom = blob.startswith((b'\xff\xfe', b'\xfe\xff'))  # a UTF-16 or UTF-32 mark; a UTF-8 mark is dropped on reading
    return 'binary' if b'\0' in blob or bom else 'cut' if size > lists.LIMIT else 'ok'


def _texts(root, ref, paths, free=False):
    """{path: (text, state)}: the state is `_state`'s, or 'gone' (cannot be read, text None) or 'left' (past the bytes
    one scan reads, text None). A ref is read by two git processes in all (the sizes, then the texts that are not too
    long); the checkout is read from disk."""
    out, used = {p: (None, 'gone') for p in paths}, 0
    if not ref:
        for p in paths:
            try:
                size = Path(root, p).stat().st_size
                if not free and used + min(size, lists.LIMIT) > lists.BYTES and signkinds.kind(p) > 1 and not _kit(p):
                    out[p] = (None, 'left')
                    continue
                used += min(size, lists.LIMIT)
                blob = Path(root, p).read_bytes()[: lists.LIMIT]
                out[p] = (blob.decode('utf-8-sig', 'replace'), _state(blob, size))
            except OSError:
                pass
        return out

    def git(args, names):
        cmd, env = common.safe_git(['git', '-C', str(root), *args])
        return subprocess.run(cmd, env=env, input=''.join(n + '\n' for n in names).encode(), capture_output=True)

    plain = [p for p in paths if '\n' not in p]
    sizes = git(['cat-file', '--batch-check'], ['%s:%s' % (ref, p) for p in plain]).stdout.decode('utf-8', 'replace')
    small = []
    for p, line in zip(plain, sizes.split('\n')):
        f = line.split()
        if len(f) == 3 and f[1] == 'blob':
            size = int(f[2])
            room = (
                free or used + size <= lists.BYTES or signkinds.kind(p) < 2 or _kit(p)  # the kit's own files are read
            )  # workflows and build files are read whatever the budget
            out[p] = ('', 'cut') if size > lists.LIMIT else ('', 'ok') if room else (None, 'left')
            used += size * (out[p][1] == 'ok' and signkinds.kind(p) > 1)
            small += [p] * (out[p][1] == 'ok')
    data = git(['cat-file', '--batch'], ['%s:%s' % (ref, p) for p in small]).stdout
    at = 0
    for p in small:
        head = data[at : data.index(b'\n', at)].split()
        start = data.index(b'\n', at) + 1
        if len(head) != 3:
            out[p], at = (None, 'gone'), start
            continue
        blob, at = data[start : start + int(head[2])], start + int(head[2]) + 1
        out[p] = (blob.decode('utf-8-sig', 'replace'), _state(blob, len(blob)))
    return out


def _listed(root, ref):
    """(every tracked file, the places not read, whether git can search them): a folder with no git is walked."""
    r = common.git(root, *(('ls-tree', '-r', '--name-only', '-z', ref) if ref else ('ls-files', '-z')), check=False)
    if r.returncode == 0:
        return [x for x in r.stdout.split('\0') if x], [], True
    if ref or common.git(root, 'rev-parse', '--git-dir', check=False).returncode == 0:
        return [], ['not read: the list of files of %s' % (ref or 'the folder')], True
    return [str(p.relative_to(root)) for p in Path(root).rglob('*') if p.is_file() and '.git' not in p.parts], [], False


LISTED = {}  # {folder: the files its last read listed}
TIPS = {}  # {folder: the commit its last read was of, or '' for a checkout}


def _inert(path):
    """True for the kit's own plan, history and id files, which quote old rows that name a deployment or a release and
    run nothing (notes are left out of what is searched already). A change to one of them never voids an answer."""
    return path.startswith(lists.KIT_OWN) or path.endswith('.ids.json')


def shows_sign(root, paths):
    """The paths among `paths` that show a deploy sign now, each read whatever the budget of the scan (up to the limit
    of one file): a name or a verb of the kinds the scan looks for. Notes and the kit's own plan files show none."""
    ref, _ = tree(root)
    paths = [p for p in paths if not _inert(p) and not p.lower().endswith(('.md', '.txt', '.rst'))]
    texts = _texts(Path(root), ref, paths, free=True)
    flows = ('.github/workflows/', '.github/actions/')
    out = []
    for p in paths:
        text, state = texts.get(p, (None, 'gone'))
        if _kit(p) and _data(p, text, state):
            continue
        by_name = bool(lists.NAMED.search(p))
        by_text = text is not None and (
            any(x.search(text) for x in (lists.VERB, lists.KUBE)) or (p.startswith(flows) and lists.FLOW.search(text))
        )
        if by_name or by_text:
            out.append(p)
    return out


def _kit(path):
    """True for a file the kit generates in `.factory/`: its own named files, and data under its own folders. It is
    left out only while its text is what its name says (`_data`)."""
    name = path[len('.factory/') :]
    return path.startswith('.factory/') and (
        name in lists.KIT_FILES or (name.split('/')[0] in (*lists.KIT_DIRS, 'packs') and name.endswith(lists.KIT_DATA))
    )


def _data(path, text, state):
    """True when a file of the kit's own is data: it is plain, does not start `#!`, parses as JSON when it is `.json`
    or `.jsonl`, and holds no sign word when it is notes or a log."""
    if text is None or state != 'ok' or text.startswith('#!'):
        return False
    if path.endswith(('.json', '.jsonl')):
        try:
            [json.loads(x) for x in (text.splitlines() if path.endswith('l') else [text]) if x.strip()]
            return True
        except ValueError:
            return False
    return not any(x.search(text) for x in (lists.VERB, lists.KUBE))


BEAT = 10.0  # seconds: a step where a person waits says it is working this often, no oftener


def _scan(root, cfg, new=False):
    """`_scan_files`, with a line every BEAT seconds where a person waits: a big project is read for a while, and a step
    that says nothing looks like one that hangs."""
    done = threading.Event()

    def beat():
        n = 0
        while not done.wait(BEAT):
            n += 1
            print('still reading the files of your project for deploy signs (%d seconds)' % (n * BEAT), flush=True)

    thread = threading.Thread(target=beat, daemon=True) if FETCH else None
    if thread:
        thread.start()
    try:
        return _scan_files(root, cfg, new)
    finally:
        done.set()
        if thread:
            thread.join(5)  # no line comes after the scan has ended


def _content(path):
    """The hash of what a file holds ('' when it cannot be read)."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ''


def checkout_name(root):
    """A name for what the checkout holds, so that it is read once while it holds the same: the index (each tracked
    file and its content) and the content of each file that differs from it (few); '' for no repository. A file edited
    to the same size with its time put back is another name: the time and the size are not what is read."""
    listed = common.git(root, 'ls-files', '-s', '-z', check=False)
    if listed.returncode:
        return ''
    changed = common.git(root, 'ls-files', '-m', '-z', check=False).stdout.split('\0')
    seen = [(n, _content(Path(root, n))) for n in changed if n and Path(root, n).exists()]
    return hashlib.sha256(json.dumps([listed.stdout, seen]).encode()).hexdigest()


def _records_out(result, own):
    """`result` without the kit's own records under the approval store (`own`, a folder of the project or nothing)."""
    gone = lambda p: p.startswith(own) and bool(lists.RECORD.fullmatch(Path(p).name))  # noqa: E731
    return [x for x in result[0] if not gone(x)], {k: v for k, v in result[1].items() if not gone(k)}


def _scan_files(root, cfg, new=False):
    """(the signs and the places not read, the text of each sign), read once for the tip it read."""
    if ONCE and ONCE[0] is not None:
        return ONCE[0]
    root = Path(root)
    ref, unread = tree(root, new)
    unread = list(unread)  # the memo of `tree` is not added to
    tip = common.git(root, 'rev-parse', ref, check=False).stdout.strip() if ref else checkout_name(root)
    TIPS[str(root)] = tip if ref else ''
    key = (str(root), tip, tuple(unread))  # what is read is what the tree holds: the settings do not change it
    top = root.resolve()
    store = Path(str((cfg or {}).get('approval_store') or '/nowhere')).resolve()
    own = str(store.relative_to(top)) + '/' if store.is_relative_to(top) and store != top else '\0'
    if tip and (hit := next((c[1] for c in CACHE if c[0] == key), None)):
        shown = _records_out(hit, own)  # the kit's own records under the store are left out of what is shown
        signkinds.SEEN.clear()
        signkinds.SEEN.update(shown[1])
        return shown
    names, more, git_ok = _listed(root, ref)
    LISTED[str(root)] = set(names)  # every file the read could see: a recorded file that is still here is not removed
    unread += more
    kit = Path(__file__).resolve().parents[2]
    rel = str(kit.relative_to(top)) + '/' if kit.is_relative_to(top) and kit != top else None
    here = (rel,) if rel and not any(n.startswith(rel) for n in names) else ()  # the running kit, untracked
    names = [n for n in names if not n.startswith(here or '\0')]
    names = [n for n in names if not _inert(n)]  # the kit's own plan files can run nothing
    mine = [n for n in names if _kit(n)]  # the kit's own files: data while their text says so
    names = [n for n in names if not _kit(n)]
    known = set(names)
    found = {n for n in names if lists.NAMED.search(n)}
    if '.gitmodules' in known:
        unread.append('not read: .gitmodules (the code of a submodule is not in this repository)')

    def search(pattern):
        find = ['grep', *([] if git_ok else ['--no-index']), '-l', '-z', '-i', '-E', pattern, *([ref] if ref else [])]
        return common.git(root, *find, '--', '.', *lists.DOCS, check=False)

    r = search(lists.LOOSE)
    if r.returncode > 1 or r.stderr.strip():
        unread.append('not read: the search of the files failed (%s)' % (r.stderr.strip()[:80] or r.returncode))
    elif (
        git_ok
        and not r.stdout
        and any(not n.endswith(('.md', '.txt', '.rst')) for n in names)
        and not search('.').stdout
    ):
        unread.append('not read: the search of the files found nothing, not even a character, so none was searched')
    hits = [h for h in (x[len(ref) + 1 :] if ref else x for x in r.stdout.split('\0')) if h in known]
    hits.sort(key=lambda h: (signkinds.kind(h), h))  # workflows, build files, code, then documents and data
    callers = [n for n in names if lists.CALLERS.search(n)]
    flows = [n for n in names if n.startswith(('.github/workflows/', '.github/actions/'))]  # always read
    texts = _texts(
        root, ref, list(dict.fromkeys(flows + mine + callers + sorted(found)[: lists.MAX] + hits[: lists.MAX]))
    )
    why = {'gone': 'it cannot be read', 'cut': 'it is longer than is read', 'binary': 'not plain text'}
    for h in dict.fromkeys(hits[: lists.MAX] + callers + flows):
        if texts[h][1] in why:
            unread.append('not read: %s (%s)' % (h, why[texts[h][1]]))
    for h in dict.fromkeys(hits[: lists.MAX] + flows):
        text = texts[h][0] or ''
        flow = h in flows
        if any(x.search(text) for x in (lists.VERB, lists.KUBE)) or (flow and lists.FLOW.search(text)):
            found.add(h)
    found |= {m for m in mine if not _data(m, *texts[m])}  # a script, or notes that name a sign, among the kit's own
    values = {}
    try:  # the settings that run a release or an apply after a landing are a sign by their key
        settings = json.loads((texts.get('.factory/config.json') or ('{}',))[0] or '{}')
        values = {
            'settings: %s' % k: str(settings[k]) for k in lists.SETTING_SIGNS if str(settings.get(k) or '').strip()
        }
    except (ValueError, AttributeError):
        unread.append("not read: the file of the project's own settings could not be understood")
    for h in [n for n in callers if n not in found]:  # a Makefile or package file that runs a sign
        text = texts[h][0] or ''
        if any(f in text or (len(Path(f).name) > 3 and Path(f).name in text) for f in found if '/' in f or '.' in f):
            found.add(h)
    left = hits[lists.MAX :] + [p for p in texts if texts[p][1] == 'left']
    COUNTS.update(read=len(texts) + len(hits[lists.MAX :]) - len(left), of=len(texts) + len(hits[lists.MAX :]))
    more = [
        'not read: %d more files were left (the first: %s; kinds: %s)'
        % (len(left), ', '.join(left[:5]), signkinds.kinds(left))
    ] * bool(left)
    shown = {f: (texts.get(f) or ('', ''))[0] or '' for f in found}
    esc = lambda p: './' + p if p.startswith(('not read', 'settings:')) else p  # noqa: E731  (a name is no marker)
    shown = {esc(k): v for k, v in shown.items()}
    found = {esc(f) for f in found}
    signkinds.SEEN.clear()
    signkinds.SEEN.update(shown, **values)
    result = signkinds.ordered(found | set(values)) + sorted(set(unread)) + more, dict(shown, **values)
    failed = any(str(x).startswith(lists.FAILED_READ) for x in result[0])  # a failed read is read again
    # a read that hit the cap is as it will be: kept; four reads are kept, so that asking with other settings is no read
    CACHE[:] = ([(key, result)] + [c for c in CACHE if c[0] != key])[:4] if tip and not failed else CACHE
    result = _records_out(result, own)
    ONCE[:] = [result] * len(ONCE)
    return result


def signs(root, cfg=None, new=False):
    """The paths of every tracked file that holds a deploy sign, at any depth, the settings that run a release, then
    each place not read as "not read: ...". The kit's own generated files in `.factory/`, and the folder of the running
    kit when it sits untracked inside the project, are not the project's."""
    return list(_scan(root, cfg, new)[0])


def members(root, cfg=None):
    """{path: a short hash of its text} for every entry that stands for the owner's typed answer: the files that hold a
    deploy sign, the settings that run a release, and each place that was not read. Not part of it: how old the read is,
    its totals, and the kit's own files (`lists.KIT_OWN`: its plan, history and id files)."""
    found, texts = _scan(root, cfg)
    found = [p for p in found if not p.startswith(lists.ABOUT_THE_READ) and not p.startswith(lists.KIT_OWN)]
    found = [p for p in found if not re.match(r'not read: \d+ more files were left', p)]  # no totals
    return {p: hashlib.sha256((texts.get(p) or '').encode('utf-8', 'replace')).hexdigest()[:16] for p in found}


def head(files, partly=False, tip=''):
    """The version of the owner's answer for `files` (`members`): one hash of the names and the short hashes of the
    files, then how many there are (and "partly" for the owner's own check over a scan that was cut). The answer is of
    these files: one added or changed voids it, one removed not."""
    h = hashlib.sha256()
    for p in sorted(files):  # by path: the order of the list never voids an answer
        h.update(('%s\0%s\0' % (p, files[p])).encode('utf-8', 'replace'))
    over = ':partly:%s' % tip if partly else ''  # `partly`: over a scan cut by its budget, and the commit it read
    return '%s:%d%s' % (h.hexdigest(), len(files), over)


def parts(version):
    """(whether a version is of the owner's own check over a cut scan, the commit that scan read) of a version."""
    got = str(version).split(':')
    return len(got) > 2 and got[2] == 'partly', got[3] if len(got) > 3 else ''


def digest(root, cfg=None):
    """The version of the owner's answer: `head` of the entries now (`members`)."""
    return head(members(root, cfg))
