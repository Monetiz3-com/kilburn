"""A new home: a new folder that holds the code of ONE commit of a project and none of its old way of working. It is
built under a temporary name beside the target and renamed into place only when every check has passed; it is made
from git's own tree of that commit (never the working folder), and nothing of the source's history, remotes, hooks or
configuration is carried. The source is only read. It decides nothing about what lands; it refuses what it cannot do."""

import glob
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path

from hostos import textio
from management import copyroom

from sfk import plan, surfacerules
from sfk.common import FactoryError, run

from . import leaving

WORKFLOWS = ('.github/workflows/', '.circleci/', '.gitlab-ci.yml', '.travis.yml', 'Jenkinsfile', 'azure-pipelines.yml')
HISTORY, STATE = 'docs/history/old-way/', 'kilburn-takeover.json'  # the state record lives in the new home's git folder
CAUSES = {
    'tool': 'the old agent-instruction files and tool folders',
    'look': "the old process's records, drafts and tooling the look named",
    'hosted': 'hosted checks and timed workflows of the old way',
    'owners': 'code-owner entries that name the old team',
    'secret': 'tracked files that hold what looks like a secret (rotate it: it is in the old history)',
    'master': "the old master requirements document (kept as history, not at the kit's path)",
    'kit': "the older install's own files (its settings, state, runs, records, lessons and names list)",
    'kitown': 'files of your own under .factory/ that the kit did not write (listed on their own, and left out too)',
    'link': 'a submodule, or a link that leads outside the project (those are not carried)',
}


def cause_order(reasons, paths):
    """[(cause words, [(path, kind or '')])]: the paths under their reasons in the order the yes tells them (the
    kinds of secret under the secret reason, each beside its path); a path with no reason last."""
    words = list(CAUSES.values())
    got = {}
    for x in paths:
        why = reasons.get(x, '')
        got.setdefault(why if why in words or not why else CAUSES['secret'], []).append(
            (x, '' if why in words else why)
        )
    return [(w, sorted(got[w])) for w in words + [''] if w in got]


MESSAGE = 'The code of commit %s of the old project (history not carried)'  # the one commit the making makes
HISTORY_SAYS = 'The old history is NOT carried: it stays in the old repository, which is not changed.'
MERGE_SAYS = 'A merge in the new home sets nothing live until release is connected there.'
YES = ('y', 'yes')
MADE = 'kilburn-made-by'  # the token file inside the temporary folder's git folder


ENV = dict(os.environ, GIT_OPTIONAL_LOCKS='0')  # a read of the source never refreshes its index


def git(root, *args):
    r = run(['git', '-C', str(root)] + list(args), env=ENV)
    if r.returncode:
        raise FactoryError('git %s failed: %s' % (args[0], short(r.stderr) or 'no reason given'))
    return r.stdout


def tree(root, rev):
    """{path: (mode, blob id, size)} of one commit, from git's own tree."""
    rows = (x.split('\t', 1) for x in git(root, 'ls-tree', '-r', '-l', '-z', '--full-tree', rev).split('\0') if x)
    return {p: (h.split()[0], h.split()[2], int(h.split()[3]) if h.split()[3].isdigit() else 0) for h, p in rows}


def kit(p):
    """'kit' for a path under `.factory/` that the kit writes (by its own names), 'kitown' for any other."""
    from . import deploysigns  # at the call: that module reads the kit's settings

    rel = p[len('.factory/') :].lower()  # a disk that folds case sees `.FACTORY` as the same folder
    if not p.lower().startswith('.factory/'):
        return ''
    own = (
        rel in deploysigns.KIT_FILES or rel == 'kit' or rel.split('/')[0] in deploysigns.KIT_DIRS
    )  # `kit` points at it
    return 'kit' if own else 'kitown'


def cause(p, mode, look, keep, secret, out=()):
    """Why a path is left out, or ''."""
    old = surfacerules.holds(p, {})
    hosted = p.startswith(WORKFLOWS) and p not in keep
    return next(
        (
            c
            for c, hit in (
                ('link', mode == '160000' or p in out),
                ('kit', kit(p) == 'kit'),  # a new home starts with nothing of an older install of the kit
                ('kitown', kit(p) == 'kitown'),
                ('tool', old),
                ('hosted', hosted),
                ('master', p == plan.PRD),
                ('owners', p.rsplit('/', 1)[-1] == 'CODEOWNERS'),
                ('secret', p in secret),
                (
                    'look',
                    any(p == x or p.startswith(x.rstrip('/') + '/') for x in look),
                ),  # what the plan names: a file, or a folder
            )
            if hit
        ),
        '',
    )


