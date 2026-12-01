"""freshstart.runners: which scripts of which packages a package runner (`npm`, `pnpm`, `yarn`, `bun`) or a monorepo's
task runner (`turbo`, `nx`, `lerna`) runs, as the keys of the names the look made (`run:<script>` for the name alone,
`runin:<folder>:<script>` for the script of one package). The reading skips the options that take a value, reads the
workspace forms, and follows what the runner itself runs: the `pre` and `post` hooks of a script, and the lifecycle
scripts of an install, a pack or a version. A workspace it cannot find, a pattern, or an option it does not know that
may take a value is tried against every package and then the script's name alone: never let through for not being
found."""

import os
import time
from collections import namedtuple

RUNNERS = ('npm', 'yarn', 'pnpm', 'bun')
MONOREPO = ('turbo', 'nx', 'lerna')
Run = namedtuple('Run', 'script pick every loose ran ignore rest')
VALUED = {  # the options of each runner that take the next word as their value
    'npm': {'-w', '--workspace', '--prefix', '--loglevel', '--registry', '--userconfig', '--cache', '--otp'},
    'pnpm': {'-F', '--filter', '--filter-prod', '-C', '--dir', '--loglevel', '--reporter', '--workspace-concurrency'},
    'yarn': {'--cwd', '--cache-folder', '--modules-folder', '--registry', '--mutex', '--network-timeout'},
    'bun': {'--cwd', '--filter', '-c', '--config', '--env-file', '--port', '--shell'},
    'turbo': {'--filter', '-F', '--cwd', '--concurrency', '--output-logs', '--env-mode', '--summarize', '--graph'},
    'nx': {
        '-p',
        '--projects',
        '--exclude',
        '-c',
        '--configuration',
        '--parallel',
        '--base',
        '--head',
        '--output-style',
    },
    'lerna': {'--scope', '--ignore', '--since', '--concurrency', '--stream'},
}
FLAGS = {  # options that take no value; any other option without `=` may take the next word, which is then ambiguous
    '-r', '--recursive', '-ws', '--workspaces', '--include-workspace-root', '--workspace-root', '-w', '--if-present',
    '--silent', '-s', '--stream', '--parallel', '--no-bail', '--no-sort', '--aggregate-output', '--color', '--verbose',
    '-v', '-q', '--quiet', '--offline', '--frozen-lockfile', '--fail-if-no-match', '-A', '--all', '-t', '-p', '-R',
    '--ignore-scripts', '--no-color', '--force', '--dry-run', '-P', '-D', '-E', '-O', '--save-dev', '--save-exact',
}  # fmt: skip
PICK = {  # an option that names a workspace, by its name or by its folder
    '-w': 'name', '--workspace': 'name', '-F': 'name', '--filter': 'name', '--filter-prod': 'name',
    '-C': 'dir', '--dir': 'dir', '--cwd': 'dir', '--prefix': 'dir',
    '--scope': 'name', '-p': 'name', '--projects': 'name',
}  # fmt: skip
INSTALL = ('preinstall', 'install', 'postinstall', 'prepublish', 'preprepare', 'prepare', 'postprepare')
INSTALLS = (
    'install', 'i', 'in', 'add', 'ci', 'install-test', 'it', 'install-ci-test', 'cit', 'update', 'up', 'upgrade',
    'rebuild', 'rb', 'remove', 'rm', 'uninstall', 'unlink', 'un', 'r', 'bootstrap',
)  # fmt: skip
LIFE = {  # what a command runs of a package, besides a script of its own name (npm's own docs and source: lifecycle
    **dict.fromkeys(INSTALLS, INSTALL),  # scripts; yarn, pnpm and bun are taken to run the same)
    'pack': ('prepack', 'prepare', 'postpack'),
    'version': ('preversion', 'version', 'postversion'),
    'publish': ('prepublishOnly', 'prepack', 'prepare', 'postpack', 'publish', 'postpublish'),
}
DEP = ('predependencies', 'dependencies', 'postdependencies')
NPM_LIFE = {  # npm (its docs and source, `lib/commands` and arborist): these run the root's `dependencies` scripts only
    **dict.fromkeys(('uninstall', 'remove', 'rm', 'un', 'r', 'unlink', 'prune', 'dedupe', 'ddp', 'audit'), DEP),
    'link': ('preprepare', 'prepare', 'postprepare') + DEP, 'ln': ('preprepare', 'prepare', 'postprepare') + DEP,
    'restart': ('prerestart', 'restart', 'postrestart', 'prestop', 'stop', 'poststop', 'prestart', 'start',
                'poststart'),
}  # fmt: skip
NPM_ARGS = (
    'install',
    'i',
    'in',
    'add',
    'update',
    'up',
    'upgrade',
)  # with a package named, npm runs `dependencies` only
BUN_OWN = ('test', 'build', 'x', 'repl', 'init', 'create', 'outdated', 'pm', 'patch')  # bun's own: no package script
ALIAS = {'t': 'test', 'tst': 'test'}
LIMIT, SECONDS = 5000, 5.0  # the pairs of a run that are followed, and the seconds it may take
TURBO_OTHER = ('prune', 'login', 'logout', 'link', 'unlink', 'daemon', 'info', 'bin', 'telemetry', 'ls', 'query')
NX_OTHER = {
    'run',
    'run-many',
    'affected',
    'graph',
    'show',
    'reset',
    'report',
    'list',
    'init',
    'generate',
    'g',
    'format',
    'format:check',
    'format:write',
}


