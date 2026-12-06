"""freshstart.hiding: the old instruction files the owner agreed to hide are left out of an agent's work area BY FILE
(a sparse checkout of the agent's own work tree), and the commands that would bring them back are listed.

The work tree is made without the files (`git worktree add --no-checkout`, a non-cone list of `/*` and `!/<file>`,
then the files of the commit are read in); main keeps them, a commit made there still holds them, and the project's own
checks run in the full copy, never in an agent's. The guard (`sfk.hook`) asks `undoes` of a git command and refuses
with its sentence; the core asks `present` before a run starts.

What it covers and what it does not is in docs/MODULES.md: the git commands that bring a hidden file back or read the
history (and every command inside a substitution, function, alias or array the shell builds), refused while any file is
hidden, or when the list the guard was told of cannot be read. Hiding is advice to a model tool that loads instruction
files by their place: a tool that is pointed at a path reads what is there."""

import os
import re
import shlex
import sys
from pathlib import Path

from hostos import textio

from sfk.common import FactoryError, NoRoom

UNREADABLE = '?'  # stands for the hidden files when the list cannot be read
LOCKED = (
    'the list of hidden files cannot be read, so the commands that could bring hidden text back (history reads, '
    'checkout, restore) are refused until it can'
)
SHELL_BUILT = '_shell_built_'  # the word `inner` hands the guard for a line whose git command the shell builds
SHELL_SAY = (
    'this line defines a function or alias, sets the words with `set --`, or expands an array or `$@` while it runs '
    'git, and files are hidden from agents: the shell could build a git command that brings them back; type the '
    'git command out'
)
BUILT = (  # what lets a shell stand in for a git command's own words
    re.compile(r'(?:^|[;&|({\n])\s*(?:function\s+[\w.:-]+|[\w.:-]+\s*\(\s*\)\s*\{?)'),  # a function
    re.compile(r'\balias\b|expand_aliases'),  # an alias
    re.compile(r'(?:^|[;&|\n])\s*set\s+--(?:\s|$)'),  # `set --`: the words that `$@` will hold
    re.compile(r'\$[@*]|\$\{[^}]*[@*]\]?\}'),  # `$@`, `$*`, `${a[@]}`
)
VARIABLE = ('checkout', 'restore', 'diff', 'log', 'show', 'grep', 'rev-parse', 'stash', 'reflog', 'switch')
KEEP = ('.factory/',)  # the kit's own folder is never hidden
BARRED = (
    'sparse-checkout',
    'read-tree',
    'update-index',
    'checkout-index',
)  # every form of these undoes or edits the hiding
PRESENT = (
    'files the owner agreed to hide are in this work area (%s): remove the work area, and the next run makes it again'
)
HISTORY = (
    'archive',
    'show',
    'blame',
    'format-patch',
    'bundle',
    'clone',
    'cat-file',
    'annotate',
    'whatchanged',
    'range-diff',
    'difftool',
    'unpack-file',
    'fast-export',
    'diff-index',
    'diff-files',
)
PATCHY = re.compile(
    r'^(?:-[pu]|--(?:patch|stat|shortstat|numstat|name-only|name-status|raw|summary|cc|full-diff)\b|-[SGL])'
)
REVISION = re.compile(
    r'^(?:HEAD|FETCH_HEAD|ORIG_HEAD|refs/|origin/|[0-9a-f]{7,40}$)|[~^@]|\.\.|:'
)  # a rev, a range, a path in a rev
LISTS = ('sparse-checkout', 'hidden.txt', 'verb-names.txt')  # the files that name what is hidden
SAY = 'this file is hidden from agents (%s); the commands that bring hidden files back are not allowed'


class Hidden(list):
    """The hidden files, and in `whole` the folders among the entries that are hidden with all they hold: the work
    area's list names such a folder once, not each file in it."""

    whole = ()