def decide(source, files, look, keep, out=None):
    """(the cause of each path left out, the kind of secret of each left out for one) from git's tree and the files' own
    text, nothing unpacked: the one place that says what the copy leaves out (the look, the plan and the making)."""
    targets = leaving.blobs(source, {f[1] for p, f in files.items() if f[0] == '120000'})
    links = {p: targets.get(f[1], '') for p, f in files.items() if f[0] == '120000'}
    away = [p for p in links if leaving.outside(files, links, p)]
    first = {p: c for p, (m, *_) in files.items() if (c := cause(p, m, (), keep, (), away))}
    kinds = leaving.secrets(source, files, set(first), out)
    gone = {p: c for p, (m, *_) in files.items() if (c := cause(p, m, look, keep, kinds, away))}  # the rules win
    kinds.uses = leaving.users(gone, {p: t for p, t in kinds.imports.items() if p not in gone}, files)
    return gone, kinds


def kept_of(files, gone):
    """The files the copy holds, the master document under its history name."""
    kept = {p: f for p, f in files.items() if p not in gone}
    return dict(kept, **{HISTORY + Path(p).name: files[p] for p, c in gone.items() if c == 'master'})


KEEP_BACK = (
    'A file left out as a secret that is not one (a public certificate, a fixture with a fake key, a document with a '
    'sample password) is not copied; copy it into the new home by hand once the new home is made, or put a '
    'placeholder in it in the old project and look again.'
)
UNREAD = 'kit-not-looked-at.txt'  # in the new home's git folder, which git never saves


class Why(dict):
    """{path left out: its reason in words}, with the kept files that use each (`uses`) and the paths too large or not
    text to look inside (`unread`)."""

    uses, unread, secrets = {}, (), 0


USES_SAY = (
    'For a left-out file that kept files use there are two honest choices: remove the secret from it in the old '
    'project and rotate it (it is then copied), or keep it left out and fix those imports in the new home.'
)


def unread_say(paths):
    return (
        '%d files were too large or not text to look inside: look at them before you push (the list is in the new '
        'home, in .git/%s).' % (len(paths), UNREAD)
    )


def tell(files, gone, kinds, out):
    out('What is left out of the copy of the one commit, and why (what is copied is counted when it is checked):')
    for c, words in CAUSES.items():
        mine = sorted(p for p, why in gone.items() if why == c)
        if mine:
            out('  left out, %s (%d files, %d bytes):' % (words, len(mine), sum(files[p][2] for p in mine)))
            out(
                '\n'.join('    ' + plain(p) + (' (%s)' % kinds[p] if p in kinds else '') for p in mine)
            )  # whole, and each name cleaned: the same as the lists the yes shows
    for p, by in sorted(kinds.uses.items()):
        out('  kept files that use %s: %s' % (plain(p), ', '.join(map(plain, by[:5])) + ' and more' * (len(by) > 5)))
    kinds.uses and out('  ' + USES_SAY)
    kinds and out('  ' + KEEP_BACK)
    kinds.unread and out('  ' + unread_say(kinds.unread))
    nested = sorted(p for p in files if '/.factory/' in p.lower())
    if nested:
        out("  A .factory folder deeper than the top is the project's own and is copied: %s." % plain(nested[0]))
    out('  ' + HISTORY_SAYS)


def unpack(archive, dest):
    """The archive's files and links written under `dest` (git's own archive of one commit; `tar` refuses names that
    leave `dest`), or a refusal naming what tar said."""
    r = run(['tar', '-xf', str(archive), '-C', str(dest)])
    if r.returncode:
        raise FactoryError('The copy could not be unpacked: %s' % (short(r.stderr) or 'tar failed'))


def own_state(path):
    """Whether an untracked path is a file the kit keeps in the old folder itself (the note a push leaves, the runner's
    working state), not the owner's work: those are not asked about and not copied."""
    p = path.replace('\\', '/')
    if not p.startswith('.factory/'):
        return False
    rel = p[len('.factory/') :]
    return rel.startswith('state/') or any(
        rel.startswith(x[len('.factory/') :]) for x in plan.IGNORE if x.startswith('.factory/') and '*' not in x
    )


