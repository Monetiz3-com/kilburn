"""What keeps set-up and install from leaving a folder half done, in one place: the one sentence for a master document
already in place (the refusal that uses it is `master_collision` in `sfk/plan.py`), the lock that lets one set-up or
install run in a folder at a time, the marker that shows a run was killed part way (and takes back exactly the files
that run wrote), the probe of the records folder before the first call to GitHub, the words for what stays on GitHub
when a run stops, and the choice of a branch set-up may replace. It decides nothing about what lands. Standard
library only."""

import contextlib
import hashlib
import json
import os
import shlex
import shutil
import tempfile
import threading
import time
from pathlib import Path

from hostos import procs, textio

from sfk.common import FactoryError, run
from sfk.words import say

MARKER, LOCK = 'kilburn-setup-unfinished.json', 'kilburn-setup.lock'
SCRATCH = 'kilburn-scratch-'  # the folder name the proof's scratch copies are made under
MAX_AGE = 24 * 3600  # a lock older than this many seconds is taken over whatever process holds that number now
HELD = set()  # (folder, thread) of the locks this process holds: a run inside a run is allowed, a second thread is not
NOW = []  # the runs open now, innermost last
KEPT = []  # what the open run made on GitHub: (call, arguments, result, whether the call went through)
SAYS = {  # each call that makes something on GitHub, and how it is named when it stays there
    'create_label': lambda a, r: 'the labels the flow uses',
    'create_issue': lambda a, r: 'the status issue #%s' % (r or {}).get('number'),
    'create_branch': lambda a, r: 'the settings branch %s' % a[0],
    'put_file': lambda a, r: 'the settings branch %s' % a[0],
    'create_pr': lambda a, r: 'the settings pull request #%s' % (r or {}).get('number'),
}


MASTER_TAKEN = (
    'The factory keeps its master requirements document in %s and your project already has a file there, so '
    'nothing is written until that is settled: keep your file where it is by adding to it one line that reads %s, '
    'the requirement lines, one line that reads %s, and the headings Architecture and Outside services filled in, '
    'then run the command again, and it changes nothing else in your file'
)  # the one sentence for a project that already has its own file where the master document goes


def _dir(root):
    """Where the lock and the marker live: the project's git folder (a check of the project's own never sees them), else
    its `.factory` folder."""
    git = Path(root) / '.git'
    return git if git.is_dir() else Path(root) / '.factory'


def _alive(pid):
    try:
        return procs.alive(int(pid))
    except (TypeError, ValueError):
        return False


def _birth(pid):
    """When the process `pid` started, as the system says it, or '': a process id that now belongs to another program
    has another start time than the one the lock wrote down."""
    try:
        return Path('/proc/%d/stat' % int(pid)).read_text(encoding='utf-8').rsplit(')', 1)[1].split()[19]
    except (OSError, ValueError, IndexError, TypeError):
        pass
    try:
        got = run(['ps', '-o', 'lstart=', '-p', str(int(pid))], timeout=10)
    except (OSError, ValueError, TypeError, FactoryError):
        return ''
    return got.stdout.strip() if got.returncode == 0 else ''


def _when(t):
    return time.strftime('%Y-%m-%d %H:%M', time.localtime(t if isinstance(t, (int, float)) else 0))


