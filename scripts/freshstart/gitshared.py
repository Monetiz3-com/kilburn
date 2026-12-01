"""freshstart.gitshared: what an agent's git command would write into the git folder that its work area shares with
the owner's checkout, as facts. The principle: an agent's git commands read anything that is not hidden and write only
its work area's files and index, commits on its task branch and that branch on the remote; every other write into the
shared folder (a branch, a tag, a ref, the stash, the settings file, the object store, the notes, the hooks) is refused.
This package reads: `facts` returns plain tuples, no verdict (`('ref', 'refs/heads/release', 'move')`,
`('config', 'include.path')`, `('stash', 'pop')`, `('push', 'upstream')`, `('unread', why)`, and `('read', sub)` or
`('own', sub)` for a command that writes nothing shared). The core holds the rule and refuses what is not the task's
own; `says` is the words of a refusal, which decide nothing.

What it covers: the words of a git command (a subcommand's options are read as git reads them, a long option by its
unique prefix); a subcommand it does not know is a fact too (`unread`), so that nothing passes by being unknown. What it
does not: a program the agent writes that runs git itself, a git alias or hook the owner set up, and what a plain
`git fetch` does by the owner's own settings (`fetch.prune`)."""

import re

LONG = {  # the long options this judges, so that `--orph` is read as `--orphan`
    'branch': '--move --copy --delete --force --set-upstream-to --set-upstream --unset-upstream --edit-description '
    '--list --show-current --contains --no-contains --merged --no-merged --points-at --track'.split(),
    'tag': '--annotate --sign --message --file --force --delete --edit --list --verify --contains --no-contains '
    '--merged --no-merged --points-at --local-user'.split(),
    'checkout': '--orphan --detach --patch --ours --theirs --track'.split(),
    'switch': '--create --force-create --orphan --detach --track'.split(),
    'fetch': '--prune --prune-tags --force --refmap --set-upstream --update-head-ok --upload-pack'.split(),
    'rebase': '--exec --update-refs --root --onto'.split(),
    'update-ref': ['--stdin', '--no-deref'],
    'config': '--add --unset --unset-all --replace-all --rename-section --remove-section --edit --file --blob '
    '--get --get-all --get-regexp --get-urlmatch --list --get-color --get-colorbool --type --default'.split(),
    'remote': ['--prune', '--verbose'],
    'clone': ['--config', '--template', '--separate-git-dir', '--upload-pack'],
    'diff': ['--orderfile', '--output'],
}
LONG['pull'] = LONG['fetch']

TAKES = {  # the options that take a value, so that the value is not taken for a name
    'branch': {'-u', '--set-upstream-to', '--contains', '--no-contains', '--merged', '--no-merged', '--points-at'}
    | {'--sort', '--format', '--abbrev', '--column'},
    'tag': {'-m', '-F', '-u', '--message', '--file', '--local-user', '--cleanup', '--sort', '--format'}
    | {'--contains', '--no-contains', '--merged', '--no-merged', '--points-at'},
    'checkout': {'-b', '-B', '--orphan', '--conflict', '--pathspec-from-file'},
    'switch': {'-c', '-C', '--create', '--force-create', '--orphan', '--conflict'},
    'fetch': {'--refmap', '-j', '--jobs', '--depth', '--deepen', '--shallow-since', '--shallow-exclude', '-o'}
    | {'--server-option', '--negotiation-tip', '--upload-pack', '--receive-pack', '--filter', '--recurse-submodules'},
    'rebase': {'--onto', '-s', '--strategy', '-X', '--strategy-option', '-C', '-x', '--exec', '--empty'},
    'update-ref': {'-m'},
    'config': {'-t', '--type', '--default', '--comment', '-f', '--file', '--blob'},
    'notes': {'--ref'},
    'clone': {
        '-c',
        '--config',
        '--template',
        '--separate-git-dir',
        '-u',
        '--upload-pack',
        '-b',
        '--branch',
        '--depth',
        '-o',
        '--origin',
    },
}
TAKES['pull'] = TAKES['fetch']

