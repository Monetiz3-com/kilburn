"""factory fresh uninstall: what the kit made and is still there, with the exact undo of each, read from the tables
set-up and install write from (plan templates, labels, ignore lines, install targets, the claim ref) and from the
kit's own record of what it did outside the files, never from a list of its own. Each kind has one number that does
not move when another is removed. It changes nothing; `undo` removes one verified item when asked (the skills as one
group); what it cannot verify it says it has not verified, and what lives on GitHub or beside the project it prints the
command for and never removes."""

import hashlib
import itertools
import json
import os
import re
import shlex
import shutil
import threading
import time
from collections import namedtuple
from pathlib import Path

from chatstart import filesafe
from hostos import textio
from onboarding import install, publish, setup, wizard
from setupguard import guard

from sfk import approvals, flow, halts, plan
from sfk.common import FactoryError, config_path, run

from . import grade, older, outside
from .madeby import (  # noqa: F401
    MADE,
    digest,
    made_file,
    made_record,
    made_record_at,
    note_exclude,
    note_files,
    note_made,
)

# sure: verified as the kit's; path: what `undo` removes, base: the folder it must stay inside; look: where to look when
# there is no undo (the kit kept no record that it made this)
# sure: verified as the kit's; path: what `undo` removes (one path, or the paths of a group), base: the folder it must
# stay inside; look: where to look when there is no undo (the kit kept no record that it made this); slot: the number
# of this kind, the same whatever else is there; tree: a folder the kit made whole, removed with what is in it; lines:
# the exact lines of the file at `path` that are the kit's; kind: how the undo works ('' a file or a folder when empty,
# 'worktree' a work area git removes only when nothing is unsaved, 'empty' folders removed only when empty)
Item = namedtuple(
    'Item', 'where what undo sure path base look slot tree lines kind', defaults=(None, None, '', 0, False, (), '')
)


def shown(text):
    """A name taken from a file or a path, with its control characters left out and nothing cut off."""
    return ''.join(c for c in str(text) if c.isprintable())


def token(item):
    """A short word from the item's own name: `--undo` takes it beside the number, so a number that moved is refused."""
    return hashlib.sha256(('%d|%s|%s' % (item.slot, item.where, item.what)).encode()).hexdigest()[:6]


def asked(gh, tail, paginate=False):
    """What GitHub says at `tail` of the repository's address, or None: not asked (no token) or no answer."""
    try:
        return gh.api(gh.r(tail), paginate=paginate, ok404=True) if gh else None
    except (FactoryError, AttributeError):
        return None


MACHINE = (  # what the runner writes by itself in `.factory`: removed whole unless git tracks a file of it
    'runs', 'slots', 'relay', 'boxes', 'halt', 'merge-halt', 'scan-state.json', 'page.json', 'planted.json',
    'side_waits.json', 'runner-id', 'runner-id.lock', 'kit', 'signin', 'state/map',
)  # fmt: skip
RUN_FILE = re.compile(r'(?:meta\.json|run\.json|agent\.log|hidden[\w.-]*\.txt|verb-names\.txt)')  # a run's own files
UNREAD_ON_GITHUB = (  # what set-up makes on GitHub, said even when GitHub was not asked
    'GitHub was not looked at: set-up makes there the page issue, the labels, the task, plan and lessons branches and '
    "the settings branch, the protection of the main branch and the owners' file proposal (CODEOWNERS), and the cards "
    'a run opens'
)
PROGRESS_EVERY = 3  # seconds between the lines that say a long look is still going
PUSHED = re.compile(r'pushed-[0-9a-f]{6,}')  # the note a push leaves in `.factory/state`: the repository's address


def signin_names():
    """The file names the kit writes into a sign-in copy: each tool's sign-in file and its stand-in state files."""
    from sfk import adapters

    return {t.signin_file for t in adapters.RUNTIMES.values() if t.signin_file} | {
        k for t in adapters.RUNTIMES.values() for k in t.signin_stub
    }