def _read(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _hash(data):
    """The hash of a text, of a file's bytes (given as a Path), or None for a file that is not there."""
    try:
        data = data.read_bytes() if isinstance(data, Path) else data.encode() if data is not None else None
    except OSError:
        data = None
    return None if data is None else hashlib.sha256(data).hexdigest()


def _put(path, data):
    """Written whole or not at all: a reader never sees half a marker or half a lock."""
    tmp = Path('%s.%d.tmp' % (path, os.getpid()))
    textio.write_text(tmp, json.dumps(data))
    os.replace(str(tmp), str(path))


def _records(root):
    return Path(root).resolve().parent / '.factory-records' / Path(root).resolve().name


def _inside(root, p):
    """Whether `p` is a place a run of this folder may write and the clean-up may touch: inside the project or its
    records folder once every link is followed, and itself no link. A marker is a file anyone can write."""
    p = Path(p)
    if p.is_symlink():
        return False
    where = Path(os.path.realpath(str(p)))
    return any(where != b and b in where.parents for b in (Path(root).resolve(), _records(root)))


def _known(root, p):
    """Whether `p` is one of the files set-up or install writes, by the tables they write from: a marker is a file
    anyone can write, and a forged row with a file's own hash must not have it deleted or overwritten."""
    from onboarding import setup, wizard

    p = Path(os.path.realpath(str(p)))
    if _records(root) in p.parents:
        return p.name in ('for-whoever-administers-github.txt', 'kit-setup-digest')
    rel = p.relative_to(Path(root).resolve()).as_posix()
    kit = {d for _, d in wizard.PLAN_TEMPLATES} | {'.gitignore', 'README.md', 'CLAUDE.md', setup.CARD_TEMPLATE}
    kit |= {x.relative_to(d).as_posix() for d in (setup.KIT / 'templates' / 'starter').iterdir() for x in d.rglob('*')}
    return (
        rel in kit
        or rel.startswith(('.factory/config.json', '.factory/packs/project/', '.factory/work/handover/'))
        or rel
        in ('.factory/lessons.md', '.git/kit-setup-digest', '.git/kit-made.json', '.git/refs/remotes/origin/HEAD')
        or rel in ('.git/info/exclude', 'docs/program/PRD.md')
        or (rel.startswith('.claude/skills/') and p.name == 'SKILL.md')
    )


def _rows(root):
    """(the marker's rows that read, the rows that do not, as short texts)."""
    files = _read(_dir(root) / MARKER).get('files')
    ok = lambda e: isinstance(e, dict) and isinstance(e.get('path'), str) and isinstance(e.get('old') or '', str)  # noqa: E731
    files = files if isinstance(files, list) else []
    return [e for e in files if ok(e)], [str(e)[:40] for e in files if not ok(e)]


def _shown(root, p):
    ours = _inside(root, p) and _known(root, p)
    return os.path.relpath(p, str(root)) if ours else "%s (outside this project or not set-up's: not touched)" % p


def _take(root, what, out):
    """The lock of this folder, or a refusal naming the run that holds it. A lock whose process is gone, whose process
    id now belongs to another program, or that is older than a day is taken over, one starter at a time (the gate), and
    the owner is told so."""
    path, me = _dir(root) / LOCK, (str(Path(root).resolve()), threading.get_ident())
    if me in HELD:
        return False
    path.parent.mkdir(exist_ok=True)
    gate = path.with_name(LOCK + '.takeover')
    for _ in range(200):
        mine = Path('%s.%d.%d.tmp' % (path, os.getpid(), threading.get_ident()))
        textio.write_text(
            mine, json.dumps({'pid': os.getpid(), 'birth': _birth(os.getpid()), 'started': time.time(), 'what': what})
        )
        try:
            os.link(str(mine), str(path))  # made whole, or refused because one exists
            HELD.add(me)
            return True
        except FileExistsError:
            info = _read(path)
        finally:
            mine.unlink()
        pid, kind = info.get('pid'), info.get('what') or 'set-up'
        if not isinstance(pid, int):
            raise FactoryError(
                'The lock file %s cannot be read, so I cannot tell whether a set-up or install is running here. If '
                'none is, delete that file and run this again.' % path
            )
        born, started = _birth(pid), info.get('started')
        why = (
            'that process is gone'
            if not _alive(pid)
            else 'that process id now belongs to another program'
            if info.get('birth') and born and born != info['birth']
            else 'it is more than a day old'
            if isinstance(started, (int, float)) and time.time() - started > MAX_AGE
            else ''
        )
        if not why:
            raise FactoryError(
                'Another %s is running here, started at %s (process %s). Let it finish, or stop it, then run this '
                'again.%s'
                % (
                    kind,
                    _when(started),
                    pid,
                    '' if born else ' (This system gives no start time, so a lock is held until it is a day old.)',
                )
            )
        try:  # one starter at a time may take a stale lock over: the others look again at what is there then
            os.close(os.open(str(gate), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            with contextlib.suppress(OSError):
                seen = gate.stat().st_mtime
                if time.time() - seen > 30 and gate.stat().st_mtime == seen:  # a starter that died holding the gate
                    gate.unlink()
            time.sleep(0.02)
            continue
        try:
            if _read(path) == info:  # still the lock judged stale, not one made in the meantime
                out(
                    'The lock of an earlier %s (started at %s, process %s) was left behind and %s, so I took it '
                    'over.' % (kind, _when(started), pid, why)
                )
                path.unlink(missing_ok=True)
        finally:
            gate.unlink(missing_ok=True)
    raise FactoryError('Another set-up or install is taking the lock of this folder at this moment; run it again.')


class Trail:
    """The files one run writes, written down before each one: a killed run leaves this list, and `clean` takes back
    exactly those files, never one that changed since."""

    def __init__(self, root, what):
        self.root, self.what, self.old = Path(root), what, _rows(root)[0]  # an earlier run's list is kept
        self.mine, self.dirs, self.scratch, self.started = [], [], [], time.time()
        self.head = run(['git', '-C', str(root), 'rev-parse', '-q', '--verify', 'HEAD']).stdout.strip()

    def save(self):
        path = _dir(self.root) / MARKER
        path.parent.mkdir(exist_ok=True)
        _put(
            path,
            {
                'what': self.what,
                'pid': os.getpid(),
                'started': self.started,
                'files': self.old + self.mine,
                'scratch': self.scratch,
                'head': self.head,
            },
        )

    def before(self, path, old, keep=False, yes=False):
        """Called before a file is written for the first time, with the text it had (None: it was not there). `keep`:
        a file the owner is told to keep (the administrator's list, the note for tomorrow): the clean-up leaves it.
        `yes`: a write the owner typed a yes to: a run that ends well keeps it, one that stops takes it back."""
        path = Path(path)
        for d in reversed(path.parents):
            if not d.exists() and str(d) not in self.dirs and self.root.resolve() in d.resolve().parents:
                self.dirs.append(str(d))
        self.mine.append(
            {
                'path': str(path),
                'old': old,
                'old_digest': _hash(old),
                'digests': [],
                'dirs': list(self.dirs),
                'keep': keep,
                'yes': yes,
            }
        )
        self.save()

    def will(self, path, text):
        """Called just before `text` is written to `path`, by the formatter or by the run: its hash is on disk first, so
        a kill after the write still leaves a way to tell the run's own text from an owner's edit."""
        for e in self.mine:
            if e['path'] == str(path):
                e['digests'].append(_hash(text))
        self.save()

    def finish(self):
        marker = _dir(self.root) / MARKER
        if self.old:  # an earlier run's files are still waiting for the owner's word
            self.mine = []
            self.save()
        else:
            marker.unlink(missing_ok=True)


def before(path, old, keep=False, yes=False):
    """The hook of the journal: a file is about to be written."""
    if NOW:
        NOW[-1].before(path, old, keep, yes)


def undo_yes():
    """A run that stops after the owner's yes: what the yes wrote goes back with the rest. True when there was such a
    write (the caller says so), so the owner is never left with two lines in a file and a message that says none."""
    said = bool(NOW) and any(e.get('yes') and not e.get('keep') for e in NOW[-1].mine)
    said and undo()
    return said


def kept_yes():
    """A run that ends well: what the owner said yes to stays, and is no longer the run's to take back."""
    for e in NOW[-1].mine if NOW else ():
        e['keep'] = e['keep'] or bool(e.get('yes'))


def will(path, text):
    if NOW:
        NOW[-1].will(path, text)


def write(path, text, keep=False, yes=False):
    """A file written outside the journal (the administrator's list) goes into the marker too. `yes`: a run that ends
    well keeps it and one that stops takes it back (see `before`)."""
    path = Path(path)
    before(path, path.read_text(encoding='utf-8') if path.is_file() else None, keep, yes)
    will(path, text)
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, text)


def unfinished(root, now=False):
    """The sentence doctor and the next set-up say when an earlier run was killed part way, or ''."""
    info = _read(_dir(root) / MARKER)
    files, bad = _rows(root)
    if not (files or bad) or (not now and _alive(info.get('pid')) and (_dir(root) / LOCK).exists()):
        return ''
    return (
        'An earlier %s did not finish (it started at %s and wrote %d file(s): %s)%s. Run set-up again and it offers to '
        'take back those files, and only those'
        % (
            info.get('what') if isinstance(info.get('what'), str) else 'set-up',
            _when(info.get('started')),
            len(files),
            ', '.join(_shown(root, e['path']) for e in files),
            '; %d row(s) of its list could not be read and are skipped: %s' % (len(bad), ', '.join(bad)) if bad else '',
        )
    )


def _genuine(root, e, head, started):
    """Whether a row of a marker can be the run's own, for a file the owner may own too (README, .gitignore): a file
    said to be new must be one git does not track and that was made after the run began; a file said to have had old
    text must have had that text, by its hash, at the commit the run started from."""
    p = Path(e['path'])
    rel = os.path.relpath(os.path.realpath(str(p)), str(Path(root).resolve()))
    if e['old'] is None:
        tracked = run(['git', '-C', str(root), 'ls-files', '--error-unmatch', '--', rel]).returncode == 0
        return not tracked and isinstance(started, (int, float)) and p.stat().st_mtime >= started - 2
    got = run(['git', '-C', str(root), 'show', '%s:%s' % (head, rel)]) if head else None
    return bool(got) and got.returncode == 0 and _hash(got.stdout) == _hash(e['old']) == e.get('old_digest')


def _back(root, files, head=None, started=None, strict=True):
    """Takes back the files of `files` (rows of a marker): a file made is deleted, one changed gets its old text; one
    that anyone changed since, that lies outside the project or that set-up does not write is left, and named."""
    left = []
    for e in reversed(files):
        p = Path(e['path'])
        if not (_inside(root, p) and _known(root, p)):
            left.append(_shown(root, p))
        elif p.exists() and _hash(p) != e.get('old_digest'):  # a file as it was before the run has nothing to take back
            if _hash(p) not in (e.get('digests') if isinstance(e.get('digests'), list) else []) or (
                strict and not _genuine(root, e, head, started)
            ):
                left.append(_shown(root, p))
            elif e['old'] is None:
                p.unlink()
            else:
                textio.write_text(p, e['old'])
    for e in reversed(files):
        for d in reversed(e.get('dirs') if isinstance(e.get('dirs'), list) else []):
            if isinstance(d, str) and _inside(root, d):
                with contextlib.suppress(OSError):
                    Path(d).rmdir()
    return left


def undo():
    """What the open run has written, taken back: a run that stops on its own says "nothing was kept" truly."""
    if NOW:
        _back(
            NOW[-1].root, [e for e in NOW[-1].mine if not e.get('keep')], strict=False
        )  # nobody wrote them but the run
        NOW[-1].mine = [e for e in NOW[-1].mine if e.get('keep')]  # what the owner is told to keep stays
        NOW[-1].save()


def clean(root, out):
    """Takes back what the unfinished run wrote, and its scratch folders (see `_back`)."""
    root = Path(root)
    files, bad = _rows(root)
    info = _read(_dir(root) / MARKER)
    left = _back(root, files, info.get('head'), info.get('started')) + [
        'a row that could not be read: %s' % b for b in bad
    ]
    scratch = info.get('scratch')
    for d in scratch if isinstance(scratch, list) else []:
        if isinstance(d, str) and Path(d).name.startswith(SCRATCH) and _inside(root, d):
            shutil.rmtree(d, ignore_errors=True)
    (_dir(root) / MARKER).unlink(missing_ok=True)
    out(
        'I took back what the earlier run wrote.'
        + (
            " Left alone (not the run's text, an edit made during the run included, or not a file set-up writes): %s."
            % '; '.join(left)
            if left
            else ''
        )
    )


@contextlib.contextmanager
def scratch():
    """The proof's scratch copies are made in a folder of their own, written in the marker first, so a kill leaves
    them listed for the clean-up and a failed proof leaves none."""
    if not NOW:
        yield
        return
    trail, old = NOW[-1], tempfile.tempdir
    folder = _dir(trail.root) / ('%s%d' % (SCRATCH, os.getpid()))
    folder.mkdir(exist_ok=True)
    trail.scratch.append(str(folder))
    trail.save()
    tempfile.tempdir = str(folder)
    try:
        yield
    finally:
        tempfile.tempdir = old
        shutil.rmtree(folder, ignore_errors=True)
        trail.scratch.remove(str(folder))
        trail.save()


def prove_words(e):
    """What a server that did not start means, as the three sentences the owner reads."""
    return [
        say(
            'The server %s did not start (exit %d%s)' % (e.name, e.code, ': ' + e.detail if e.detail else ''),
            'So nothing that needs it could be tested, and this says nothing about your code',
            'Change the start or the ready command of that server in %s, a change of its own for the owner to approve'
            % (getattr(e, 'path', '') or 'its pack'),
        )
    ]


def deleted_settings(root, run_git):
    """The refusal for a folder whose settings were deleted by hand while a branch of origin holds them (the file that
    named the main branch is the one that is gone: git is asked for origin's default branch, then for the others), or
    '': asking everything again would put a pull request that reverts those settings."""
    from freshstart.older import trunk

    from sfk.common import config_path

    rel = config_path(root).relative_to(root).as_posix()
    if config_path(root).exists():
        return ''
    heads = run_git(['git', '-C', str(root), 'for-each-ref', '--format=%(refname:short)', 'refs/remotes/origin']).stdout
    for main in dict.fromkeys([trunk(root)] + [x[len('origin/') :] for x in heads.split() if x.startswith('origin/')]):
        if run_git(['git', '-C', str(root), 'show', 'refs/remotes/origin/%s:%s' % (main, rel)]).returncode == 0:
            return (
                'This project is already set up: its settings are on %s, and the file %s was deleted here. Restore it '
                'with `git checkout origin/%s -- %s` and run set-up again if you mean to change them'
                % (main, rel, main, rel)
            )
    return ''


def kept_files(root):
    """What set-up says when it ends with its files kept and nothing sent (a run driven by answers): that this project
    is not set up yet, and the exact commands that remove what it wrote."""
    assert os.path.isabs(str(root)), 'kept_files names the project by its absolute path'
    root = Path(root).resolve()  # a path the run wrote is its resolved name: a folder behind a link is one folder
    named = lambda p: os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))  # noqa: E731  (a link at the end is kept)
    rel = lambda ps: ' '.join(shlex.quote(os.path.relpath(named(p), str(root))) for p in sorted(ps))  # noqa: E731
    mine = NOW[-1].mine if NOW else []  # every file the run wrote that git sees: not the git folder's own, not beside
    before = {
        e['path']: e['old']
        for e in mine
        if not os.path.relpath(named(e['path']), str(root)).startswith(('.git/', '..'))
    }
    new, old = [p for p, t in before.items() if t is None], [p for p, t in before.items() if t is not None]
    root_q = shlex.quote(str(root))
    cmds = [
        'git -C %s %s -- %s' % (root_q, verb, rel(ps)) for verb, ps in (('clean -fx', new), ('checkout', old)) if ps
    ]
    return (
        'The settings are written in this folder and NOT sent to GitHub: this project is not set up yet. Run set-up '
        'again to send them, or remove them with: %s' % '; '.join(cmds)
    )