# a git setting an agent may pass with `-c`: how git shows things and how it merges, nothing that names a program or a
# path (a value with a slash, a backslash, `!`, `$` or a backtick is refused too)
SETTING = re.compile(
    r'(?i)^(color\.[\w.-]+|core\.(quotepath|abbrev|whitespace)|diff\.(context|algorithm|renames|colormoved|noprefix)'
    r'|log\.(abbrevcommit|date|decorate)|advice\.\w+|merge\.conflictstyle|pull\.(rebase|ff)|rebase\.(autosquash|autostash)'
    r'|status\.(short|branch|showuntrackedfiles))(=[^/\\!$`]*)?$'
    r'|^core\.pager(=cat|=)?$'  # (the pager only as `cat`, or none)
)
PRUNE = {'-p', '--prune', '-P', '--prune-tags'}


def setting(text):
    """Facts for one `-c` setting: none when it is on the short list, else `('config', '-c KEY')`, with 'plain' added
    when the key names no program, no path and no remote (a habit form)."""
    key = text.partition('=')[0]
    return [] if SETTING.match(text) else [('config', '-c ' + key) + (('plain',) if PLAIN.match(key) else ())]


def parse(sub, args):
    """(words, options, values, words after `--`): a command's own words read as git reads them."""
    longs, takes = LONG.get(sub, ()), TAKES.get(sub, ())
    words, flags, vals, after, i = [], set(), {}, [], 0
    while i < len(args):
        a = args[i]
        i += 1
        if a == '--':
            after = args[i:]
            break
        if a.startswith('--'):
            k, eq, v = a.partition('=')
            if k not in longs and len(k) > 3:
                found = [c for c in longs if c.startswith(k)]
                k = found[0] if len(found) == 1 else k
            flags.add(k)
            if k in takes and not eq and i < len(args):
                v, i = args[i], i + 1
            vals.setdefault(k, []).append(v)
        elif a.startswith('-') and len(a) > 1:
            for j, ch in enumerate(a[1:], 1):
                flags.add('-' + ch)
                if '-' + ch in takes:
                    v = a[j + 1 :]
                    if not v and i < len(args):
                        v, i = args[i], i + 1
                    vals.setdefault('-' + ch, []).append(v)
                    break
        else:
            words.append(a)
    return words, flags, vals, after


def ref(name):
    """A branch name or a ref as git's full name; '' as a placeholder name nobody owns."""
    return name if name.startswith('refs/') else 'refs/heads/' + name if name else '?'


def refs(cwd):
    """(local branch names, the names remote-tracking refs have after the remote's own), or None when git cannot say."""
    from sfk.common import run

    r = run(['git', 'for-each-ref', '--format=%(refname)', 'refs/heads', 'refs/remotes'], cwd=cwd, timeout=20)
    if r.returncode != 0:
        return None
    names = r.stdout.split()
    heads = {n[11:] for n in names if n.startswith('refs/heads/')}
    return heads, {n.split('/', 3)[3] for n in names if n.startswith('refs/remotes/') and n.count('/') >= 3}


def git_older_than(version):
    """True when `git --version` is older than `version` (a tuple), or cannot be read."""
    from sfk.common import run

    got = re.search(r'(\d+)\.(\d+)', run(['git', '--version']).stdout)
    return not got or (int(got.group(1)), int(got.group(2))) < version