def runners(rel, f):
    """Whether a file below `.factory` is the runner's by its name and where it is, not by its ending alone: a run's
    own files (`runs/CARD/RUN/meta.json`, `agent.log`, `run.json`, its list of hidden files, its home folder, a role's
    `ROLE.log`), the error log, a slot (a file holding a process number), a note of the relay or the boxes, the map."""
    from sfk.common import ROLES

    parts = rel.split('/')
    if len(parts) == 1:
        return parts[0] in MACHINE or parts[0].endswith('.lock') or parts[0].startswith('factory.db')
    top, name = parts[0], parts[-1]
    if top == 'runs':
        if len(parts) == 2:
            return name == 'github-errors.log'
        if len(parts) == 3:
            return any(name == role + '.log' for role in ROLES)
        return (
            parts[3] == 'home'
            or parts[3:5] == ['.factory', 'signin']
            and len(parts) == 7
            and name in signin_names()
            or bool(RUN_FILE.fullmatch(parts[3]))
            and len(parts) == 4
        )
    if top == 'signin':  # `signin/NAME/FILE`: a copy of a tool's sign-in and its stand-in, by the names the kit writes
        return len(parts) == 3 and name in signin_names()
    if top == 'slots':
        return (
            len(parts) == 2
            and f.stat().st_size <= 64
            and f.read_text(errors='replace', encoding='utf-8').strip().isdigit()
        )
    if top in ('relay', 'boxes'):
        return f.suffix in ('.json', '.jsonl')
    return parts[:2] == ['state', 'map'] and f.suffix in ('.md', '.json')


class Watch:
    """Says, every few seconds while a long look goes on, what it is looking at: a big project is never silent. The
    look sets what it is on (`watch('the work areas')`); a short look says nothing."""

    def __init__(self, word='Still looking'):
        self.word, self.what, self.began, self.done = word, 'the project', time.monotonic(), threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def __call__(self, what):
        self.what = what

    def run(self):
        while not self.done.wait(max(PROGRESS_EVERY, 0.01)):
            print('%s: %s (%d seconds so far) ...' % (self.word, self.what, time.monotonic() - self.began), flush=True)

    def stop(self):
        self.done.set()
        self.thread.join(5)  # no line comes after the look has ended


def listing(root, cfg, home, gh=None, why=''):
    """[Item] as `items` says, with a line every few seconds while it takes long."""
    watch = Watch()
    try:
        return build(root, cfg, home, gh, why, watch)
    finally:
        watch.stop()