DECLINED = (
    'You chose not to send the settings to GitHub, so I put back everything I wrote and nothing is left half done '
    'here. Run set-up again when you want to send them.'
)


@contextlib.contextmanager
def session(root, what, out=print, ask=None, answers=None):
    """One set-up or install in this folder at a time, with the list of what it writes. An earlier run that was killed
    is said, and set-up takes its files back when asked (install only says it; a set-up with answers given and no
    answer to that is refused, with the marker kept)."""
    root = Path(root)
    took = _take(root, what, out)
    made = took and not _dir(root).exists()
    trail = None
    try:
        if took and not NOW:
            KEPT.clear()
        if took and (why := unfinished(root, True)):
            out(why)
            go = 'later'  # install only says it
            if answers is not None:
                go = answers.get('unfinished_cleanup')
            elif ask:
                go = ask('Take them back now (y/n)')
            if go is None:
                raise FactoryError(why + '. Answer unfinished_cleanup: y to take them back, n to leave them.')
            if str(go).strip().lower() in ('y', 'yes'):
                clean(root, out)
            elif go != 'later':
                (_dir(root) / MARKER).unlink(missing_ok=True)
                out('They stay as they are, and nothing tracks them any more.')
        trail = Trail(root, what) if took else None
        if trail:
            NOW.append(trail)
        try:
            yield trail
        except BaseException:  # a run that stops takes back what the owner's yes wrote, whoever ran it
            trail and undo_yes()
            raise
    finally:
        if trail:
            NOW.pop()
            trail.finish()
        if took:
            (_dir(root) / LOCK).unlink(missing_ok=True)
            HELD.discard((str(root.resolve()), threading.get_ident()))
            if made:
                with contextlib.suppress(OSError):
                    _dir(root).rmdir()