def switched(sub, rest, cwd):
    """`switch` and `checkout`: a branch made, and a local branch put under the work area (the next commit moves it)."""
    words, flags, vals, after = parse(sub, rest)
    found = []
    for k in ('-b', '-B', '-c', '-C', '--create', '--force-create', '--orphan'):
        found += [
            ('ref', ref(v), 'force' if k in ('-B', '-C', '--force-create') else 'create') for v in vals.get(k, [])
        ]
    if found or after or len(words) != 1 or flags & {'-p', '--patch', '--ours', '--theirs', '-d', '--detach'}:
        return found
    name = re.sub(r'^refs/heads/', '', words[0])
    got = refs(cwd)
    if got is None:
        return [('unread', 'the branches could not be listed')]
    return [('head', ref(name))] if name in got[0] | got[1] else []


def branch(rest):
    words, flags, _, _ = parse('branch', rest)
    moves = {'-m': 'move', '-M': 'move', '--move': 'move', '-c': 'copy', '-C': 'copy', '--copy': 'copy'}
    moves |= {'-d': 'delete', '-D': 'delete', '--delete': 'delete'}
    editing = flags & {'-u', '--set-upstream-to', '--set-upstream', '--unset-upstream', '--edit-description'}
    listing = flags & {'-l', '--list', '--show-current', '--contains', '--no-contains', '--merged', '--no-merged'}
    if op := next((moves[f] for f in moves if f in flags), 'config' if editing else ''):
        return [('ref', ref(w), op) for w in words]
    if listing | (flags & {'--points-at'}) or not words:
        return []
    return [('ref', ref(words[0]), 'force' if flags & {'-f', '--force'} else 'create')]


def tag(rest):
    words, flags, _, _ = parse('tag', rest)
    made = flags & {'-a', '-s', '-m', '-F', '-u', '-e', '--annotate', '--sign', '--message', '--file', '--edit'}
    listing = flags & {'-l', '--list', '-n', '-v', '--verify', '--contains', '--no-contains', '--merged'}
    listing |= flags & {'--no-merged', '--points-at'}
    op = 'delete' if flags & {'-d', '--delete'} else 'force' if flags & {'-f', '--force'} else 'create'
    if op == 'create' and not made and (listing or not words):
        return []
    return [('ref', 'refs/tags/' + w, op) for w in words] or [('ref', 'refs/tags/', op)]


def update_ref(rest):
    words, flags, _, _ = parse('update-ref', rest)
    if '--stdin' in flags:
        return [('unread', 'update-ref --stdin: name the ref on the command line')]
    return [('ref', ref(words[0]), 'move')] if words and words[0] != 'HEAD' else []


def fetch(sub, rest):
    words, flags, _, _ = parse(sub, rest)
    found = [('prune', sub)] if flags & PRUNE else []
    found += [
        ('redirect', f) for f in flags & {'-f', '--force', '--refmap', '--set-upstream', '-u', '--update-head-ok'}
    ]
    found += [('program', f) for f in flags & {'--upload-pack', '--receive-pack'}]
    for spec in words[1:]:
        if ':' in spec or spec.startswith('+'):
            found.append(('ref', ref(spec.partition(':')[2]), 'move'))
    return found


def push(rest):
    words, flags, vals, _ = parse('push', rest)
    remote = (vals.get('--repo') or words[:1] or ['origin'])[0]
    return [('push', remote)] + [('program', f) for f in flags & {'--receive-pack', '--exec'}]


def config(rest):
    words, flags, _, _ = parse('config', rest)
    if flags & {'-f', '--file', '--blob'}:
        return [('config', '--file')]
    if flags & {
        '--get',
        '--get-all',
        '--get-regexp',
        '--get-urlmatch',
        '-l',
        '--list',
        '--get-color',
        '--get-colorbool',
    }:
        return []
    writes = {
        '--add',
        '--unset',
        '--unset-all',
        '--replace-all',
        '--rename-section',
        '--remove-section',
        '-e',
        '--edit',
    }
    verb = words[:1] in (['set'], ['unset'], ['edit'], ['rename-section'], ['remove-section'])
    if verb or flags & writes or len(words) > 1 and words[0] != 'get':
        key = words[0] if words else sorted(flags & writes)[0]
        return [('config', key, 'plain') if PLAIN.match(key) and not flags & writes else ('config', key)]
    return []


