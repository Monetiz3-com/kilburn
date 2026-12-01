"""The reader of packs: the team's own skills, servers, test-runner profiles, conventions, glossary and closed paths,
kept on main under `.factory/packs/<pack>/` (one folder for each pack). Everything is read from `origin/<main>` (or from
the exact head of a change that adds it), never from the working copy; it is bounded in size and scanned for secrets.
Each part of a pack has an owner module that names `pack_check(files)` (what is wrong with its files),
`pack_commands(files)` (what its files would have the kit run) and `pack_prove(at, cfg, changed)` (the proof a change to
it must pass), or the same three under the part's own prefix, registered in `OWNERS` when the part lands. The rules of
the change that carries a pack, its commands, its page, and the checks and proofs of its parts are in `sfk/pack.py`."""

import importlib
from collections import Counter
from types import SimpleNamespace

from sfk import leaks, tasks
from sfk.common import git

ROOT = '.factory/packs/'
FILE_BYTES, PACK_FILES, PACKS, COMMAND_CHARS = 20 * 1024, 60, 10, 500
PARTS = {  # part -> the word for one of it, in the owner's page
    'skills': 'skill',
    'conventions': 'convention',
    'servers': 'server',
    'profiles': 'test runner',
    'glossary': 'glossary',
    'closed': 'closed path',
}
OWNERS = {
    'glossary': 'sfk.pack:glossary',
    'skills': 'sfk.pack:skills',
    'conventions': 'sfk.pack:conventions',
    'closed': 'sfk.pack:closed',
    'profiles': 'sfk.pack:profiles',
    'servers': 'sfk.pack:servers',
}  # part -> 'module' or 'module:prefix' of the code that owns it; each part's owner adds its line


# Owed to the core, and said so: the merge job and the page act on what `scan` leaves out, so by what the core is it
# belongs there; it stays here only because `read` and `dropped` call it and the core's `sfk/pack.py` imports this
# module (a move would make each import the other).
def scan(root, cfg, ref=None):
    """({path: text}, {path: why it was left out}, [problems of the whole]) for every pack file at `ref` (default
    main). A file that is a link, too big, in a pack of too many files, or holds a secret or a private word is left
    out."""
    ref = ref or 'refs/remotes/origin/' + cfg['main']  # as every other read of main: one pass reads it once
    rows = []
    for line in git(root, 'ls-tree', '-r', '--long', '-z', ref, '--', ROOT, check=False).stdout.split('\0'):
        if not line:
            continue  # -z: the real name, a new line or a non-ASCII letter in it never quoted
        meta, path = line.split('\t', 1)
        mode, _, _, size = meta.split()
        rows.append((path, mode, int(size) if size.isdigit() else 0))
    each = Counter(p[len(ROOT) :].split('/')[0] for p, _, _ in rows)
    out, dropped, whole, names = {}, {}, [], leaks.terms(root) if rows else []  # no pack: no more reading
    if len(each) > PACKS:
        whole.append('there are %d packs: at most %d' % (len(each), PACKS))
    for path, mode, size in rows:
        n = each[path[len(ROOT) :].split('/')[0]]
        if mode == '120000':
            dropped[path] = 'is a link: a pack holds only files'
        elif size > FILE_BYTES:
            dropped[path] = 'is %d KB: at most %d KB a file' % (size // 1024 + 1, FILE_BYTES // 1024)
        elif n > PACK_FILES:
            dropped[path] = 'is one of %d files of its pack: at most %d' % (n, PACK_FILES)
        else:
            text = tasks.show(root, ref, path) or ''
            found = leaks.scan_text(text, names, 'builtin')
            if found:
                dropped[path] = 'holds a secret or a private word (%s)' % leaks.redact(found[0])
            else:
                out[path] = text
    return out, dropped, whole


def read(root, cfg, ref=None):
    """({path: text}, [problems]): `scan`, with each left-out file said in a sentence that starts with its path."""
    out, dropped, whole = scan(root, cfg, ref)
    return out, whole + ['%s %s' % x for x in sorted(dropped.items())]


def dropped(root, cfg, part, ref=None):
    """{path: why} for the files of one part that were left out, to say on the page and in doctor."""
    return {p: why for p, why in scan(root, cfg, ref)[1].items() if part_of(p)[1] == part}


def part_of(path):
    """('<pack>', '<part>') of a file under `.factory/packs/`: the part is its folder, or the file for `pack.json`."""
    rest = path[len(ROOT) :].split('/')
    part = rest[1] if len(rest) > 1 else ''
    return rest[0], part.rsplit('.', 1)[0] if part in ('glossary.md', 'closed.json') else part


def files(root, cfg, part, ref=None):
    """{path: text} of one part ('skills', 'servers', ...) of every pack, read from main."""
    return {p: t for p, t in read(root, cfg, ref)[0].items() if part_of(p)[1] == part}


def owner_of(part):
    """The functions that own a part: `check(files) -> [problems]`, `commands(files) -> [(what, command)]` and
    `prove(at, cfg, changed) -> [problems]` (the last two may be absent), from `OWNERS[part]`, `module` or
    `module:prefix` (the functions are `<prefix>_check`, `<prefix>_commands`, `<prefix>_prove`; the prefix is `pack`
    when none is given). A part whose owner lists no commands of its own, because its checks are in the core and its
    commands are listed beside this reader, has them taken from that module's `pack_commands`. None until that part
    has landed."""
    module, _, prefix = OWNERS.get(part, '').partition(':')
    try:
        mod = importlib.import_module(module) if module else None
    except ImportError:
        mod = None
    if mod is None:
        return None
    check = getattr(mod, (prefix or 'pack') + '_check', None)
    commands = getattr(mod, (prefix or 'pack') + '_commands', None)  # an owner that lists its own commands is used
    if commands is None:
        from . import profilecheck, serverpart  # here, not at the top: serverpart imports the core's server module

        lists = {'profiles': profilecheck, 'servers': serverpart}  # part -> the module beside this one that lists them
        commands = lists[part].pack_commands if part in lists else None
    return (
        SimpleNamespace(
            check=check,
            commands=commands or (lambda files: []),
            prove=getattr(mod, (prefix or 'pack') + '_prove', lambda at, cfg, changed: []),
        )
        if check
        else None
    )


def counts(paths):
    """'3 skills, 2 servers, 1 test runner' for the files `paths`, in words."""
    n = Counter(part_of(p)[1] for p in paths)
    return ', '.join(
        '%d %s%s' % (n[k], word, '' if n[k] == 1 or k in ('glossary', 'closed') else 's')
        for k, word in PARTS.items()
        if n[k]
    )