def build(root, cfg, home, gh, why, watch):
    """[Item] for the project, the home folders (`~` is `home`) and GitHub. A file is listed as removable only when its
    bytes are exactly what the kit wrote (its own text now, its stamp, or the record of what it wrote); a file of yours,
    a file with your lines added, a file git tracks and a work area with something unsaved are kept and named, with a
    count. A kind that is not there is not listed; each kind keeps its number."""
    root, home, out, slots = Path(root), Path(home), [], itertools.count(1)
    repo, main, q = cfg.get('repo') or 'OWNER/NAME', cfg.get('main') or 'main', shlex.quote
    base, record = root / '.factory', made_record(root)
    wrote = record.get('files') or {}
    tick = watch
    tick('the files git tracks')
    tracked = set(run(['git', 'ls-files', '-z'], cwd=str(root)).stdout.split('\0'))
    below = set()  # every folder that holds a tracked file under .factory, each added once: one lookup asks a folder
    for t in tracked:
        d = t.rpartition('/')[0] if t.startswith('.factory/') else ''
        while d and d != '.factory' and d not in below:
            below.add(d)
            d = d.rpartition('/')[0]

    def add(n, where, what, undo, sure, path=None, base=None, look='', tree=False, lines=(), kind=''):
        out.append(Item(where, str(what), undo, sure, path, base, look, n, tree, tuple(lines), kind))

    kept_by = {}  # slot -> what is kept there: said with the item of that number, or alone when there is none

    def kept(n, where, what):  # said, never removed: what is yours or not exactly what the kit wrote
        kept_by.setdefault(n, (where, []))[1].append(what)

    def exact(rel, text=None):  # a file whose bytes the kit wrote: its own text now, or the record of what it wrote
        p = root / rel
        if not p.is_file() or p.is_symlink():
            return False
        data = p.read_bytes()
        return (text is not None and data == text.encode()) or digest(data) == wrote.get(rel)

    def made(rel, text=None):
        n, p = next(slots), root / rel
        if p.is_file() and (
            older.written_here(root, json.loads(p.read_text(encoding='utf-8'))) if text is None else exact(rel, text)
        ):
            add(n, 'project', rel, 'rm ' + q(str(p)), True, p, root)
        elif p.is_file() and (text is None or rel in wrote or rel == setup.CARD_TEMPLATE):  # the kit wrote it first
            kept(n, 'project', '%s is not exactly what the kit wrote (yours now): it stays' % shown(rel))

    def group(n, where, label, paths, folder, tree=False, more='', **extra):  # one number, one undo, for a set
        if paths := list(paths):
            names = ', '.join(shown(str(p.parent.name if p.name == 'SKILL.md' else p.name)) for p in paths[:6])
            names += ' ...' * (len(paths) > 6)
            undo = 'rm%s %s' % (' -r' * tree, ' '.join(q(str(x)) for x in paths))
            what = '%s (%d: %s)%s' % (label, len(paths), names, more)
            add(n, where, what, undo, True, tuple(paths), folder, tree=tree, **extra)

    made(str(config_path(root).relative_to(root)))
    made(setup.CARD_TEMPLATE, setup.card_template(cfg.get('label') or ''))
    for src, dst in wizard.PLAN_TEMPLATES:
        made(dst, (setup.KIT / 'templates' / 'plan' / src).read_text(encoding='utf-8'))
    for folder in sorted((setup.KIT / 'templates' / 'starter').glob('*')):
        for f in sorted(p for p in folder.rglob('*') if p.is_file()):
            made(str(f.relative_to(folder)), f.read_text(encoding='utf-8'))
    made('.factory/lessons.md', wizard.LESSONS_TEMPLATE)
    made('.factory/packs/project/pack.json', grade.PACK_META)  # the rules the owner said yes to, and their folder
    rules = [  # a file that begins as the kit's rules do: the kit's own only when its bytes are what it wrote
        f
        for f in sorted((root / '.factory' / 'packs' / 'project' / 'conventions').glob('*.md'))
        if f.read_text(encoding='utf-8').startswith(grade.RULES_HEAD)
    ]
    mine = [f for f in rules if exact(str(f.relative_to(root)))]
    n = next(slots)
    group(n, 'project', 'the rules you said yes to', mine, root)
    if odd := [f for f in rules if f not in mine]:
        kept(
            n,
            'project',
            "%d rules files that are not exactly the kit's text (they hold your lines): %s"
            % (len(odd), ', '.join(shown(f.name) for f in odd)),
        )  # noqa: E501
    from chatstart import handoff  # at the call: chatstart reads this package

    note, n = handoff.where(root), next(slots)  # the note for tomorrow: the kit's own, only as the kit wrote it
    if note.is_file() and note.read_text(encoding='utf-8').startswith(handoff.MARK):
        rel = note.relative_to(
            Path(root).resolve()
        )  # the note's path is the resolved one: the project may be behind a link
        if exact(str(rel)):
            add(n, 'project', rel, 'rm ' + q(str(note)), True, note, root)
        else:
            kept(n, 'project', 'the note for tomorrow, %s: it is not exactly what the kit wrote' % rel)
    n = next(slots)
    lines = (root / '.gitignore').read_text(encoding='utf-8').splitlines() if (root / '.gitignore').is_file() else []
    if '.gitignore' in wrote and (mine := [x for x in plan.IGNORE if x in lines]):  # which of them were yours: unknown
        add(n, 'project', '.gitignore', '', False, look='.gitignore, the lines ' + ', '.join(mine))
    n, r = next(slots), run(['git', 'rev-parse', '--git-path', 'info/exclude'], cwd=str(root))
    hidden = Path(root, r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    added = set(record.get('exclude') or [])  # the lines the kit itself added, and only those, are the kit's
    if (
        hidden
        and hidden.is_file()
        and (mine := list(dict.fromkeys(x for x in hidden.read_text(encoding='utf-8').splitlines() if x in added)))
    ):  # noqa: E501
        what, undo = '.git/info/exclude, the lines ' + ', '.join(mine), 'remove those lines from %s' % q(str(hidden))
        add(n, 'project', what, undo, True, hidden, hidden.parent, lines=mine)
    n = next(slots)  # the lines the kit added to files that are the project's own, and the files it helped make
    prd = root / plan.PRD
    marks = (plan.REQ_BEGIN, plan.REQ_END)
    have = (
        prd.read_text(errors='replace', encoding='utf-8').splitlines() if prd.is_file() and not prd.is_symlink() else []
    )
    if all(have.count(x) == 1 for x in marks) and not any(i.what == plan.PRD for i in out):
        what = '%s, the two marker lines %s and %s' % (plan.PRD, *marks)
        if record.get('master_markers'):  # the requirement lines between them stay: they are the plan
            add(n, 'project', what, 'remove those two lines from ' + q(str(prd)), True, prd, root, lines=marks)
        else:
            kept(
                n,
                'project',
                "%s holds the kit's two marker lines: the kit kept no record that it added them" % plan.PRD,
            )
        kept(n, 'project', 'the requirement lines between them are your plan now: they stay')
    n = next(slots)
    readme = root / 'README.md'
    mine = (
        readme.read_text(errors='replace', encoding='utf-8').splitlines()
        if readme.is_file() and not readme.is_symlink()
        else []
    )
    if outside.OWNER_BEGIN in mine and outside.OWNER_END in mine:
        kept(
            n,
            'project',
            "README.md holds the kit's owner section between its two markers: it is part of your README now, so it "
            'stays (delete those lines by hand if you do not want them)',
        )
    plans = {i.path for i in out if isinstance(i.path, Path)}
    for folder, note in (
        ('docs/plan', 'the plan: the requirements and waves, yours now'),
        ('docs/history', 'the history a take-over kept (the old master document): yours now'),
    ):
        mine = (
            [f for f in sorted((root / folder).rglob('*')) if f.is_file() and f not in plans]
            if (root / folder).is_dir()
            else []
        )
        if mine:
            n = next(slots)
            kept(n, 'project', '%d files in %s, %s: they stay' % (len(mine), folder, note))
    n = next(slots)
    if (root / '.github' / 'CODEOWNERS').is_file():
        kept(
            n,
            'project',
            "the owners' file .github/CODEOWNERS: set-up proposed it, your merge made it yours; it gives the owners "
            "the review of the kit's paths, so it stays (edit it by hand)",
        )
    # what the runner writes by itself: its logs and state files; a file git tracks, and a file of another kind (yours,
    # in a folder the runner writes in), stay and are said
    own, held, yours = [], [], []
    for x in [*(base / m for m in MACHINE), *sorted(base.glob('*.lock')), *sorted(base.glob('factory.db*'))]:
        if x.is_symlink() or x.is_file():
            files = [x]
        elif x.is_dir():
            files = [f for f in sorted(x.rglob('*')) if f.is_file() or f.is_symlink()]
        else:
            continue
        for f in files:
            tick("the runner's files in .factory")
            rel = str(f.relative_to(root))
            if rel in tracked:
                held.append(f)
            elif f.is_symlink() or runners(str(f.relative_to(base)), f):
                own.append(f)
            else:
                yours.append(f)
    n = next(slots)
    if own:
        what = "the kit's own working files in .factory (%d files: logs and state of the runner)" % len(own)
        add(n, 'project', what, 'rm ' + ' '.join(q(str(x)) for x in own), True, tuple(own), root, kind='files')
    held and kept(n, 'project', "%d files in .factory that git tracks: not the kit's to remove" % len(held))
    yours and kept(
        n,
        'project',
        "%d files in the runner's folders that are not its logs (%s): they are yours"
        % (len(yours), ', '.join(shown(str(f.relative_to(root))) for f in yours[:5])),
    )
    notes = [
        f for f in sorted((base / 'state').glob('pushed-*')) if PUSHED.fullmatch(f.name) and f.stat().st_size < 300
    ]
    n = next(slots)
    group(n, 'project', 'the notes a push left in .factory/state', notes, root)
    if odd := [
        f
        for f in (base / 'state').rglob('*')
        if f.is_file() and f not in notes and 'map' not in f.relative_to(base / 'state').parts
    ]:  # noqa: E501
        kept(n, 'project', "%d files in .factory/state that are not the kit's notes" % len(odd))
    n, clean, dirty = next(slots), [], []
    for area in (a.parent for a in sorted((base / 'work').glob('*/.git'))):  # a work area: only when nothing is unsaved
        tick('the work area %s for work not saved' % area.name)
        todo = run(['git', '-C', str(area), 'status', '--porcelain'], cwd=str(root)).stdout.splitlines()
        sent = run(
            ['git', '-C', str(area), 'log', '--format=%H', 'HEAD', '--not', '--remotes'], cwd=str(root)
        ).stdout.split()
        (dirty if todo or sent else clean).append((area, len(todo), len(sent)))
    if clean:
        undo = 'git -C %s worktree remove AREA, for each of: %s' % (
            q(str(root)),
            ' '.join(q(str(a)) for a, *_ in clean),
        )
        add(
            n,
            'project',
            'the work areas with nothing unsaved (%d)' % len(clean),
            undo,
            True,
            tuple(a for a, *_ in clean),
            root,
            kind='worktree',
        )  # noqa: E501
    for area, files, commits in dirty:
        kept(
            n,
            'project',
            'the work area %s holds %d unsaved file%s and %d commit%s not sent: it is yours'
            % (shown(area.name), files, 's' * (files != 1), commits, 's' * (commits != 1)),
        )  # noqa: E501
    n = next(slots)
    half = [os.path.relpath(f['path'], root) for f in guard._read(guard._dir(root) / guard.MARKER).get('files') or []]
    if half:  # what a killed set-up left half made
        what = 'files a killed set-up left half made (%d: %s)' % (len(half), ', '.join(shown(x) for x in half[:6]))
        add(n, 'project', what, 'run set-up again: it offers to take back exactly these files', True)
    n, second = next(slots), []
    for hooks in sorted((root / '.factory').rglob('hooks.json')):  # the second tool's hook, in a run's own tool folder
        if 'codexhook.py' in hooks.read_text(encoding='utf-8'):
            second += [f for f in (hooks, hooks.with_name('config.toml')) if f.is_file()]
    group(n, 'project', "the second tool's hook files", second, root)
    table = dict(install.INSTALL_TARGETS, **(cfg.get('install_targets') or {}))
    for raw in sorted({r for t in table.values() for r in (t.get('skills_dir'), t.get('user_skills_dir')) if r}):
        n, ours, others, aged, strange = next(slots), [], [], [], []
        folder = Path(raw.replace('~', str(home), 1)) if raw.startswith('~') else root / raw
        tick('the skills in %s' % shown(str(folder)))
        written = install.shapes(root, cfg, folder=folder)  # what install writes at each path, through the formatter
        where = 'home' if raw.startswith('~') else 'project'
        for p in sorted(folder.glob('*/SKILL.md')):
            text = p.read_text(encoding='utf-8')
            if not (m := install.STAMP.search(text)):  # no stamp: a skill of yours, never listed
                continue
            if m.group(2) and m.group(2) != install.project_name(root, cfg):  # a shared folder: another project's set
                others.append((p.parent.name, shown(m.group(2))))
                continue
            src = install.kit_skills().get(p.parent.name)
            ok = src is not None and install.state_of(text, src, written.get(p.parent.name)) == 'current'
            if ok and not p.parent.is_symlink():
                ours.append(p)  # the file: the folder goes only when nothing else is in it
            elif ok or m.group(1) == install.__version__:
                strange.append(p.parent.name)
            else:
                aged.append((p.parent.name, shown(m.group(1))))
        yours = sum(1 for p in ours for f in p.parent.rglob('*') if f.is_file() and f != p)
        yours and kept(n, where, "%d files in those skill folders that are not the kit's" % yours)
        if others:
            names = ', '.join('%s (%s)' % x for x in others[:6])
            kept(n, where, "%d skills that are another project's, never removed here: %s" % (len(others), names))
        if aged:
            names = ', '.join('%s (stamped by kit %s)' % x for x in aged[:6])
            kept(
                n,
                where,
                '%d skills of another kit version, not removed by this one: %s: remove them by hand'
                % (len(aged), names),
            )  # noqa: E501
        strange and kept(
            n,
            where,
            "%d skills that are not exactly the kit's text or are linked: %s" % (len(strange), ', '.join(strange[:6])),
        )  # noqa: E501
        group(n, where, "the kit's skills in " + shown(str(folder)), ours, folder)
    n = next(slots)
    if cfg.get('approval_store') and (key := approvals.key_file(root / cfg['approval_store'])).is_file():
        add(n, 'home', key, 'rm %s (approvals made with it stop counting)' % q(str(key)), True, key, key.parent)
    n = next(slots)
    places = [root / cfg['approval_store']] if cfg.get('approval_store') else []
    places += [x for x in (base / 'records', base / 'approvals', base / 'applied') if x.is_dir()]
    seen = [f for x in dict.fromkeys(places) if x.is_dir() for f in x.rglob('*') if f.is_file()]
    if seen:  # your yes answers: shown with their count and size, and never removed by the kit
        size = sum(f.stat().st_size for f in seen)
        at = ', '.join(shown(str(x)) for x in dict.fromkeys(places) if x.is_dir())
        what = 'your records of what you approved, in %s (%d files, %d KB)' % (at, len(seen), -(-size // 1024))
        undo = 'rm -r %s (each yes you gave goes with it)' % ' '.join(
            q(str(x)) for x in dict.fromkeys(places) if x.is_dir()
        )  # noqa: E501
        add(n, 'project', what, undo, False)
    n = next(slots)
    if (base / 'local-leak-terms.txt').is_file():  # the list of private names: yours, never removed
        kept(n, 'project', 'your list of private names, .factory/local-leak-terms.txt: it is yours')
    n = next(slots)  # the folders the kit made, each only once nothing is left in it
    dirs = []
    for here, names, _ in os.walk(base):  # a work area is one unit: git removes it whole, its folders are not walked
        tick('the folders of .factory')
        names[:] = [] if here == str(base / 'work') else [x for x in names if not os.path.islink(Path(here, x))]
        dirs += [Path(here, x) for x in names if str(Path(here, x).relative_to(root)) not in below]
    dirs.sort(key=lambda d: -len(d.parts))
    empty = [d for d in dirs if not any(d.iterdir())]
    if empty:
        add(
            n,
            'project',
            'folders left empty in .factory (%d)' % len(empty),
            'rmdir ' + ' '.join(q(str(d)) for d in empty),
            True,
            tuple(empty),
            root,
            kind='empty',
        )  # noqa: E501
    n = next(slots)
    if base.is_dir():  # last of the project's: the folder itself, which goes once what is in it is gone
        if left := left_in(base, out):  # said, never an undo that ends in "Directory not empty"
            what = ', '.join(shown(str(f.relative_to(base))) for f in left[:4]) + (' ...' if len(left) > 4 else '')
            kept(
                n,
                'project',
                f'.factory/ holds {len(left)} files of yours or that the kit never removes ({what}): it stays',
            )
        else:
            add(n, 'project', '.factory/', 'rmdir ' + q(str(base)), True, base, root)
    n = next(slots)
    names = run(
        ['git', 'for-each-ref', '--format=%(refname:short)', *('refs/heads/' + x for x in BRANCH_AREAS)], cwd=str(root)
    ).stdout.split()
    mine, other = kit_branches(gh, names, kit_logins(cfg, gh))
    if mine:  # the branches a card leaves here: said, with the command to delete them, never run
        many = "git branch --list 'task/*' 'plan/*' 'lessons/*' | xargs git branch -d"
        gone = 'git branch -d ' + ' '.join(q(x) for x in mine) if len(mine) <= 5 else many
        what = 'the local task branches (%d)%s' % (len(mine), '; GitHub was not asked' * (gh is None))
        add(n, 'project', what, gone, False)
    if other:
        kept(n, 'project', "%d local branch(es) are named like the kit's but are not shown to be: not listed" % other)
    for n, (where, texts) in sorted(kept_by.items()):  # what is kept: with the item of its number, or alone
        same = [i for i, x in enumerate(out) if x.slot == n]
        if same:
            out[same[0]] = out[same[0]]._replace(what=out[same[0]].what + '; kept: ' + '; '.join(texts))
        else:
            add(n, where, 'kept: ' + '; '.join(texts), '', False, look='kept')
    tick('GitHub')
    return out + github(root, cfg, gh, record, repo, main, slots, why, watch)


BRANCH_AREAS = ('task/', 'plan/', 'lessons/', 'factory/setup')  # where the kit's branches are (`flow.FACTORY_BRANCH`)
MOST_ASKED = 100  # branches of one listing whose pull requests are asked: the rest are named, not listed to delete


def kit_logins(cfg, gh):
    """The accounts that are the kit's: the signed-in one and those the settings name (the queue reads cards so)."""
    mine = [gh.login() if gh else '', *(str(x) for x in (cfg.get('accounts') or {}).values())]
    return {x.lower() for x in mine if x}


def kit_branches(gh, names, logins):
    """(the branches named as the kit's that a pull request of the kit's accounts came from, how many are named so but
    not shown to be the kit's): a branch of the owner's may be named like the kit's, and is never listed to delete."""
    named, mine = [x for x in names if flow.is_factory_branch(x)], []
    if gh is None:  # GitHub could not be asked: the kit's naming is all there is to go on
        return named, 0
    for x in named[:MOST_ASKED]:
        try:
            prs = gh.prs_for_branch(x)
        except FactoryError:
            continue
        if any(((p.get('user') or {}).get('login') or '').lower() in logins for p in prs or [] if isinstance(p, dict)):
            mine.append(x)
    return mine, len(named) - len(mine)


def github(root, cfg, gh, record, repo, main, slots, why='', watch=lambda _: None):
    """The kit's things on GitHub that are there now; each with the command that undoes it, printed and never run."""
    out, q = [], shlex.quote

    def add(n, what, undo, sure=False, look=''):
        out.append(Item('github', what, undo, sure, None, None, look, n))

    watch('GitHub: the page issue')
    pages, n = (cfg.get('page_issue'), next(slots))
    if gh is None:  # no token: nothing is asked of GitHub, and each kind set-up makes there is named, as not looked at
        add(n, UNREAD_ON_GITHUB, '', look='unread: ' + (why or 'it could not be asked'))
        return out
    if pages:
        page = [i for i in gh.issues_all('factory-page') if i['number'] == pages]
        sure = bool(page and '<!-- factory-page -->' in (page[0].get('body') or ''))
        close = 'gh issue close %s -R %s' % (pages, repo)
        add(
            n, 'the page issue #%s' % pages, close if sure else '', sure, look=('gh issue view %s' % pages) * (not sure)
        )
    watch('GitHub: the labels')
    labels, n = asked(gh, 'labels?per_page=100', True), next(slots)  # set-up records the page issue's number only
    ours = {x[0] for x in publish.LABELS} | set(cfg.get('risk_labels') or [])
    mine = [lb['name'] for lb in labels or [] if lb.get('name') in ours]
    what = 'the labels set-up made (%d: %s)' % (len(mine), ', '.join(shown(x) for x in mine))
    mine and add(n, what, '', look='gh label list -R ' + repo)
    watch('GitHub: the open cards')
    cards, n = [c for c in gh.issues(cfg.get('label') or 'factory') if c['number'] != pages], next(slots)
    ours = kit_logins(cfg, gh)  # anyone can label an issue: only the kit's accounts' are the kit's (as `queue.opened`)
    strangers = [c for c in cards if ((c.get('user') or {}).get('login') or '').lower() not in ours]
    cards = [c for c in cards if c not in strangers]
    if strangers:
        what = "%d open issue(s) carry the card label, not opened by the kit's accounts" % len(strangers)
        add(next(slots), what, '', look='gh issue list -R %s --label %s' % (repo, cfg.get('label') or 'factory'))
    if cards:
        nums = [c['number'] for c in cards]
        label = cfg.get('label') or 'factory'
        many = "gh issue list -R %s --label %s --state open --json number -q '.[].number'" % (repo, label)
        many += ' | xargs -I{} gh issue close {} -R ' + repo
        close = ' ; '.join('gh issue close %d -R %s' % (x, repo) for x in nums) if len(nums) <= 5 else many
        add(n, 'the open cards (%d)' % len(nums), close)
    watch('GitHub: the task branches')
    n, names = next(slots), []
    for area in BRANCH_AREAS:
        refs = asked(gh, 'git/matching-refs/heads/' + area, True)
        names += [x['ref'][len('refs/heads/') :] for x in refs or [] if isinstance(x, dict) and x.get('ref')]
    names, other = kit_branches(gh, [x for x in names if x != publish.BRANCH], ours)
    if names:
        many = "git ls-remote --heads origin 'task/*' 'plan/*' 'lessons/*' | cut -f2 | sed 's|refs/heads/||'"
        many += ' | xargs git push origin --delete'
        gone = 'git push origin --delete ' + ' '.join(q(x) for x in names) if len(names) <= 5 else many
        add(n, 'the task branches (%d)' % len(names), gone)
    if other:
        what = "%d branch(es) on GitHub are named like the kit's, with no pull request of its accounts" % other
        add(next(slots), what, '', look='git ls-remote --heads origin')
    watch('GitHub: the protection of the main branch')
    n, have, prot = next(slots), gh.protection(main), record.get('protection')
    if have is not None and isinstance(prot, dict) and prot.get('branch') == main:
        when = shown(str(prot.get('date') or '?'))
        add(
            n,
            'the protection of %s: set by the kit on %s' % (main, when),
            'gh api -X DELETE repos/%s/branches/%s/protection' % (repo, main),
            True,
        )  # noqa: E501
    elif have is not None:  # the owner's own rule may be what is there
        add(n, 'the protection of ' + main, '', look='gh api repos/%s/branches/%s/protection' % (repo, main))
    n = next(slots)
    if gh.branch_sha(publish.BRANCH):
        add(n, 'the ref ' + publish.BRANCH, '', look='git ls-remote origin ' + publish.BRANCH)
    n = next(slots)
    if asked(gh, 'git/ref/' + halts.CLAIM[len('refs/') :]):
        add(n, 'the ref ' + halts.CLAIM, '', look='git ls-remote origin ' + halts.CLAIM)
    return out


def left_in(base, items):
    """What stays in `.factory` once every removable item of `items` is gone: the files nothing removes (the records,
    the tracked files, a work area with unsaved work, the owner's own), a work area counted as one."""
    gone = set()
    for i in items:
        if i.sure and i.path is not None and i.base is not None:
            gone |= {Path(x) for x in (i.path if isinstance(i.path, tuple) else (i.path,))}
    left = []
    for here, names, files in os.walk(base):
        here = Path(here)
        if here == base / 'work':  # a work area is one unit: gone, or left
            left += [here / x for x in names if here / x not in gone]
            names[:] = []
        for f in files:
            path = here / f
            if path not in gone and not any(parent in gone for parent in path.parents):
                left.append(path)
    return sorted(left)


def say_what(item):
    """What an item is, in a few words, for the line said before its undo works."""
    return item.what if len(item.what) <= 160 else item.what[:157] + '...'


def say(item):
    if item.look == 'kept':  # said and never removed: a count, not an undo
        return '%s [%s]: %s' % (item.where, token(item), item.what)
    if item.look.startswith('unread'):
        return '%s: %s (%s)' % (item.where, item.what, item.look[len('unread: ') :])
    if item.undo:
        if isinstance(item.path, (list, tuple)):  # a group the kit undoes: a long command is one taking all its paths
            undo = item.undo if len(item.undo) <= 240 else 'it takes them all (%d paths)' % len(item.path)
        elif item.path:  # one path the kit undoes: its whole command, however long the folder's name
            undo = item.undo
        else:  # said for the owner to run: the whole command, cut only past a screen
            undo = item.undo if len(item.undo) <= 1500 else item.undo[:1497] + '...'
        done = ('Undo: %s' if item.path else 'Undo by hand, the kit does not do this one: %s') % undo
        if item.look:  # another kit version wrote it: not removed here, and the owner can by hand
            done += ' (%s, not this version: I do not remove it; remove it by hand if it is not wanted)' % item.look
        elif not item.sure and item.path is None and item.where != 'github':
            done += " (the kit's own text is not what is there: I do not remove it)"
        return '%s [%s]: %s. %s' % (item.where, token(item), item.what, done)
    if item.look.startswith('another'):
        return '%s: %s is %s: I never remove it' % (item.where, item.what, item.look)
    return "%s: %s: may be yours or the kit's: I kept no record that the kit made it. Look at: %s" % (
        item.where,
        item.what,
        item.look,
    )


def inside(p, base):
    """Whether `p` is where it should be: inside `base` (named as given or by its real name: a Mac's temporary folder is
    a link), no link below it and no `..` on the way."""
    p, real = Path(p), os.path.realpath(base)
    top = next((a for a in (p, *p.parents) if os.path.realpath(a) == real), None)  # `base` by the spelling `p` gives it
    return (
        top is not None and '..' not in p.parts and os.path.realpath(p) == os.path.join(real, os.path.relpath(p, top))
    )


def undo(item):
    """`remove` with a line every few seconds while it takes long: a big removal is never silent."""
    watch = Watch('Still removing')
    try:
        return remove(item, watch)
    finally:
        watch.stop()


def remove(item, watch):
    """Remove one verified item: a file whose bytes are the kit's, a group of them, a folder only when nothing is
    left in it, a work area git agrees has nothing unsaved, or the kit's own lines of a file (the rest as it was).
    Never through a link; else a refusal in words, never a crash."""
    if not item.sure or item.path is None or item.base is None:
        raise FactoryError('I do not remove %s: %s' % (item.what, item.undo or 'it may be yours; see ' + item.look))
    paths = [Path(x) for x in (item.path if isinstance(item.path, tuple) else (item.path,))]
    if not all(inside(p, item.base) for p in paths):
        raise FactoryError('I do not remove %s: a link or a path out of its folder is in the way' % item.what)
    try:
        if item.kind == 'worktree':
            for p in paths:  # git itself refuses a work area that holds changes
                watch('the work area %s' % p.name)
                r = run(['git', '-C', str(item.base), 'worktree', 'remove', str(p)])
                if r.returncode:
                    raise FactoryError('I did not remove %s: %s' % (p.name, short(r.stderr or r.stdout)))
        elif item.kind == 'files':
            for k, p in enumerate(paths):
                k % 50 or watch('%d of %d files of: %s' % (k, len(paths), item.what[:80]))
                p.unlink()
                for d in p.parents:  # a folder the runner made goes once it holds nothing
                    if d == Path(item.base) / '.factory' or not d.is_dir() or any(d.iterdir()):
                        break
                    d.rmdir()
        elif item.kind == 'empty':
            gone = [p for p in paths if p.is_dir() and not any(p.iterdir())]
            [p.rmdir() for p in gone]
            return 'removed %d empty folders (%d were not empty now and stay)' % (len(gone), len(paths) - len(gone))
        item.lines and [
            filesafe.check(item.base, p) for p in paths
        ]  # every file is looked at before the first is edited
        for p in () if item.kind else paths:
            if item.lines:  # the kit's own lines of a file that holds yours too: the others stay exactly as they were
                todo, kept = list(item.lines), []
                for line in p.read_bytes().decode(errors='surrogateescape').splitlines(keepends=True):
                    bare = line.rstrip('\r\n')
                    todo.remove(bare) if bare in todo else kept.append(line)
                filesafe.write(item.base, os.path.relpath(p, item.base), ''.join(kept).encode(errors='surrogateescape'))
                gone = (p.parent.parent / MADE, set(item.lines))  # what the kit added is no longer there to be taken
                if p.name == 'exclude':
                    record = made_record_at(gone[0])
                    textio.write_text(
                        gone[0], json.dumps(dict(record, exclude=sorted(set(record.get('exclude') or []) - gone[1])))
                    )
                else:
                    note_made(item.base, 'master_markers', False)
            elif p.is_dir() and not p.is_symlink() and item.tree:
                shutil.rmtree(p)
            elif p.is_dir() and not p.is_symlink():
                p.rmdir()  # a folder with anything in it is not emptied here
            else:
                p.unlink()
                if p.name == 'SKILL.md':
                    try:
                        p.parent.rmdir()  # the folder goes with its file only when nothing else is in it
                    except OSError:
                        pass
    except OSError as e:
        raise FactoryError(
            'I did not remove %s (%s). Look at it, then run: %s' % (item.what, e.strerror, item.undo)
        ) from None
    return 'removed ' + item.what


def short(text):
    return ' '.join(str(text).split())[:200]