def records_problem(root):
    """Why the records folder beside the project cannot be written, or '': tried before the first call to GitHub, so a
    run that cannot finish stops before it has made anything there."""
    folder = Path(root).parent / '.factory-records' / Path(root).resolve().name
    if any(x.is_symlink() for x in (folder, folder.parent)):
        return (
            'The records folder %s is a link, and set-up does not write through a link. I have not touched GitHub: '
            'replace it with a real folder, then run set-up again' % folder
        )
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ('.probe-%d' % os.getpid())
        textio.write_text(probe, 'x')
        probe.unlink()
    except OSError as e:
        return (
            'The records folder %s cannot be written (%s), and set-up keeps the approval records and the list for '
            'the administrator there. I have not touched GitHub: make the folder writable, then run set-up again'
            % (folder, e.strerror or e)
        )
    return ''


class Watch:
    """A GitHub account as set-up uses it, with a note of each call that made something there."""

    def __init__(self, gh):
        self.gh = gh

    def __getattr__(self, name):
        attr = getattr(self.gh, name)
        if name not in SAYS:
            return attr

        def noted(*a, **k):
            try:
                got = attr(*a, **k)
            except BaseException:
                KEPT.append((name, a, None, False))
                raise
            KEPT.append((name, a, got, True))
            return got

        return noted