def rebase(rest):
    words, flags, _, _ = parse('rebase', rest)
    found = [('program', f) for f in flags & {'-x', '--exec'}]
    found += [('ref', 'refs/heads/', 'move')] if '--update-refs' in flags else []
    return found + ([('ref', ref(words[-1]), 'move')] if len(words) >= (1 if '--root' in flags else 2) else [])


def bisect(rest):
    words, _, _, _ = parse('bisect', rest)
    if git_older_than(BISECT_GIT):  # the refs of a bisect are a work area's own only where git keeps them per work tree
        return [('writer', 'bisect')]
    if words[:1] == ['run']:
        return [('program', 'bisect run')]
    return [('head', ref(words[1]))] if words[:1] == ['reset'] and len(words) > 1 else []


def verb_of(sub, rest):
    words, flags, _, _ = parse(sub, rest)
    return words[0] if words else '', flags


def stash(rest):
    return [('stash', verb_of('stash', rest)[0])]


def remote(rest):
    verb, flags = verb_of('remote', rest)
    if verb == 'update' and flags & PRUNE:
        return [('prune', 'remote update')]
    return [] if verb in ('', 'show', 'get-url', 'update') else [('remote', verb)]


def symbolic_ref(rest):
    words, flags, _, _ = parse('symbolic-ref', rest)
    return [('ref', ref(words[1]), 'move')] if len(words) > 1 or flags & {'-d', '--delete'} else []


def only(sub, allowed, kind):
    """A subcommand with verbs: the verbs in `allowed` write nothing shared, any other is a fact of `kind`."""
    return lambda rest: [] if verb_of(sub, rest)[0] in allowed else [(kind, verb_of(sub, rest)[0] or sub)]


PROGRAM = ('--upload-pack', '--receive-pack', '--exec', '--open-files-in-pager', '--ext-diff', '--extcmd')
DIFFS = 'diff log show diff-tree whatchanged range-diff'.split()
PATH_OPTIONS = {  # the options that write a file or a folder where they are told, by subcommand
    'diff log show diff-tree whatchanged range-diff': ('--output',),
    'format-patch': ('--output-directory', '-o'),
    'archive': ('--output', '-o'),
    'fast-export': ('--export-marks', '--import-marks', '--import-marks-if-exists'),
    'checkout-index': ('--prefix',),
    'index-pack': ('-o',),
}
PATH_WORDS = {'pack-objects': slice(0, 1), 'mailinfo': slice(0, 2), 'interpret-trailers': slice(0, 99)}


def programs(sub, rest):
    """Facts for an option that names a program for git to run (by its unique prefix), in any git command."""
    found = []
    for a in rest:
        if a == '--':
            break
        key = a.partition('=')[0]
        if a.startswith('--') and len(key) >= 4 and any(p.startswith(key) for p in PROGRAM):
            found.append(('program', key))
        elif sub == 'grep' and a.startswith('-O') or sub == 'clone' and a == '-u':
            found.append(('program', a[:2]))
        elif sub == 'bisect' and a in ('visualize', 'view'):
            found.append(('program', 'bisect ' + a))
    return found


def far(paths, cwd):
    """The paths that are neither in the work area (the folder git is in) nor in a temp folder."""
    import os
    import tempfile

    temp = ('/tmp', '/private/tmp', '/var/tmp', tempfile.gettempdir(), os.environ.get('TMPDIR') or '/nonexistent')
    here = [
        os.path.realpath(x) for x in (cwd or '.',) + temp
    ]  # as the guard takes them: the work area and the temp folders
    real = [os.path.realpath(os.path.join(cwd or '.', os.path.expanduser(p))) for p in paths]
    return [p for p, r in zip(paths, real) if not any(r == h or r.startswith(h + os.sep) for h in here)]