def marker_path(target):
    return Path(target).parent / ('.%s.takeover-unfinished.json' % Path(target).name)


def short(text, lines=3, chars=300):
    """What a program said, cut to a few lines and cleaned: a program's own error text is never printed whole."""
    said = [x for x in str(text).strip().splitlines() if x.strip()]
    return plain(' / '.join(said[:lines]) + (' / and %d more lines' % (len(said) - lines)) * (len(said) > lines))[
        :chars
    ]


def plain(x):
    """Text with no control character: what a file said is never printed as it came."""
    return re.sub('[\x00-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]', '?', str(x))


def take_back(target, out):
    """Takes back what an unfinished take-over made, found from the TARGET alone and never from a name the marker
    holds: a folder directly beside the target, a plain folder, named for it, and holding the made-by token the marker
    also holds. The source and any other folder are never removed, whatever the marker says."""
    marker, here = marker_path(target), Path(target).parent.resolve()
    try:
        token = json.loads(marker.read_text(encoding='utf-8')).get('token')
    except (OSError, ValueError, RecursionError, AttributeError):
        token = None
    gone, left = [], []
    for p in sorted(here.glob('.%s.new-*' % glob.escape(Path(target).name))):
        mine = p.parent == here and p.is_dir() and not p.is_symlink()
        if (
            mine
            and token
            and (p / '.git' / MADE).is_file()
            and (p / '.git' / MADE).read_text(encoding='utf-8') == token
        ):
            shutil.rmtree(str(p))
            gone.append(p.name)
        else:
            left.append(p.name)
    marker.unlink()
    out(
        'I took back what the earlier take-over made: %s.' % (', '.join(gone) or 'no folder of it was left')
        + (" Left alone, because it does not carry this run's token: %s." % ', '.join(left) if left else '')
    )


def write_state(home, data):
    """Written whole or not at all: a reader never sees half a record."""
    path = Path(home) / '.git' / STATE
    textio.write_text(Path('%s.tmp' % path), json.dumps(data, indent=1))
    os.replace('%s.tmp' % path, str(path))


def record(home):
    """(the state record of the take-over in `home`, ''), or ({}, why not): none there, unreadable, or not this folder's
    (the record names its own folder and the hash of its left-out list, both recomputed here)."""
    try:
        rec = json.loads((Path(home) / '.git' / STATE).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}, 'There is no take-over state record in %s.' % plain(home)
    except (OSError, ValueError, RecursionError):
        return {}, 'The record is not readable.'
    left, steps = (rec.get('left_out'), rec.get('steps')) if isinstance(rec, dict) else (None, None)
    ok = (
        isinstance(left, dict)
        and isinstance(steps, dict)
        and all(isinstance(rec.get(k), str) for k in ('source', 'commit', 'home'))
    )
    ok = (
        ok
        and all(isinstance(k, str) and isinstance(v, str) for k, v in left.items())
        and isinstance(rec.get('dirty'), list)
    )
    ok = ok and all(
        isinstance(k, str) and isinstance(v, dict) and isinstance(v.get('result'), str) for k, v in steps.items()
    )
    if not ok or not all(isinstance(x, str) for x in rec['dirty']):
        return {}, 'The record is not readable.'
    if (
        rec['home'] != str(Path(home).resolve())
        or rec.get('left_out_hash') != hashlib.sha256(json.dumps(left, sort_keys=True).encode()).hexdigest()
    ):
        return {}, "This is not this folder's record."
    return rec, ''