def files(root, cfg, ref, git):
    """The tracked files under the paths the owner agreed to hide, on `ref` (empty unless the choice is `hidden`)."""
    paths = [p.rstrip('/') for p in cfg.get('agent_surfaces') or [] if p.strip('/')]
    if cfg.get('surface_choice') != 'hidden' or not paths:
        return []
    out = git(root, 'ls-tree', '-r', '--name-only', '-z', ref, '--', *paths, check=False).stdout
    got = Hidden(sorted(f for f in out.split('\0') if f and not f.startswith(KEEP)))
    if broken := [
        f for f in got if '\n' in f or '\r' in f
    ]:  # a list is one name to a line: such a name cannot be in it
        raise FactoryError('%r has a line break in its name, so it cannot be hidden: rename it' % broken[0])
    got.whole = tuple(p for p in cfg['agent_surfaces'] if p.endswith('/') and not any(k.startswith(p) for k in KEEP))
    return got


def lines(hidden):
    """The lines of the non-cone list for `hidden`: a whole folder once as `!/<folder>/`, a file by itself."""
    whole = tuple(getattr(hidden, 'whole', ()))
    return [pattern(w) for w in whole] + [pattern(f) for f in hidden if not f.startswith(whole)]


def pattern(path):
    """One file as a line of the non-cone list: `!/<path>`, with what the list reads as its own words escaped."""
    return '!/' + ''.join('\\' + c if c in '*?[\\ ' or (i == 0 and c in '#!') else c for i, c in enumerate(path))


def prepare(root, path, start, hidden, git, branch=None, include=None):
    """Make the work tree `path` at `start` (on `branch`, or detached) with no file checked out, and the list that
    leaves the `hidden` files out (a folder once, a file by itself). With `include` (the lines of what a sparse area
    holds: `sparse.area`) the list starts from those, not from `/*`."""
    git(root, 'worktree', 'add', '-q', '--no-checkout', *(['-B', branch] if branch else ['--detach']), str(path), start)
    git(root, 'config', 'extensions.worktreeConfig', 'true')
    git(path, 'config', '--worktree', 'core.sparseCheckout', 'true')
    git(path, 'config', '--worktree', 'core.sparseCheckoutCone', 'false')
    listing = Path(
        git(path, 'rev-parse', '--path-format=absolute', '--git-path', 'info/sparse-checkout').stdout.strip()
    )
    listing.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(listing, ''.join(x + '\n' for x in include or ['/*']) + ''.join(x + '\n' for x in lines(hidden)))


def add(root, path, start, hidden, git, branch=None, include=None):
    """Make the work tree `path` at `start` (on `branch`, or detached) without the `hidden` files."""
    prepare(root, path, start, hidden, git, branch, include)
    git(path, 'read-tree', '-mu', 'HEAD')


WAY = (
    ' This is %s. The task\'s part of the project would fit (agent_area "sparse"; paths with no folder of their own, '
    'such as `**/*.py`, mean the whole project), and so would more free disk.'
)


def room_for(root, cfg, start, git, only, where, what):
    """Asks the disk for an area of `only` (or the whole project, the hidden files left out) at `start`: the one
    sentence, with the area it is for and the ways out, when it does not fit; nothing is made first."""
    from management import copyroom

    block = copyroom.block_of(where)
    size = (
        copyroom.measure(root, start, cfg, block)[1]
        if only is None
        else copyroom.bytes_of(root, start, cfg, only, block)
    )
    try:
        copyroom.room(size, where, 1, what, str)
    except NoRoom as e:
        raise NoRoom(str(e) + WAY % what) from None


def make(root, cfg, path, start, git, branch=None, only=None, what="an agent's area"):
    """An agent's work area at `path` (on `branch`, or detached) at `start`: the tracked files that are not hidden (or,
    with `only`, the include lines of `sparse.area`, those it holds), after the disk is asked: an area that cannot fit
    is refused in one sentence, not by git part way through."""
    from management import copyroom

    hidden = files(root, cfg, 'refs/remotes/origin/' + cfg['main'], git)
    room_for(root, cfg, start, git, only, copyroom.nearest(path), what)  # the disk the area is written on
    if hidden or only is not None:
        add(root, path, start, hidden, git, branch, only)
    else:
        git(root, 'worktree', 'add', '-q', *(['-B', branch] if branch else ['--detach']), str(path), start)