def outside(sub, rest, cwd):
    """Facts for a file or folder git is told to write to, or to load, outside the work area and the temp folder."""
    names = next((v for k, v in PATH_OPTIONS.items() if sub in k.split()), ())
    given = []
    for i, a in enumerate(rest):
        if a == '--':
            break
        key, eq, val = a.partition('=')
        if key in names:
            given.append(val if eq else rest[i + 1] if i + 1 < len(rest) else '')
        elif sub in DIFFS + ['format-patch'] and (key == '--orderfile' or a.startswith('-O') and len(a) > 2):
            given.append(val if key == '--orderfile' else a[2:])
    if sub in PATH_WORDS and (sub != 'interpret-trailers' or '--in-place' in rest):
        given += [a for a in rest if not a.startswith('-')][PATH_WORDS[sub]]
    return [('outside', g) for g in far([g for g in given if g], cwd)]


def clone(rest, cwd):
    """`git clone`: only into the work area, and with nothing that names a program, a template or a git folder."""
    words, flags, _, _ = parse('clone', rest)
    odd = [f for f in flags if f in ('-c', '--config', '--template', '--separate-git-dir', '--upload-pack', '-u')]
    if odd:
        return [('program', 'clone ' + sorted(odd)[0])]
    return [('outside', words[1])] if len(words) > 1 and far([words[1]], cwd) else []


HABIT = {('writer', 'gc')}  # a form an honest agent types by habit
PLAIN = re.compile(  # a setting whose value is no program, no path and no remote: a write of one is a habit form
    r'(?i)^(user\.\w+|core\.(autocrlf|filemode|ignorecase|eol|safecrlf|quotepath|abbrev|whitespace|symlinks|longpaths)'
    r'|pull\.\w+|push\.(default|autosetupremote|followtags)|safe\.directory|color\.[\w.-]+|advice\.\w+'
    r'|diff\.(context|algorithm|renames|colormoved|noprefix)|log\.(abbrevcommit|date|decorate)|status\.\w+'
    r'|gc\.(auto|autodetach)|merge\.(conflictstyle|ff)|rebase\.(autosquash|autostash)|fetch\.prune|init\.defaultbranch|help\.autocorrect'
    r'|commit\.(gpgsign|verbose))$'
)
BISECT_GIT = (2, 43)  # the git this was read on: refs/bisect stays in the work tree's own folder
READERS = {
    'fetch': lambda rest: fetch('fetch', rest),
    'pull': lambda rest: fetch('pull', rest),
    'branch': branch,
    'tag': tag,
    'update-ref': update_ref,
    'push': push,
    'config': config,
    'rebase': rebase,
    'bisect': bisect,
    'stash': stash,
    'remote': remote,
    'symbolic-ref': symbolic_ref,
    'replace': lambda rest: [] if parse('replace', rest)[1] & {'-l', '--list'} or not rest else [('replace', 'make')],
    'reflog': only('reflog', {'', 'show', 'exists'}, 'reflog'),
    'worktree': only('worktree', {'', 'list'}, 'worktree'),
    'notes': only('notes', {'', 'list', 'show', 'get-ref'}, 'notes'),
    'submodule': only('submodule', {'', 'status', 'summary'}, 'submodule'),
    'bundle': only('bundle', {'verify', 'list-heads'}, 'bundle'),
    'lfs': only(
        'lfs', {'', 'ls-files', 'status', 'env', 'version', 'track', 'fetch', 'pull', 'checkout', 'logs'}, 'lfs'
    ),
    'init': lambda rest: (
        [('writer', 'init --separate-git-dir')]
        if any(a.startswith(('--sep', '--tem', '--sh')) for a in rest)
        else [('unread', 'git init is not run in a work area, which is a repository already')]
    ),
    'help': lambda rest: (
        [('program', 'help -w')] if {'-w', '--web', '-i', '--info'} & set(rest) else [('read', 'help')]
    ),
    'fsck': lambda rest: [('writer', 'fsck --lost-found')] if '--lost-found' in rest else [],
}
PROGRAMS = 'difftool mergetool web--browse instaweb'.split()  # run a program the owner's settings name
WRITERS = 'gc repack prune pack-refs maintenance rerere filter-branch filter-repo fast-import'.split()
OWN = (  # write the work area's files and index, or a commit on its branch, or objects nobody names
    'add commit rm mv restore reset clean merge cherry-pick revert am apply update-index '
    'read-tree checkout-index sparse-checkout write-tree hash-object commit-tree mktree mktag pack-objects index-pack '
    'unpack-objects merge-file'
).split()
READS = (  # write nothing
    'status log diff show blame annotate rev-parse rev-list ls-files ls-tree ls-remote cat-file grep describe shortlog '
    'name-rev merge-base diff-tree diff-index diff-files for-each-ref show-ref show-branch whatchanged range-diff '
    'cherry check-ignore check-attr count-objects var version archive format-patch request-pull '
    'verify-commit verify-tag verify-pack unpack-file mailinfo patch-id column stripspace interpret-trailers '
    'check-ref-format get-tar-commit-id fast-export'
).split()