def parse(prog, words):
    """`Run`: the script a package runner is asked to run (None when it names none), the workspaces it names as (`name`
    or `dir`, value), whether it asks for every workspace, the words that may be the script when an option it
    does not know takes a value, whether the word was `run` (else it may be an install-like command), and
    whether it was told to leave the lifecycle scripts off."""
    pos, pick, every, loose, ignore, i = [], [], False, [], False, 0
    while i < len(words):
        w = words[i]
        i += 1
        if w == '--':
            break
        if not w.startswith('-'):
            pos.append(w)
            continue
        opt, eq, val = w.partition('=')
        ignore = ignore or (opt == '--ignore-scripts' and val.lower() not in ('false', '0'))
        if opt in VALUED.get(prog, ()) and not eq and i < len(words):
            val, i = words[i], i + 1
        elif opt not in FLAGS and not eq and opt not in PICK and i < len(words) and not words[i].startswith('-'):
            loose.append(words[i])  # an option we do not know, and a word that may be its value or the script
        if opt in PICK and val and (opt != '-w' or prog == 'npm') and (opt != '-p' or prog == 'nx'):
            pick.append((PICK[opt], val))
        elif opt in ('-w', '--workspace-root') and prog == 'pnpm':
            pick.append(('root', ''))  # pnpm's own: the root package
        every = every or opt in ('-r', '--recursive', '-ws', '--workspaces', '--all', '-A')
    if prog == 'yarn' and pos[:1] == ['workspace'] and len(pos) > 1:
        pick.append(('name', pos[1]))
        pos = pos[2:]
    elif prog == 'yarn' and pos[:1] == ['workspaces']:
        every, pos = True, [p for p in pos[1:] if p != 'foreach']
    elif prog == 'pnpm' and pos[:1] in (['recursive'], ['multi'], ['m']):
        every, pos = True, pos[1:]
    ran = pos[:1] and pos[0] in ('run', 'run-script', 'rum', 'urn')
    pos = pos[1:] if ran else pos
    return Run(
        pos[0] if pos else None, pick, every, list(dict.fromkeys(loose + pos * bool(loose))), bool(ran), ignore, pos[1:]
    )


def monorepo(prog, words):
    """(the tasks a monorepo's task runner is asked for, the workspaces it names, whether it asks for all of them,
    whether the tasks are the lifecycle scripts of an install: `lerna bootstrap`)."""
    run = parse(prog, words)
    pos, tasks, pick, i = [], [], list(run.pick), 0
    while i < len(words) and words[i] != '--':
        w = words[i]
        i += 1
        opt, eq, val = w.partition('=')
        if opt in ('-t', '--target', '--targets'):
            vals = [val] if eq else []
            while not eq and i < len(words) and not words[i].startswith('-'):
                vals.append(words[i])
                i += 1
            tasks += [t for v in vals for t in v.split(',') if t]
        elif not w.startswith('-') or w == '-':
            pos.append(w)
        elif opt in VALUED[prog] and not eq:
            i += 1
    if prog == 'nx' and pos[:1] == ['run'] and len(pos) > 1:
        proj, _, task = pos[1].partition(':')
        return [task.partition(':')[0]], pick + [('name', proj)], False, False
    if prog == 'nx' and pos[:1] and pos[0] not in NX_OTHER:
        return [pos[0]] + tasks, pick + [('name', p) for p in pos[1:2]], not pick and len(pos) < 2, False
    if pos[:1] == ['run']:
        pos = pos[1:]
    if (prog == 'nx' and not tasks) or (prog == 'turbo' and pos[:1] and pos[0] in TURBO_OTHER):
        return [], pick, not pick, False  # (it starts no task: `nx graph`, `nx show`, `turbo prune`)
    if prog == 'lerna' and pos[:1] == ['bootstrap']:
        return ([] if run.ignore else list(INSTALL)), pick, not pick, True
    return (tasks or (pos[:1] if prog == 'lerna' else pos)), pick, not pick, False