def kept_outside(path, only, git):
    """The first file of the area with a change not committed (staged, added or edited) that the part `only` would not
    hold, or '': git would take its copy out of the work tree, so the area is not narrowed while it is there."""
    from . import sparse

    changed = git(path, 'diff', '--name-only', '-z', 'HEAD', check=False).stdout.split('\0')
    return next((n for n in changed if n and not sparse.covered(only, [n])), '')


def retarget(root, cfg, path, start, git, only, what):
    """Makes the area at `path` hold what `only` says (None: the whole project, the hidden files left out) when it
    holds something else: its list is written again and the work tree brought to it (`sparse-checkout reapply`: the
    index, and so a file staged and not yet committed, is kept), after the disk is asked. An area git cannot change is
    left as it was (the list is put back). True when it was changed."""
    from management import copyroom

    hidden = files(root, cfg, 'refs/remotes/origin/' + cfg['main'], git)
    listing = Path(
        git(path, 'rev-parse', '--path-format=absolute', '--git-path', 'info/sparse-checkout').stdout.strip()
    )
    have = listing.read_text(encoding='utf-8') if listing.is_file() else None
    want = ''.join(x + '\n' for x in only or ['/*']) + ''.join(x + '\n' for x in lines(hidden))
    if have == want or (have is None and only is None and not hidden):
        return False
    if only is not None and (kept := kept_outside(path, only, git)):
        print(
            'The work area keeps the whole project for now: it holds uncommitted changes outside the part (%s).' % kept,
            file=sys.stderr,
        )
        return False
    room_for(root, cfg, start, git, only, copyroom.nearest(path), what)
    git(root, 'config', 'extensions.worktreeConfig', 'true')
    git(path, 'config', '--worktree', 'core.sparseCheckout', 'true')
    git(path, 'config', '--worktree', 'core.sparseCheckoutCone', 'false')
    listing.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(listing, want)
    if git(path, 'sparse-checkout', 'reapply', check=False).returncode:  # the index is kept: a staged file stays
        textio.write_text(listing, have or '/*\n')
        return False
    return True


REACHED = "a hidden file is read by its path in the project's own checkout (%s): the guard does not refuse it"


def reach(root, work, names):
    """'' when the guard refuses a read, from the work area `work`, of a hidden file by its path in the project's own
    checkout `root` (the way round the hiding), else the sentence that says it does not (doctor's test of it)."""
    from sfk import hook

    env = {'FACTORY_ROLE': 'builder', 'FACTORY_WORKTREE': str(work), 'FACTORY_ROOT': str(root)}
    ctx = hook.context(dict(env, FACTORY_HIDDEN=write(Path(work).parent, names)))
    got = hook.check_read(
        str(Path(root) / names[0]), str(work), ctx
    )  # refused by the hiding's own sentence, not another
    return '' if got and got['reason'].startswith(SAY.split(' (')[0]) else REACHED % names[0]


def tidy(root, n, prs):
    """A card that is done needs none of its work areas again: its build, spec and recut trees (named by its number) and
    the trees its reviews read (named by the pull requests `prs`) are removed, with git's record of each, so the disk
    holds the cards in flight only. The names removed."""
    import shutil

    from sfk import common, flow

    work = Path(root) / '.factory' / 'work'
    names = [b.replace('/', '-') for b in (flow.branch(n), flow.spec_branch(n), flow.recut_branch(n))]
    gone = [x for x in names + ['review-%d' % p for p in prs] if (work / x).is_dir() and not (work / x).is_symlink()]
    for x in gone:
        common.git(root, 'worktree', 'remove', '--force', str(work / x), check=False)
        shutil.rmtree(str(work / x), ignore_errors=True)
    return gone