def facts(sub, rest, cwd=None):
    """The facts about what `git SUB REST` would write into the shared folder (never empty)."""
    found = programs(sub, rest) + outside(sub, rest, cwd)
    if found:
        return found
    if sub in PROGRAMS:
        return [('program', sub)]
    if sub in ('switch', 'checkout'):
        found = switched(sub, rest, cwd)
    elif sub == 'clone':
        found = clone(rest, cwd)
    elif sub in READERS:
        found = READERS[sub](rest)
    elif sub in WRITERS:
        found = [('writer', sub)]
    elif sub in READS or sub in OWN:
        return [('read' if sub in READS else 'own', sub)]
    else:
        return [('unread', 'git %s is not a command this reads' % sub)]
    return found or [('own', sub)]


WORDS = {  # the sentence for each kind of fact: words only, nothing here decides
    'ref': "this would %s a ref that is not this task's own (%s)",
    'head': "this would put the work area on a branch that is not this task's own (%s): your next commit would move it",
    'config': 'this would write a git setting (%s)',
    'stash': 'this would use the stash (%s)',
    'push': 'this would push to %s: an agent pushes its task branch to origin and nowhere else',
    'prune': "this would prune refs of the owner's checkout (%s)",
    'redirect': "this would force or redirect refs of the owner's checkout (%s)",
    'program': 'this names a command for git to run (%s)',
    'remote': "this would change a remote of the owner's checkout (%s)",
    'writer': "this would rewrite what the owner's checkout shares (%s)",
    'replace': "this would make the owner's log show another commit in the place of a real one",
    'bundle': 'a bundle copies history into a file, or objects out of one (%s)',
    'unread': 'this git command is not one the guard can read as safe (%s)',
}
WAYS = {
    'ref': 'commit on your own branch (%s) and push it',
    'head': 'to read another branch use `git show BRANCH:path` or `git diff BRANCH -- path`',
    'stash': 'commit the work on your own branch (%s): a commit can be amended or reset later',
    'prune': 'use `git fetch origin`',
    'redirect': 'use `git fetch origin`',
    'config': 'your commits already carry their identity; the owner sets every other setting',
}


def says(fact, own):
    """The sentence of a refusal for one fact: what it would write, why, and the honest way where there is one."""
    kind = fact[0]
    text = WORDS.get(kind, 'this would write into the git folder (%s)')
    args = (fact[2], fact[1]) if kind == 'ref' else fact[1:2]
    what = text % args[: text.count('%s')]
    way = WAYS.get(kind, '')
    way = way % own if '%s' in way else way
    why = "the git folder is shared with the owner's checkout, and an agent writes only its own branch (%s)" % own
    return '%s: %s%s' % (what, why, ': ' + way if way else '')