def folders_of(names):
    """The folders (from the project's root) of the package files with scripts that the look read."""
    return sorted({x.partition('\t')[2] for x in names if x.startswith('pkg:')})


def workspace(kind, value, names, cwd, base):
    """The folders of the workspace a runner names, from the package files the look read; [] when it cannot say which
    (a pattern, a name or folder no package file holds)."""
    folders = set(folders_of(names))
    if kind == 'root':
        return ['']
    if kind == 'name' and (value[:2] in ('./', '..') or value.startswith('/')):
        kind = 'dir'  # pnpm takes a folder for a filter too
    if kind == 'name':
        if any(c in value for c in '*?[]{}!') or '...' in value:
            return []
        found = sorted(x.partition('\t')[2] for x in names if x.startswith('pkg:%s\t' % value.lower()))
        if found:
            return found
        kind = 'dir'  # npm takes a folder for a workspace too
    if kind == 'dir':
        for start in (cwd, base):
            rel = os.path.relpath(os.path.realpath(os.path.join(start, value)), os.path.realpath(base)).replace(
                os.sep, '/'
            )
            rel = '' if rel == '.' else rel
            if rel in folders and not rel.startswith('..'):
                return [rel]
    return []


def here(folders, cwd, base):
    """The folder (from the root) of the nearest package file at or above `cwd`, inside `base`; None if none."""
    rel = os.path.relpath(os.path.realpath(cwd), os.path.realpath(base)).replace(os.sep, '/')
    while not rel.startswith('..'):
        rel = '' if rel == '.' else rel
        if rel in folders:
            return rel
        if not rel:
            break
        rel = rel.rpartition('/')[0]
    return None


def place(scripts, where, folders, hooks=True):
    """The keys of each script (and its `pre` and `post`, unless they are listed) in one package, or, where it is None,
    in every package and then by the name alone."""
    out = []
    for script in scripts:
        for s in (script, 'pre' + script, 'post' + script) if hooks else (script,):
            out += (
                ['runin:%s:%s' % (f, s) for f in folders] + ['run:' + s]
                if where is None
                else ['runin:%s:%s' % (where, s)]
            )
    return out


def _uses(names):
    """({folder: the names the package uses}, {name: the folders of the packages of that name}, {folder: its names}):
    from the `uses` and `pkg` lines; two packages of one name are both its packages."""
    used, home, called = {}, {}, {}
    for x in names:
        if x.startswith('uses:') and x.count('\t') == 2:
            name, folder, uses = x[5:].split('\t')
            used[folder] = uses.split()
            home.setdefault(name, set()).add(folder)
            called.setdefault(folder, set()).add(name)
        elif x.startswith('pkg:') and x.count('\t') == 1:
            name, folder = x[4:].split('\t')
            home.setdefault(name, set()).add(folder)
            called.setdefault(folder, set()).add(name)
    return used, home, called


def _folders(used, home):
    """The folders of the package a `uses` entry names: by its name, or the folder a path points at."""
    return [used[5:]] if used.startswith('path:') else sorted(home.get(used, ()))


def reach(folders, names, limit=LIMIT):
    """The folders of the packages and, in turn, of the ones they use; None when what one of them uses is unknown."""
    used, home, _ = _uses(names)
    seen, todo = set(), list(folders)
    while todo:
        folder = todo.pop()
        if folder in seen:
            continue
        if folder not in used or len(seen) >= limit:
            return None
        seen.add(folder)
        todo += [f for d in used[folder] for f in _folders(d, home)]
    return sorted(seen)