def into(box, hidden, git):
    """Leave the `hidden` files out of `box`, a clone of an agent's work tree (a clone checks every file out again),
    by the same rule: a non-cone list, then the files read out."""
    if hidden == [UNREADABLE]:  # no name is known: hiding nothing would start the box with every old file
        raise FactoryError('the list of files the owner hid cannot be read: the container is not started')
    git(box, 'config', 'core.sparseCheckout', 'true')
    git(box, 'config', 'core.sparseCheckoutCone', 'false')
    listing = Path(git(box, 'rev-parse', '--path-format=absolute', '--git-path', 'info/sparse-checkout').stdout.strip())
    listing.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(listing, '/*\n' + ''.join(pattern(f) + '\n' for f in hidden))
    for how in (
        '-mu',
        '--reset',
        '--reset',
    ):  # a file git finds not up to date it keeps and exits 0: refresh, then force
        git(box, 'update-index', '-q', '--really-refresh', check=False)
        git(box, 'read-tree', how, *['-u'] * (how != '-mu'), 'HEAD')
        if not (left := present(box, hidden)):
            return
    raise FactoryError("the box's clone still holds files the owner hid (%s): the container is not started" % left[0])


def inner(text):
    """The commands inside every `$(...)`, backtick, `<(...)` and `>(...)` of a command line, not counting the ones in
    single quotes: each is judged by the guard as a command typed alone."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == "'":
            j = text.find("'", i + 1)
            i = n if j < 0 else j + 1
        elif c == '\\':
            i += 2
        elif c == '`':
            j = text.find('`', i + 1)
            j = n if j < 0 else j
            out.append(text[i + 1 : j])
            i = j + 1
        elif c in '$<>' and text[i + 1 : i + 2] == '(':
            depth, j = 1, i + 2
            while j < n and depth:
                depth += (text[j] == '(') - (text[j] == ')')
                j += 1
            out.append(text[i + 2 : j - 1 if depth == 0 else j])
            i = j
        else:
            i += 1
    plain = re.sub(r"'[^']*'", "''", text)  # (single quotes: only text)
    if re.search(r'\bgit\b', plain) and any(rx.search(plain) for rx in BUILT):
        out.append('git ' + SHELL_BUILT)
    return out


def present(path, hidden):
    """The hidden files that are in the work area `path` after all."""
    return [f for f in hidden if os.path.lexists(os.path.join(str(path), f))]


NONE = '#none'  # the one line of a list that is empty on purpose: an empty file is damage
CUT = 'incomplete:list'  # in a list of names: the list cannot be read, so the guard refuses what runs a name


def names_in(where):
    """The names the launcher wrote for a run (one to a line). No path (the variable is not set): []. A path that is
    a missing, unreadable or empty file (a list emptied or deleted is not an empty list): `[CUT]`, which the guard
    reads as a list it cannot work from: what runs a script or target by name is refused, never silently off."""
    if not where:
        return []
    try:
        got = (
            [x for x in Path(where).read_text(encoding='utf-8').split('\n') if x.strip()]
            if Path(where).is_file()
            else []
        )
    except (OSError, ValueError):
        got = []
    return [x for x in got if x != NONE] if got else [CUT]


def listed(where):
    """The hidden files the launcher wrote for a run (one to a line). No path (the variable is not set): []. A path
    that is not a readable file holding names (missing, a folder, empty, owner-only for another user): `[UNREADABLE]`,
    which the guard treats as hidden files it cannot name: honoured or strictly refused, never silently off."""
    if where is None:
        return []
    try:
        got = [x for x in Path(where).read_text(encoding='utf-8').split('\n') if x] if Path(where).is_file() else []
    except (OSError, ValueError):
        got = []
    return got or [UNREADABLE]


def write(run_dir, hidden, name='hidden.txt'):
    """Write a list (the hidden files; the names found to hold a deploy verb, as `verb-names.txt`) into the run's
    folder (readable by whoever the box runs as); the path. A list that grows with the project is passed so, in a
    file, and never in the environment, which Linux limits to 131,072 bytes for one string."""
    path = Path(run_dir) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, '\n'.join(hidden) if hidden else NONE)  # an empty list says so, to be told from damage
    path.chmod(0o644)
    return str(path)


def _rel(word, base, cwd, root_relative=False):
    p = os.path.normpath(os.path.join(base if root_relative else cwd, word))
    return os.path.relpath(p, base)


PATHSPEC = (
    'diff',
    'log',
    'show',
    'diff-tree',
    'grep',
    'blame',
    'cat-file',
)  # the history reads whose output a pathspec limits
PASS = re.compile(r'--(?:cached|staged|no-merges|oneline)|-n?\d+')  # what stays when git is asked only for the names
DROP = re.compile(r'-[pu]|-U\d+|--(?:patch|stat|shortstat|summary|no-pager|no-color)')  # what only shapes the text
INSTEAD = ': run it with the hidden files left out, as `git %s -- %s`'
FORM = "this form can show files hidden from agents (git %s reads the project's history): name the paths you mean"


def _git(base, *args):
    from sfk.common import run

    return run(['git', '-C', base, *args], timeout=10)


def excludes(hidden, base):
    """One `:(exclude)PATH` for each hidden file, or for the shallowest folder of which every tracked file is hidden (a
    project with thousands of hidden files names a few folders): the pathspecs that leave the hidden ones out."""
    held, total, gone = set(hidden), {}, {}
    for f in _git(base, 'ls-files', '-z').stdout.split('\0'):
        for d in {f.rsplit('/', i)[0] for i in range(1, f.count('/') + 1)}:
            total[d], gone[d] = total.get(d, 0) + 1, gone.get(d, 0) + (f in held)
    top = set()
    for h in hidden:
        up = [h.rsplit('/', i)[0] for i in range(1, h.count('/') + 1)]
        top.add(next((d for d in reversed(up) if total.get(d) == gone.get(d)), h))
    return [':(exclude)' + x for x in sorted(top) if not any(x.startswith(y + '/') for y in top)]


def touches(path, held):
    """True when `path` (from the project's top) is a hidden file, a folder that holds one, or the whole project."""
    path = os.path.normpath(path).strip('/')
    return path in ('', '.') or path.startswith('..') or path in held or any(h.startswith(path + '/') for h in held)


def history(sub, args, hidden, base, cwd):
    """'' when a history read runs as typed: the paths it names are plainly not hidden (`rev:path`, `blame path`, a
    pathspec: git itself says which files the pathspecs take in), its exclusions leave every hidden file out, or the
    commits it reads touch none; else the sentence that gives the exact command to run instead, or None when no form is
    known for it (a hidden list that cannot be read, a hidden path named)."""
    rest = args[args.index(sub) + 1 :]
    pre, specs = (rest[: rest.index('--')], rest[rest.index('--') + 1 :]) if '--' in rest else (rest, [])
    held, words = set(hidden), [a for a in pre if a[:1] != '-']
    if hidden == [UNREADABLE]:
        return None
    if sub == 'cat-file' and any(x.startswith('--batch-check') or x in ('-t', '-s') for x in rest):  # types and sizes
        return None if any(x in ('--batch', '--batch-command') or x.startswith('--batch=') for x in rest) else ''
    colon = [a.partition(':')[2] for a in words if ':' in a]
    if colon:  # `rev:path`: only a path named from the top that is not hidden
        return '' if sub in ('show', 'cat-file') and not any(c[:1] == '.' or touches(c, held) for c in colon) else None
    if sub == 'blame':
        return '' if words and not touches(os.path.relpath(os.path.join(cwd, words[-1]), base), held) else None
    left = [a for a in specs if a.startswith((':!', ':^', ':('))]
    top = [a for a in specs if a not in left] or ['.']
    if specs and held.isdisjoint(_git(cwd, 'ls-files', '-z', '--', *top, *left).stdout.split('\0')):
        return ''
    if sub in ('diff', 'log', 'show') and all(a[:1] != '-' or PASS.fullmatch(a) or DROP.fullmatch(a) for a in pre):
        quiet = ['--name-only'] + ['--format='] * (sub != 'diff') + [a for a in pre if not DROP.fullmatch(a)]
        if held.isdisjoint(_git(cwd, sub, *quiet, '--', *specs).stdout.split('\n')):
            return ''
    return INSTEAD % (
        ' '.join(shlex.quote(x) for x in [sub, *pre]),
        ' '.join(shlex.quote(x) for x in top + left + excludes(hidden, base)),
    )


def _rev(word, base):
    """True when `word` names a revision of the project (or a range): by its shape, or because git knows it as one."""
    from sfk.common import run

    return (
        bool(REVISION.search(word))
        or run(['git', '-C', base, 'rev-parse', '-q', '--verify', word + '^{commit}']).returncode == 0
    )


def undoes(args, hidden, base, cwd):
    """The sentence that refuses a git command that brings hidden files back, or ''. `base` is the work area. With a
    list that cannot be read, the sentence says so."""
    why = _undoes(args, hidden, base, cwd)
    return LOCKED if why and hidden == [UNREADABLE] else why


def _undoes(args, hidden, base, cwd):
    if not hidden:
        return ''
    words, skip = [], False
    for a in args:  # the words that are no option and no option's value (`-C <folder>`, `-c <setting>`)
        words += [] if skip or a.startswith('-') else [a]
        skip = a in ('-C', '-c', '--git-dir', '--work-tree', '--namespace')
    sub = words[0] if words else ''
    if sub == SHELL_BUILT:
        return SHELL_SAY
    if '$' in sub or '`' in sub:  # the subcommand itself is built when the line runs
        return SAY % 'a git command named by the shell'
    if sub != 'commit' and any(a.endswith('$') or '$(' in a or '`' in a for a in args):  # built when it runs
        return SAY % 'a word built by a substitution'
    if sub in VARIABLE and any('$' in a for a in args):  # a revision or a path named by a variable
        return SAY % 'a word named by a variable'
    if '--ignore-skip-worktree-bits' in args:  # without it git leaves those paths alone
        return SAY % '--ignore-skip-worktree-bits'
    if sub in BARRED or (sub == 'worktree' and 'add' in words) or any('sparsecheckout' in a.lower() for a in args):
        return SAY % sub
    rest = [a for a in args if a != sub]
    if (
        sub in HISTORY
        or (sub == 'rev-parse' and any(':' in a for a in rest))
        or (sub in ('log', 'reflog', 'stash', 'diff-tree') and any(PATCHY.match(a) for a in rest))
        or (sub in ('diff', 'grep') and any(a in ('--cached', '--staged') for a in rest))
        or (sub in ('diff', 'grep') and any(_rev(a, base) for a in words[2 if sub == 'grep' else 1 :]))
    ):
        got = history(sub, args, hidden, base, cwd) if sub in PATHSPEC else None
        return '' if got == '' else FORM % sub + (got or '')
    if sub not in ('checkout', 'restore'):
        return ''
    if hidden == [UNREADABLE]:  # no file is named: a checkout or restore could be of any
        return SAY % 'the list of hidden files cannot be read'
    held = set(hidden)
    for w in words[1:]:
        rel = _rel(w, base, cwd)
        if rel in held or any(h.startswith(rel.rstrip('/') + '/') for h in held if rel != '.'):
            return SAY % rel
    return ''


def is_list(path):
    """True when `path` is a file that names what is hidden (git's sparse list, or the one the launcher wrote)."""
    return os.path.basename(str(path).rstrip('/')) in LISTS