watch = Watch  # a GitHub account as set-up uses it, noted


def stays_on_github():
    """What set-up made on GitHub, by name, and whether a call failed that may have gone through, as one text, or ''."""
    seen = []
    for name, args, got, ok in KEPT:
        if ok and SAYS[name](args, got) not in seen:
            seen.append(SAYS[name](args, got))
    failed = [name for name, _, _, ok in KEPT if not ok]
    maybe = 'the call %s failed and may or may not have gone through' % failed[-1] if failed else ''
    return ' and '.join(x for x in ('; '.join(seen), maybe) if x)


def nothing_kept(plain):
    """`plain` (the sentence that says nothing was kept) when set-up made nothing on GitHub, else the true sentence."""
    kept = stays_on_github()
    if not kept:
        return plain
    return (
        'Your files here are as they were before set-up, but on GitHub this stays, or may: %s. Running set-up again '
        'carries on from there, and replaces the branch it made itself; there is nothing for you to delete by hand.'
        % kept
    )


def usable_branch(builder, main, mine, first):
    """`first`, or `first-2`, `first-3`... the first branch set-up may write to: one that does not exist; one with an
    open pull request made by the builder account (the one set-up opens them with) from this repository, which set-up
    brings up to date; or one with no pull request that holds only files set-up writes (`mine`), a half-made branch
    of its own, which a re-run replaces. Someone else's is never written to."""
    repo = getattr(builder, 'repo', None)
    for k in range(1, 40):
        name = first if k == 1 else '%s-%d' % (first, k)
        if not builder.branch_sha(name):
            return name
        prs = builder.prs_for_branch(name)
        if any(p.get('state', 'open') == 'open' for p in prs):
            if all(
                (p.get('user') or {}).get('login', '').lower() == builder.login().lower()
                and (not repo or ((p.get('head') or {}).get('repo') or {}).get('full_name') == repo)
                for p in prs
                if p.get('state', 'open') == 'open'
            ):
                return name
        elif not prs:
            got = builder.changed_files(main, name)
            if got is not None and all(p in mine for p in got):
                return name
    raise FactoryError(
        'Set-up could not find a free name for its settings branch (%s up to %s-39 are all taken by pull requests it '
        'cannot use). Close the ones that are finished on GitHub, then run it again.' % (first, first)
    )