def follow(pairs, names, tool, limit=LIMIT, seconds=SECONDS):
    """(the (folder, task) pairs with the tasks they depend on added, whether the whole graph was followed): by the
    graph lines of `tool` only, and only what the run reaches (its pairs are counted, not the workspace's). A folder of
    None is every package. `^task` is the task in the packages the package uses (as its own file says, as far as it
    was read), and in every package where that is not known."""
    rows, end = {}, time.monotonic() + seconds
    for x in names:
        if x.startswith('after:') and x.count('\t') == 3:
            kind, where, task, spec = x[6:].split('\t')
            if kind == tool:
                rows.setdefault(task.lower(), []).append((where, spec))
    used, home, called = _uses(names)
    seen, todo = set(), list(pairs)
    while todo:
        folder, task = todo.pop()
        if (folder, task) in seen:
            continue
        if len(seen) >= limit or time.monotonic() > end:
            return list(seen), False
        seen.add((folder, task))
        mine = {'#' + n for n in called.get(folder, ())}
        for where, spec in rows.get(task.lower(), ()):
            if not (folder is None or where in ('*', folder) or where in mine):
                continue
            if spec.startswith('^'):
                if folder in used:
                    todo += [(f, spec[1:]) for d in used[folder] for f in _folders(d, home)]
                else:
                    todo.append((None, spec[1:]))
            elif '#' in spec:
                pkg, _, t2 = spec.partition('#')
                found = [''] if pkg == '//' else sorted(home.get(pkg.lower(), ()))
                todo += [(f, t2) for f in found] or [(None, t2)]
            elif spec and not spec.startswith('$'):
                todo.append((folder, spec))
    return list(seen), True


def keys(prog, words, cwd, base, names):
    """The keys of what a package runner or a monorepo's task runner runs (`words`: its arguments)."""
    folders = folders_of(names)
    life, hooks = False, True
    if prog in MONOREPO:
        scripts, pick, every, life = monorepo(prog, words)
        out = []
    else:
        run = parse(prog, words)
        out = ['run:' + w for w in run.loose]
        script, pick, every = run.script, run.pick, run.every
        if script is None and prog == 'yarn' and not run.loose:
            script, life = 'install', True  # a bare `yarn` installs
        if script is None or (prog == 'bun' and script in BUN_OWN and not run.ran):
            return out  # (bun's own commands run no package script)
        script = ALIAS.get(script, script) if prog == 'npm' else script
        life = life or (not run.ran and script in LIFE)
        scripts = list(LIFE[script]) if life else [script]
        if prog == 'npm' and not run.ran and script in NPM_LIFE:
            life, scripts = True, list(NPM_LIFE[script])
        elif prog == 'npm' and life and script in NPM_ARGS and run.rest:
            scripts = list(DEP)
        if life and run.ignore:
            return out  # told to leave the lifecycle scripts off
        hooks = not (life or run.ignore)  # (a flag that turns the lifecycle scripts off turns the hooks off)
    wheres = []
    for kind, value in pick:
        if kind == 'name' and value.endswith('...') and prog != 'npm':
            start = workspace(kind, value[:-3].rstrip('^'), names, cwd, base)  # the package and what it uses
            found = (reach(start, names) if start else None) or []
        else:
            found = workspace(kind, value, names, cwd, base)
        wheres += found or [None]
    if not wheres:
        if every:
            wheres = [None]
        else:
            nearest = here(folders, cwd, base)
            wheres = [None if (nearest is None or (life and nearest == '')) else nearest]
    pairs = [(w, s) for w in dict.fromkeys(wheres) for s in scripts]
    if pairs and prog in MONOREPO and not life:
        tool = 'turbo' if prog == 'turbo' else 'nx'  # (lerna runs by nx's graph)
        pairs, whole = follow(pairs, names, tool)
        if (not whole or 'graph:unread:' + tool in names) and any(n.startswith(('run:', 'runin:')) for n in names):
            return ['graph:unread']  # what the run would start is not known, and a package has a script that deploys
    for w, s in pairs:
        out += place([s], w, folders, hooks=hooks)
    return list(dict.fromkeys(out))


def installs(prog, words):
    """Whether a package runner's command runs lifecycle scripts (an install, a pack, a version) and was not told not
    to."""
    run = parse(prog, words)
    word = run.script or ('install' if prog == 'yarn' else '')
    return (word in LIFE or (prog == 'npm' and word in NPM_LIFE)) and not run.ran and not run.ignore


def exec_folders(raw, cwd, base, names):
    """The folders the command of `npm exec -w x -- command` runs in (a workspace of the runner), or []."""
    prog = os.path.basename(raw[0]).lower() if raw else ''
    if prog not in RUNNERS or 'exec' not in raw[1:4]:
        return []
    out = []
    for kind, value in parse(prog, raw[1:]).pick:
        out += [os.path.join(base, f) for f in workspace(kind, value, names, cwd, base)]
    return out


def cd_target(args):
    """The folder `cd` is asked to go to: its own options (`-P`, `-L`, `--`) are no folder."""
    words = [a for a in args if a == '-' or not a.startswith('-')]
    return words[0] if words else (args[0] if args else '')