def refuse_old(target, source, sha, out, ask):
    marker = marker_path(target)
    try:
        old = json.loads(marker.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        old = {}
    if not old:
        raise FactoryError(
            'The file %s, which says what an earlier take-over was making, cannot be read (it may be empty after a '
            'full disk). Look at it, remove it if it is not wanted, then run this again.' % marker
        )
    if (old.get('source'), old.get('commit')) != (str(source), sha):
        raise FactoryError("Another project's or commit's take-over did not finish here; two are never mixed.")
    out('An earlier take-over of this project did not finish. It will be taken back: only its own temporary folder.')
    if not (ask and ask('Take it back, then start again (y/n)').strip().lower() in YES):
        raise FactoryError('Nothing was changed. Say yes to take back what it made, then run this again.')
    take_back(target, out)


def _patterns(leave_out):
    """The paths to leave out, or a refusal: a list of paths inside the project, none empty, absolute or with `..`."""
    if not isinstance(leave_out, (list, tuple)) or any(
        not isinstance(x, str) or x in ('', '.') or os.path.isabs(x) or '..' in Path(x).parts for x in leave_out
    ):
        raise FactoryError(
            'The paths to leave out must be a list of paths inside the project (none empty, absolute or with ..).'
        )


def _stage(source, sha, files, tmp, look, keep, out):
    """The commit's files unpacked into `tmp` (which holds a `.git` folder) and what is left out removed: (the files
    kept, with the master document under its history name, and the cause of each one left out)."""
    if (tmp / '.GIT').exists() and (clash := plan.folded(files)):  # a disk that folds case keeps one of two such names
        raise FactoryError(
            '%s and %s differ only by letter case, and this disk keeps just one of them: nothing was copied. '
            'Rename one in the project first' % clash[0]
        )
    out('Copying the %d files of the commit; on a large project this may take a minute.' % len(files))
    ball = tmp / '.git' / 'commit.tar'  # inside the folder that is taken back, never beside it
    git(source, 'archive', '--format=tar', '-o', str(ball), sha)
    unpack(ball, tmp)
    ball.unlink()
    git(tmp, '-c', 'init.templateDir=', 'init', '-q', '-b', 'main')
    git(tmp, 'add', '-A', '-f')
    gone, kinds = decide(source, files, look, keep, out)
    tell(files, gone, kinds, out)
    kinds.unread and textio.write_text(Path(tmp, '.git', UNREAD), '\n'.join(kinds.unread) + '\n')
    out(''.join('  this pattern left out nothing: %s\n' % n for n in look if not any(p.startswith(n) for p in files)))
    kept = kept_of(files, gone)
    for p, c in gone.items():
        if c == 'master':
            Path(tmp, HISTORY).mkdir(parents=True, exist_ok=True)
            os.replace(str(Path(tmp, p)), str(Path(tmp, HISTORY, Path(p).name)))
            out('  the old master document is kept as history in %s' % (HISTORY + Path(p).name))
        elif Path(tmp, p).is_dir() and not Path(tmp, p).is_symlink():
            shutil.rmtree(str(Path(tmp, p)))  # a submodule's empty folder
        else:
            Path(tmp, p).unlink(missing_ok=True)
            for d in Path(tmp, p).parents:  # a folder left empty goes with what was left out
                if d == tmp or any(d.iterdir()):
                    break
                d.rmdir()
    return kept, gone


def staged(source, sha, look=(), keep=()):
    """(the files kept, the cause of each one left out) of one commit, from git's tree and no unpacking: the same
    decision `make` carries out."""
    files = tree(source, sha)
    gone = decide(source, files, tuple(look), tuple(keep))[0]
    return kept_of(files, gone), gone


def left_out(source, commit, keep=(), out=None):
    """(every path the copy leaves out, the reason for each as words) as the one decision says, so the owner is shown
    what `make` does: named as the patterns they leave out only these (the master document is moved, not left out)."""
    sha, look, files = git(source, 'rev-parse', '--verify', '%s^{commit}' % commit).strip(), (), None
    files = tree(source, sha)
    gone, kinds = decide(source, files, look, keep, out)
    why = Why({p: kinds.get(p) or CAUSES[c] for p, c in gone.items()})  # the master document too: it is moved
    why.uses, why.unread, why.secrets = kinds.uses, kinds.unread, len(kinds)
    for _ in range(5):
        more = {p for p, c in decide(source, files, look, keep)[0].items() if c != 'master'} - set(look)
        if not more:
            break
        look = tuple(sorted(set(look) | more))
    return list(look or [p for p, c in gone.items() if c != 'master']), why


def make(source, commit, target, leave_out=(), keep_workflows=(), out=print, ask=None):
    """The new folder, or a refusal that leaves nothing under the final name. Returns what was done."""
    _patterns(leave_out)
    source = Path(source).resolve()
    if run(['git', '-C', str(source), 'rev-parse', '--git-dir']).returncode:
        raise FactoryError('%s is not a git repository, so there is no commit to copy.' % source)
    sha = git(source, 'rev-parse', '--verify', '--quiet', '%s^{commit}' % commit).strip()
    here = Path(target).parent.resolve() / Path(target).name
    if here.is_symlink():
        raise FactoryError('%s is a link, not a folder; choose a folder that does not exist yet.' % here)
    if source == here or source in here.parents:
        raise FactoryError('The new folder would be inside the old one; choose a folder beside it.')
    if not here.parent.is_dir():
        raise FactoryError('The folder %s does not exist, so nothing can be made in it.' % here.parent)
    if here.exists() and (not here.is_dir() or any(here.iterdir())):
        raise FactoryError('%s exists and is not empty; nothing was made.' % here)
    marker = marker_path(here)
    if marker.exists():
        refuse_old(here, source, sha, out, ask)
    files = tree(source, sha)
    size = sum(f[2] for f in files.values())
    copyroom.room(size, here.parent, 3, 'the new home', out)  # archive, copy, repository
    work = [x[3:] for x in git(source, 'status', '--porcelain', '-z', '--untracked-files=all').split('\0') if x]
    work = [x for x in work if not own_state(x)]  # the kit's own state files are never uncommitted work
    if work:
        out('Uncommitted work is NOT copied (only the commit is): %s' % ', '.join(work[:20]))
        if ask and ask('Commit it first (c), or leave it out of the copy (l)').strip().lower().startswith('c'):
            raise FactoryError('Commit it in the old folder, then run this again: it takes that commit.')
    token, tmp = secrets.token_hex(16), None
    try:
        textio.write_text(
            marker, json.dumps({'source': str(source), 'commit': sha, 'token': token})
        )  # before the first file
        tmp = Path(tempfile.mkdtemp(dir=str(here.parent), prefix='.%s.new-' % here.name))  # only what this run made
        os.chmod(str(tmp), 0o755)
        (tmp / '.git').mkdir()
        textio.write_text((tmp / '.git' / MADE), token)
        kept, gone = _stage(source, sha, files, tmp, tuple(leave_out), keep_workflows, out)
        return _finish(source, sha, here, tmp, kept, gone, work, out, token)
    except BaseException:
        if tmp:
            shutil.rmtree(str(tmp), ignore_errors=True)  # only the folder this run made
        marker.unlink(missing_ok=True)
        raise


def _finish(source, sha, here, tmp, kept, gone, work, out, token):
    """One commit in the folder, whose own tree must hold the expected blobs; then the state record and the rename."""
    git(tmp, 'add', '-A', '-f')  # the deletions too
    who = ['-c', 'user.name=Kilburn', '-c', 'user.email=kilburn@invalid', '-c', 'commit.gpgsign=false', 'commit', '-q']
    git(tmp, *who, '--no-verify', '-m', MESSAGE % sha)
    got = tree(tmp, 'HEAD')  # git hashed the folder's own files: each must carry git's own id for the commit
    off = sorted(p for p in set(got) | set(kept) if got.get(p, ('',))[:2] != kept.get(p, ('',))[:2])
    if off:
        attrs = ' (a .gitattributes rule with export-ignore or export-subst changes files in an archive)'
        raise FactoryError(
            'The copy is not what the commit holds: %d file(s) differ, first %s. Nothing made.%s'
            % (
                len(off),
                off[0],
                attrs
                * (
                    'export-' in Path(tmp, '.gitattributes').read_text(errors='replace', encoding='utf-8')
                    if Path(tmp, '.gitattributes').is_file()
                    else 0
                ),
            )
        )
    left = dict(sorted(gone.items()))
    rec = dict(
        home=str(here),
        token=token,
        source=str(source),
        commit=sha,
        dirty=work,
        left_out=left,
        workflows=sorted(p for p in kept if p.startswith('.github/workflows/')),  # hosted workflows that came along
        steps={'copy': {'done': True, 'result': '%d files' % len(kept)}},
    )
    write_state(tmp, dict(rec, left_out_hash=hashlib.sha256(json.dumps(left, sort_keys=True).encode()).hexdigest()))
    os.replace(str(tmp), str(here))  # an empty folder at the target is replaced; anything else was refused above
    marker_path(here).unlink()
    out(
        'The new folder is complete: %s (%d files; the commit and each file were checked against git).'
        % (here, len(kept))
    )
    return {'home': str(here), 'left_out': left, 'dirty': work, 'files': sorted(kept), 'source_commit': sha}
