"""freshstart.runsigns: the scripts, make targets, just recipes, tasks and package scripts of a project that hold a
deploy verb, found by a look at its make files, justfile, Taskfile, package files and scripts (a chain is followed: one
that only runs another that holds a verb is named too), and the reading of a command that runs one of them. The
launcher passes the names to the agent's guard (`sfk.hook`), which refuses a command that runs a listed name and says
so.

A name is `make:<target>`, `just:<recipe>`, `task:<task>`, `run:<package script>` or `file:<path from the project>`.

What it covers: `make deploy`, `npm|yarn|pnpm run deploy`, `just deploy`, `./release.sh`, `sh release.sh`, `python
deploy.py`, a package runner told which workspace to run in (`pnpm --filter x run ship`, `yarn workspace x ship`, `npm
run -w x ship`, `-C`, `--cwd`, `--prefix`: judged by that workspace's own scripts, or by the script's name when the
workspace cannot be found), behind `sh -c`, `env` and the like (the guard unwraps them), for what the look found to
hold a verb (a script's lines, a recipe, a package script, a file whose own name holds the verb); a file the run
itself made or changed, run by any of those forms, by `make -f`, or through `xargs` or `find -exec`; a file in a
folder git ignores, other than the dependency folders as they were when the run began (or any, once the run changed an
ignore file); a shell fed its script on its input, one given a command by substitution, and a command or file named by
a variable. What it does not: a script whose verb the look did not find (it runs), a program the agent writes that
starts another (`python3 -c`, `perl -e`, `awk system`, `script -c`, a container run), and a name the project builds at
run time."""

import fnmatch
import glob
import hashlib
import json
import os
import re
import shlex
import stat
import time
from pathlib import Path

from agentguard import codeok
from hostos import textio

from . import runners, taskfiles

SKIP = set('.git node_modules .factory vendor .venv venv __pycache__ dist build tests test docs'.split())
SCRIPTS = ('.sh', '.bash', '.py', '.js', '.mjs', '.rb')
PROGRAM_EXT = ('.ts', '.mts', '.cts', '.cjs', '.pl', '.php')  # a program file read as it is run (not in the look)
INTERPRETERS = tuple(
    (
        'sh bash zsh dash ksh mksh ash fish csh tcsh '
        'python python3 node nodejs ruby perl php tsx ts-node deno bun source .'
    ).split()
)
RUNNERS = runners.RUNNERS
OWN = (
    "an agent does not run a file under the project's .factory folder (%s): it is the factory's own, or an older "
    "install's or process's"
)
OUTSIDE = "an agent runs only files of its own work area, not those of the project's checkout above it (%s)"
WROTE = "an agent does not run a script it wrote or changed in this task: the project's checks run it after review"
SAY = (
    "`%s` runs something the project's own files show to hold a deploy verb; it is on the list of commands an "
    "agent does not run (the setting agent_deny holds the project's own additions)"
)
BECAUSE = (
    'because\t'  # `because<tab>name<tab>origin<tab>word`: why a name is on the list (what holds the verb, and which)
)
LISTED = 'listed\t'  # `listed<tab>name<tab>word`: a listed file that holds a release word (an agent may run it)
KIND = {
    'runin:': 'the package script ',
    'make:': 'the make target ',
    'just:': 'the just recipe ',
    'task:': 'the task ',
    'run:': 'the package script ',
}
SAY_WHY = (
    '`%s` is refused because %s holds a release command (`%s`). It is one of the commands an agent does not run (the '
    "setting agent_deny holds the project's own additions)"
)
ALLOWED = '%s is listed in deploy_files_ok and holds a release command (`%s`): an agent may run it by name'
HIDDEN_SAY = (
    "`%s` runs %s, a file of an old way of working that is hidden from agents: the project's own checks run it in the "
    "full copy, after review, so it is not run in an agent's work area"
)
GRAPH_SAY = (
    '`%s` starts the tasks that its task graph names, and the file that holds the graph (turbo.json, nx.json or a '
    'project.json) was not read in full, while a package has a script that releases: what the run would start is not '
    'judged, so it is not run. Run the package script by name'
)
WAY_SCRIPTS = '. To go on with the lifecycle scripts off, add `--ignore-scripts`'
WAY_OUT = '. If that file only tests, the owner can list it in the settings (deploy_files_ok)'
MAKE_TARGET = re.compile(r'^([\w./-]+)\s*:(?!=)')
HEADS = {  # where a recipe starts, in each file that holds recipes (its name is the first group)
    'make:': MAKE_TARGET,
    'just:': re.compile(r'^([\w-]+)[^:\n]*:(?!=)'),
    'task:': re.compile(r'^  ([\w:-]+):\s*$'),
}
CALL = re.compile(
    r'\bmake\s+(?:-\w+\s+)*([\w-]+)|\bjust\s+([\w-]+)|\btask\s+([\w:-]+)|(?:\./|\b(?:sh|bash|python3?)\s+)([\w./-]+)'
)
RUNNER_CALL = re.compile(
    r'\b(npm|yarn|pnpm|bun|turbo|nx|lerna)\b((?:[ \t]+[^\s;&|()`"\']+)*)'
)  # a package runner and its words
DEPENDENCIES = ('node_modules/.bin/', '.venv/bin/', 'venv/bin/')  # what a project's own install fills
STDIN = 'a shell is not fed its script on its input (a pipe, `-s`, `xargs`, `find -exec`): name the file'
SUBST = 'a command built by a substitution or backticks is not run (`sh -c`, `eval`): write the command out'
NAMED_BY = 'a command or file named by a variable is not run: write the name out'
IGNORED = (
    'an agent does not run a file in a folder git ignores (it may have written it, or changed what is ignored); the '
    'dependency folders its own install filled before the run began do run'
)


def _text(path):
    try:
        return path.read_text(errors='replace', encoding='utf-8') if 0 <= _readable(path) < CAP else ''
    except OSError:
        return ''


def _made(text, folder, depth=0):
    """The text of a make file with the make files it includes read in (three deep)."""
    out = []
    for line in text.splitlines():
        m = re.match(r'^-?include\s+(\S+)', line)
        inc = Path(folder, m.group(1)) if m and depth < 3 else None
        out += _made(_text(inc), folder, depth + 1).splitlines() if inc and inc.is_file() else [line]
    return '\n'.join(out)


def _blocks(text, prefix):
    """{key: (name, text)} of each recipe of a file: its head line (what it needs counts as called) and its body."""
    out, name = {}, ''
    for line in text.splitlines():
        if m := HEADS[prefix].match(line):
            name = m.group(1)
            need = line.split(':', 1)[1].split() if prefix != 'task:' else []
            out[prefix + name] = (name, ' '.join(prefix[:-1] + ' ' + x for x in need))
        elif name and line[:1] in ('\t', ' ', ''):
            out[prefix + name] = (name, out[prefix + name][1] + '\n' + line)
    return out


def _calls(text):
    """The keys of what a text runs, by the forms the guard reads (a file by its own name, wherever it is)."""
    keys = set()
    for m, j, t, f in CALL.findall(text):
        keys |= {
            k
            for k in (m and 'make:' + m, j and 'just:' + j, t and 'task:' + t, f and 'file:' + os.path.basename(f))
            if k
        }
    keys |= taskfiles.calls(text)
    for prog, words in RUNNER_CALL.findall(text):
        for k in runners.keys(prog, words.split(), '.', '.', ()):  # (any package: no package files are given)
            keys.add(k)
    return keys


def _listed(root):
    """(the paths from `root` the look may read, the nested repositories in it). What git lists as tracked or not
    ignored, so the folders a project generates (and its own ignore file keeps out) are never walked; with no git, a
    walk that skips `SKIP`. A path git lists that is a folder is a nested repository (a submodule or a clone): it is
    named, not read."""
    from sfk.common import run

    got = run(['git', '-C', str(root), 'ls-files', '-z', '-co', '--exclude-standard'], timeout=60)
    if got.returncode == 0:  # (no stat of each path: git itself says which are repositories)
        links = run(['git', '-C', str(root), 'ls-files', '-z', '-s'], timeout=60).stdout.split('\0')
        sub = {x.partition('\t')[2] for x in links if x.startswith('160000 ')}  # submodules
        found = [x for x in got.stdout.split('\0') if x]
        folder = [x.rstrip('/') for x in found if x.endswith('/') or x in sub]  # a clone inside is listed as `dir/`
        return [x for x in found if not x.endswith('/') and x not in sub], folder
    files, nested = [], []
    for here, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for d in [d for d in dirs if os.path.isdir(os.path.join(here, d, '.git'))]:
            nested.append(str((Path(here) / d).relative_to(root)))
            dirs.remove(d)
        files += [str((Path(here) / f).relative_to(root)) for f in names]
    return files, nested


def _key(rel):
    """A path as one line of the names variable (a line break in a name would split it)."""
    return rel.replace('\n', '?').replace('\r', '?')


def _readable(path):
    """The file's own size if it is a regular file (no link, pipe, socket or device: reading one may wait for ever)."""
    try:
        st = os.lstat(path)
    except OSError:
        return -1
    return st.st_size if stat.S_ISREG(st.st_mode) else -1


NAMED_FILES = frozenset(('makefile', 'gnumakefile', 'justfile', 'package.json')) | taskfiles.KINDS


def _package_scripts(text):
    """(the package's name, the (name, command) of each of its scripts): its `scripts` and nothing else (the dependency
    lists of a large workspace are most of its text); a file that is not valid JSON is read for every `"name": "text"`
    pair."""
    try:
        got = json.loads(text)
        scripts = got.get('scripts')
        return str(got.get('name') or ''), [(k, v) for k, v in scripts.items() if isinstance(v, str)] if isinstance(
            scripts, dict
        ) else []
    except (ValueError, AttributeError, RecursionError):
        pairs = re.findall(r'"([\w:.-]+)"\s*:\s*"([^"]*)"', text)
        return next((v for k, v in pairs if k == 'name'), ''), [
            (k, v) for k, v in pairs if k not in ('name', 'version', 'description')
        ]


def _inside(path, root):
    """The real path of a link's target when it is a regular file inside `root`, else ''."""
    real = os.path.realpath(path)
    return real if real.startswith(os.path.realpath(root) + os.sep) and _readable(real) >= 0 else ''


def _ok(root, cfg, paths, unread):
    """The paths the owner lists as harmless (`deploy_files_ok`) that the look may lift: a file of the project that was
    read, is not a link and does not sit behind one. A path that leaves the project, a link or an unread one is
    ignored."""
    out, real = set(), os.path.realpath(root)
    for x in cfg.get('deploy_files_ok') or []:
        rel = os.path.normpath(str(x))
        if rel in paths and rel not in unread and os.path.realpath(os.path.join(root, rel)) == os.path.join(real, rel):
            out.add(rel)
    return out


def named(root, cfg=None):
    """The names (see `_look`) without the reasons."""
    return _look(root, cfg)[0]


def named_why(root, cfg=None):
    """The names of `named`, then a `pkg` line for each package file with scripts (its name, its folder) and one
    `because` line for each name that is not a nested or unread path: what holds the verb that put it on the list, and
    the verb."""
    names, why = _look(root, cfg)
    return names + why


def _look(root, cfg=None):
    """(the names, the reasons). The names under `root` found to hold a deploy verb (the verbs of `deploysigns`), or to
    run one that does. The look is bounded (`look_files`, `look_bytes` and `look_seconds` of the settings, else
    `MAX_FILES`, `MAX_BYTES` and `SECONDS`): when one is hit the list says which
    (`incomplete:<files|bytes|seconds>:<read>:<limit>`) and the guard refuses a run it cannot judge. A path not read (a
    link out of the project, a pipe, a file of `CAP` bytes or more, a name with a line break) is listed as
    `unread:<path>` and refused by name; so is a script inside a nested repository (`nested:<folder>`). A link to a
    file of the project is read through its target and named under its own path. A file the owner lists in
    `deploy_files_ok` is not named by its own content (what it runs is still followed)."""
    from freshstart.deploysigns import VERB  # not at the top: that module reads the core, which imports this one

    cfg = cfg or {}
    most, most_bytes = int(cfg.get('look_files') or MAX_FILES), int(cfg.get('look_bytes') or MAX_BYTES)
    seconds = float(cfg.get('look_seconds') or SECONDS)
    end = time.monotonic() + seconds
    units, root, seen, size, unread, why, packages = {}, Path(root), 0, 0, [], '', []
    graph_bad = set()  # the task runners whose graph was not read in full
    paths, nested = _listed(root)

    def add(key, name, text):
        units[key] = (name, units[key][1] + '\n' + text if key in units else text)

    for rel in paths:
        f = rel[rel.rfind('/') + 1 :]  # (no pathlib here: most of a large project's paths are no script)
        low = f.lower()
        script = f.endswith(SCRIPTS) or ('.' not in f and rel.rpartition('/')[0].rpartition('/')[2] == 'bin')
        if not (script or low in NAMED_FILES or low.startswith('taskfile') or f.endswith('.mk')):
            continue
        p = root / rel
        real = (
            p if _readable(p) >= 0 else _inside(p, root)
        )  # a link to a file of the project is read through its target
        if not real or '\n' in rel or _readable(real) >= CAP:
            graph_bad |= {taskfiles.TOOL.get(low, '')} - {''}
            unread += [_key(rel)] * (low not in taskfiles.KINDS)
            continue
        seen += 1
        why = 'files' if seen > most else 'bytes' if size > most_bytes else 'seconds' if time.monotonic() > end else ''
        if why:
            break
        text = _text(Path(real))
        size += len(text)
        if script:
            add('file:' + rel, f, '\n'.join(x for x in text.splitlines() if not x.lstrip().startswith(('#', '//'))))
        elif low in taskfiles.KINDS:
            got, lines, bad = taskfiles.look(low, rel.rpartition('/')[0], text)
            graph_bad |= {bad} - {''}
            packages += [_key(x) for x in lines]
            for k, n, t in got:
                add(k, n, t)
        elif low == 'package.json':
            pkg, scripts = _package_scripts(text)
            where = rel.rpartition('/')[0]
            packages += ['pkg:%s\t%s' % (_key(pkg.lower()), _key(where))] * bool(scripts)
            got, lines, bad = taskfiles.look(low, where, text)  # (nx's own targets, and what the package uses)
            graph_bad |= {bad} - {''}
            packages += [_key(x) for x in lines]
            for k, n, t in got:
                add(k, n, t)
            for k, v in scripts:
                add('run:' + k, k, v)
                add('runin:%s:%s' % (where, k), k, v)  # and this package's own, for a runner told to run in it
        else:
            kind = 'just:' if low == 'justfile' else 'task:' if low.startswith('taskfile') else 'make:'
            for k, (n, t) in _blocks(_made(text, p.parent) if kind == 'make:' else text, kind).items():
                add(k, n, t)
    lifted = {'file:' + x for x in _ok(root, cfg, set(paths), set(unread))}
    origin = {}  # name -> (what holds the verb, the verb)
    for k, (n, t) in units.items():
        if k not in lifted and (m := VERB.search(n + '\n' + t) or LANDS.search(t)):
            origin[k] = (k, ' '.join(m.group(0).split())[:40])
    found = set(origin)
    callers = {}  # who runs whom, each text read once; a file is also known by its own name
    for k, (_, t) in units.items():
        for c in _calls(t):
            callers.setdefault(c, set()).add(k)
    todo = list(found)
    while todo:  # whoever runs a named one is named too
        k = todo.pop()
        by_name = callers.get('file:' + os.path.basename(k[5:]), set()) if k.startswith('file:') else set()
        for c in callers.get(k, set()) | by_name:
            if c not in found:
                found.add(c)
                origin[c] = origin[k]
                todo.append(c)
    read = {'files': (seen - 1, most), 'bytes': (size, most_bytes), 'seconds': ('%g' % seconds,) * 2}
    names = (
        sorted(found)
        + ([INCOMPLETE + '%s:%s:%s' % ((why,) + tuple(map(str, read[why])))] if why else [])
        + ['special:%d' % len(unread)] * bool(unread)
        + [GRAPH + ':' + t for t in sorted(graph_bad)]
        + [UNREAD + k for k in unread]
        + [NESTED + _key(d) for d in nested]
    )
    listed = [(k, m.group(0)) for k in sorted(lifted - found) if (m := VERB.search(units[k][0] + '\n' + units[k][1]))]
    return names, taskfiles.tidy(packages) + [
        BECAUSE + '\t'.join(_key(x) for x in (k,) + origin[k]) for k in sorted(found)
    ] + [LISTED + _key(k) + '\t' + ' '.join(w.split())[:40] for k, w in listed]


PKG_RUN = re.compile(r'\b(?:npm|yarn|pnpm|bun)\s+(?:run(?:-script)?\s+)?(?:-\S+\s+)*([\w:.-]+)')  # a script a line runs
RUN_ALL = re.compile(
    r'\b(run-s|run-p|npm-run-all|concurrently|lerna\s+run|nx\s+run-many|nx\s+run|turbo\s+run)\b'
    r'((?:[ \t]+[^\s;&|()`]+)*)'
)  # a runner of several scripts, and its words
FETCH = re.compile(
    r'\b(?:npx|pnpx|bunx|(?:pnpm|yarn)\s+dlx|npm\s+(?:exec|x))\s+((?:-\S+\s+)*)([^\s;&|()`-][^\s;&|()`]*)'
)
LOCAL_BINS = set(
    'tsc vitest jest eslint prettier playwright mocha tsx ts-node turbo nx vite next webpack rollup esbuild stylelint '
    'cypress ava tap c8 nyc depcruise knip biome oxlint rimraf lint-staged husky vue-tsc svelte-check astro nuxt '
    'tsup unbuild prisma drizzle-kit'.split()
)  # the tools a project installs for itself: `npx tsc` runs the project's own


def _called(text):
    """The script names a command line runs: after `npm run`, `yarn`, `pnpm`, `bun`; the words of `run-s`, `run-p`,
    `npm-run-all`, `lerna run`, `turbo run`; the `npm:name` words of `concurrently`; the target of `nx run` and the
    targets of `nx run-many`. A name with a `*` stands for every script it matches."""
    out = list(PKG_RUN.findall(text))
    for m in RUN_ALL.finditer(text):
        kind, words = re.sub(r'\s+', ' ', m.group(1)), [w.strip('"\'') for w in m.group(2).split()]
        if kind == 'concurrently':
            out += [w.split(':', 1)[1] for w in words if re.match(r'(?:npm|yarn|pnpm|bun):[\w:.*-]', w)]
        elif kind == 'nx run':
            out += [words[0].rsplit(':', 1)[-1]] if words and ':' in words[0] else []
        elif kind == 'nx run-many':
            for i, w in enumerate(words):
                if w.startswith(('--target=', '--targets=')):
                    out += w.split('=', 1)[1].split(',')
                elif w in ('-t', '--target', '--targets'):
                    for x in words[i + 1 :]:  # to the next option
                        if x.startswith('-'):
                            break
                        out += x.split(',')
        else:
            out += [w for w in words if re.fullmatch(r'[\w:.*-]+', w) and not w.startswith('-')]
    return out


def _fetches(text, names):
    """Whether a command line fetches a package to run (`npx <package>`, `pnpm dlx`, `npm exec`) that is no tool of the
    project's own: not one of its dependencies and none of the usual tools it installs for itself."""
    for m in FETCH.finditer(text):
        word = m.group(2).split('@', 1)[0] if not m.group(2).startswith('@') else '@' + m.group(2)[1:].split('@', 1)[0]
        if (
            word not in LOCAL_BINS
            and word not in names
            and '--no-install' not in m.group(1)
            and '--no' not in m.group(1)
        ):
            return True
    return False


NOT_CHECK = (
    "`%s` is not one of the project's checks: run the tool directly (for example the formatter's own command), have "
    "the task's plan name the script, or ask for it to be added to agent_scripts_ok"
)


def _table(root):
    """[(the package's folder, script name, its command)] over every package file the look lists."""
    out = []
    for rel in _listed(root)[0]:
        if rel.endswith('package.json'):
            out += [(os.path.dirname(rel), k, v) for k, v in _package_scripts(_text(Path(root, rel)))[1]]
    return out


def _scripts(root, table=None):
    """{script name: [its commands]} over every package file the look lists."""
    out = {}
    for _, k, v in table if table is not None else _table(root):
        out.setdefault(k, []).append(v)
    return out


PRE = ('npx', 'pnpx', 'bunx', 'exec', 'pnpm', 'yarn', 'npm', 'cross-env', 'env')


def _dependency_names(text):
    """The names a package file lists as its dependencies (all four kinds)."""
    try:
        got = json.loads(text)
    except (ValueError, RecursionError):
        return set()
    return {
        k
        for kind in ('dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies')
        for k in (got.get(kind) if isinstance(got, dict) and isinstance(got.get(kind), dict) else {})
    }


def _program_files(command, folder, fold=True):
    """[the project-relative paths of the program files a package script's commands run through an interpreter]: the
    file `node --import tsx file`, `tsx file`, `ts-node file`, `bun file`, `deno run file` or `python -m mod` names,
    after the options that take a value (`first_file`), from the package's own folder."""
    out = []
    for part in re.split(r'&&|\|\||;|\|', command):
        try:
            w = shlex.split(part)
        except ValueError:
            continue
        while w and (w[0] in PRE or '=' in w[0]):
            w = w[1:]
        if not w:
            continue
        name, args = os.path.basename(w[0]).lower(), w[1:]
        if name not in INTERPRETERS and not name.startswith('python'):
            continue
        if '-m' in args and args.index('-m') + 1 < len(args):
            out.append(args[args.index('-m') + 1].replace('.', '/') + '.py')
        out += first_file(name, args)
    paths = [os.path.normpath(os.path.join(folder, f)) for f in out if not f.startswith(('$', '`'))]
    return [x.lower() for x in paths] if fold else paths


def plan_scripts(manifest):
    """The package scripts a task's manifest (`scripts`, read from main) names."""
    got = manifest.get('scripts') if isinstance(manifest, dict) else None
    return [x for x in got if isinstance(x, str)] if isinstance(got, list) else []


CLOSE = re.compile(r'(?:lint|typecheck|type-check|format[:_-]check|build|test(?:[:_.-][\w:.-]*)?)')  # plain check names
PULL = re.compile(r'(?m)^\s*-?\s*run:\s*(\|[-+]?\s*\n(?:[ \t]+\S.*\n?)+|[^\n]*)')  # a workflow step's command


def _chain(have, k):
    """The scripts `k` runs: itself, what it calls in turn, and the pre and post steps of each."""
    todo, seen = [k], set()
    while todo:
        x = todo.pop()
        if x not in seen:
            seen.add(x)
            called = [m for v in have.get(x, ()) for m in _called(v)]
            todo += [n for m in called for n in (fnmatch.filter(have, m) if '*' in m else [m])] + [
                y + x for y in ('pre', 'post') if y + x in have
            ]
    return seen


def ci_scripts(root):
    """The package scripts a workflow that runs on pull requests names in its steps."""
    out = set()
    for rel in _listed(root)[0]:
        if rel.startswith('.github/workflows/') and rel.endswith(('.yml', '.yaml')):
            text = _text(Path(root, rel))
            if re.search(r'\bpull_request\b', text):
                out |= {m for step in PULL.findall(text) for m in _called(step)}
    return out


DATA_NAME = re.compile(
    r'(?i)(?:^|[:_.-])(?:db|database|migrate|migrations?|seed|reset|drop|bootstrap|rollback|restore|dump|truncate|wipe)'
    r'(?:[:_.-]|$)'
)  # a script named for the data it changes: `db:push`, `migrate`, `seed:dev`, `reset`, `bootstrap`
DATA_TEXT = re.compile(
    r'(?i)\b(?:prisma\s+(?:migrate|db\b|studio)|drizzle-kit\s+(?:push|migrate|drop)|knex\b|sequelize\b|typeorm\b|'
    r'alembic\b|flyway\b|liquibase\b|dbmate\b|rails\s+db:|rake\s+db:|manage\.py\s+(?:migrate|flush|loaddata|'
    r'sqlmigrate)|supabase\s+db|psql\b|mysql\b|mysqldump\b|pg_dump\b|pg_restore\b|mongosh\b|mongorestore\b|'
    r'mongodump\b|redis-cli\b|db:(?:migrate|seed|reset|drop|push)|drop\s+(?:table|database|schema)|'
    r'truncate\s+table|sequelize-cli\b|typeorm-ts-node|migrate\s+(?:up|down|create|latest|deploy))'
)  # a command that changes a database or the data in it


def _data(have, k):
    """Whether the script `k`, or one it calls, is named for or runs a command that changes a database or its data."""
    return any(DATA_NAME.search(z) or any(DATA_TEXT.search(v) for v in have.get(z, ())) for z in _chain(have, k))


DATA_SCRIPTS = ' Not run by agents, because they change data: %s%s.'


def _more(names):
    return ' and %d more' % (len(names) - 12) if len(names) > 12 else ''


def by_name_question(root, named, question):
    """`question` (`%s%s`: the names of the scripts agents run, 'and N more') with the ones agents never run because
    they change data, when the project has any."""
    data = data_scripts(root)
    said = DATA_SCRIPTS % (', '.join(data[:12]), _more(data))
    return question % (', '.join(named[:12]), _more(named)) + (said if data else '')


def data_scripts(root, table=None):
    """The package scripts an agent never runs by name because they change data (a database, its migrations, a seed)."""
    have = _scripts(root, _table(root) if table is None else table)
    return sorted(k for k in have if _data(have, k))


def _cleaner(root, cfg, table=None):
    """(the scripts by name, the test `clean`): whether a script, what it calls and the program files it runs hold no
    release word and fetch no package to run (`closure` and `checks_ok` use it)."""
    from freshstart.deploysigns import KUBE, VERB

    table = _table(root) if table is None else table
    have = _scripts(root, table)
    where, deps = {}, set()
    for d, k, v in table:
        where.setdefault(k, []).append((d, v))
    for rel in _listed(root)[0]:
        if rel.endswith('package.json'):
            deps |= _dependency_names(_text(Path(root, rel)))

    def clean(k):
        for z in _chain(have, k):
            for d, v in where.get(z, ()):
                if any(x.search(v) for x in (VERB, KUBE, LANDS)) or _fetches(v, deps):
                    return False
                for f in _program_files(
                    v, d, False
                ):  # the file a script runs through an interpreter is read as it is typed
                    text = _text(Path(root, f))
                    if any(x.search(text) for x in (VERB, KUBE, LANDS)):
                        return False
        return True

    return have, clean


def closure(root, cfg, table=None):
    """The scripts that count as the project's checks without being listed: those a workflow runs on pull requests, and
    those named `lint`, `typecheck`, `format:check`, `test*` or `build`; each only when its text and the text of what it
    calls pass the guard's own reading (no release word), and not one the owner struck (`agent_scripts_no`)."""
    have, clean = _cleaner(root, cfg, table)
    struck = set(cfg.get('agent_scripts_no') or [])
    named = {k for k in have if CLOSE.fullmatch(k)} | ci_scripts(root)
    return {k for k in named if k in have and k not in struck and clean(k) and not _data(have, k)}


def _check_texts(cfg):
    """The commands the owner set as the project's checks (`test_cmd`, `fast_check_cmd`, `format_cmd`,
    `grade_setup_cmd`, each gate's `cmd` and `setup_cmd`)."""
    keys = ('test_cmd', 'fast_check_cmd', 'format_cmd', 'grade_setup_cmd')
    gates = cfg.get('gates') or []
    return [str(cfg.get(k) or '') for k in keys] + [str(g.get(k) or '') for g in gates for k in ('cmd', 'setup_cmd')]


def checks_ok(root, cfg, plan=(), table=None):
    """The package scripts an agent runs by name: the ones the project's checks call (`test_cmd`, `fast_check_cmd`,
    `format_cmd`, each gate's `cmd` and `setup_cmd`, `grade_setup_cmd`), what those call in turn with their pre and post
    steps, the ones the task's plan names, `agent_scripts_ok`, and the closure (`closure`). Every other is refused."""
    table = _table(root) if table is None else table
    have, clean = _cleaner(root, cfg, table)
    ok = set()
    for k in [
        m for t in _check_texts(cfg) for m in _called(t)
    ]:  # a check the owner set: itself and what it calls, if clean
        ok |= {c for c in _chain(have, k) if clean(c) and (c == k or not _data(have, c))}
    for k in [
        *plan,
        *(cfg.get('agent_scripts_ok') or []),
    ]:  # the plan's and the owner's own listing: trusted as written
        ok |= {c for c in _chain(have, k) if c == k or (clean(c) and not _data(have, c))}
    for k in sorted(closure(root, cfg, table)):
        ok |= _chain(have, k)
    return sorted(ok)


def scripts_no(root, cfg, plan=(), table=None):
    """The package scripts the project defines that an agent does not run by name: every one but the checks' (see
    `checks_ok`); the guard refuses a command that asks for one of them."""
    table = _table(root) if table is None else table
    ok = set(checks_ok(root, cfg, plan, table))
    return sorted(k for k in _scripts(root, table) if k not in ok)


TRUSTED = '; a check you set runs by name only when it and what it calls hold no release word'


def checks_line(root, cfg):
    """[doctor's one line: how many package scripts agents run by name and how many not, the first few of those and
    the setting that lets one more in]; [] for a project with no package script."""
    table = _table(root)
    no, total = scripts_no(root, cfg, (), table), len(_scripts(root, table))
    if not total:
        return []
    more = ' and %d more' % (len(no) - 5) if len(no) > 5 else ''
    return [
        "agents run %d of the project's %d package scripts by name (its checks, pull request steps, the plan's, plain "
        'lint, typecheck, test, build)%s'
        % (
            total - len(no),
            total,
            '; not %s%s: agent_scripts_ok adds one, agent_scripts_no strikes one' % (', '.join(no[:5]), more)
            if no
            else '',
        )
        + TRUSTED * any(_check_texts(cfg))
    ]


def files_no(root, cfg, plan=(), table=None):
    """['file<TAB>script'] for each program file that a package script an agent does not run by name runs through an
    interpreter: the file is that script's by another road (`node --import tsx apps/api/cli/provision.ts`), so it is
    refused as the script is."""
    table = _table(root) if table is None else table
    ok = set(checks_ok(root, cfg, plan, table))
    return sorted({'%s\t%s' % (f, k) for d, k, v in table if k not in ok for f in _program_files(v, d)})


def refused_by_name(root, cfg, plan=()):
    """(`scripts_no`, `files_no`) from one reading of the project's package files (the launch environment asks both)."""
    table = _table(root)
    return scripts_no(root, cfg, plan, table), files_no(root, cfg, plan, table)


YARN_OWN = (
    set('add audit bin cache create dedupe dlx exec explain info init install link npm pack plugin rebuild'.split())
    | set('remove run search stage tag team test unlink unplug up upgrade upgrade-interactive version why'.split())
    | set('workspace workspaces'.split())
    | {'conf' + 'ig', 'se' + 't'}
)  # yarn's own words: any other first word is a program of the project's `bin`
LAUNCH = {'npm': ('exec', 'x'), 'pnpm': ('exec', 'dlx'), 'yarn': ('exec', 'dlx'), 'bun': ('x',)}


def launched(argv):
    """(the command a package manager launches, the folder its options name, the workspace names): `npx tsx f`,
    `pnpm exec tsx f`, `pnpm dlx`, `yarn tsx f`, `yarn node --import tsx f`, `yarn workspace P tsx f`, `npm exec -w P --
    tsx f`, `npm --prefix P exec tsx f`, `pnpm --filter P exec tsx f`; ([], '', []) for any other command."""
    name = os.path.basename(argv[0]).lower()
    words, folder, names = argv[1:], '', []
    if name in ('npx', 'pnpx', 'bunx'):
        rest, i = [], 0
        while i < len(words):
            a = words[i]
            if a == '--':
                rest = words[i + 1 :]
                break
            if a in ('-p', '--package', '-c', '--call'):
                i += 2
            elif a.startswith('-'):
                i += 1
            else:
                rest = words[i:]
                break
        return rest, folder, names
    if name not in LAUNCH:
        return [], '', []
    i, pos = 0, []
    while i < len(words):
        a = words[i]
        opt = a.partition('=')[0]
        if a == '--':
            pos += words[i + 1 :]
            break
        if opt in runners.VALUED.get(name, ()) or opt in runners.PICK:
            val = a.partition('=')[2] if '=' in a else (words[i + 1] if i + 1 < len(words) else '')
            i += 1 if '=' in a else 2
            kind = runners.PICK.get(opt)
            if kind == 'dir':
                folder = val
            elif kind == 'name':
                names.append(val)
            continue
        if a.startswith('-') or pos:
            if pos:
                pos.append(a)
            i += 1
            continue
        pos.append(a)
        i += 1
    if not pos:
        return [], folder, names
    if pos[0] in LAUNCH[name]:
        inner = [w for w in pos[1:] if w != '--']
        while inner and inner[0].startswith('-'):
            inner = inner[1:]
        return inner, folder, names
    if name == 'yarn' and pos[0] == 'workspace' and len(pos) > 2:
        return pos[2:], folder, names + [pos[1]]
    if name == 'yarn' and pos[0] not in YARN_OWN:
        return pos, folder, names
    return [], folder, names


EDITED = (
    'the package script `%s` was written or changed in this task, and `%s` runs it: an agent does not run it, the '
    "project's checks run it after review. Ask the owner to look at it, or run the tool directly"
)
NO_SCRIPT = '`%s` is a script no package file of the work area holds: run the tool directly'
RUN_WORDS = ('run', 'run-script', 'rum', 'urun')


def _work_scripts(where, since):
    """({script name: [its commands]} over the package files of the work area as they are now, the names of the scripts
    that are new there or whose command is not the one in the commit the run began at)."""
    from sfk.common import run

    listing = run(['git', '-C', where, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'])
    have, changed = {}, set()
    for rel in listing.stdout.split('\0'):
        if os.path.basename(rel) != 'package.json':
            continue
        now = _package_scripts(_text(Path(where, rel)))[1]
        old = dict(_package_scripts(run(['git', '-C', where, 'show', since + ':' + rel]).stdout)[1])
        for k, v in now:
            have.setdefault(k, []).append(v)
            if old.get(k) != v:
                changed.add(k)
    return have, changed


def edited(argv, k, ctx):
    """The sentence that refuses `argv`, a package runner's command for the script `k`, when the script, what it calls
    or its pre and post steps were written or changed in this run (read from the work area, not from the commit); for
    a command that runs the lifecycle scripts (an install, a pack, a version) those it runs; or when `run` names a
    script no package file holds. Else ''."""
    where, since = ctx.get('worktree'), ctx.get('launch')
    if not where or not since:
        return ''
    have, changed = _work_scripts(where, since)
    word = k or ('install' if os.path.basename(argv[0]).lower() == 'yarn' else '')
    if word in runners.LIFE or word in runners.NPM_LIFE:  # a command of the package manager, not (only) a script
        names = set(runners.LIFE.get(word) or runners.NPM_LIFE.get(word)) if _installs(argv) else set()
        names |= _chain(have, k) if k in have else set()
    else:
        names = _chain(have, k)
    hit = sorted(c for c in names if c in changed)
    if hit:
        return EDITED % (hit[0], ' '.join(argv[:3]))
    if (
        have and k and any(a in RUN_WORDS for a in argv[1:3]) and k not in have
    ):  # (a project with no scripts at all: npm's)
        return NO_SCRIPT % ' '.join(argv[:3])
    return ''


def script_of(argv):
    """The package script a runner command asks for (the workspace-aware reader's answer); '' for any other command."""
    name = os.path.basename(argv[0]).lower()
    return (runners.parse(name, argv[1:]).script or '') if name in RUNNERS else ''


def _count(n, one, many):
    return '%d %s' % (n, one if n == 1 else many)


def _size(n):
    """A number of bytes as it reads: whole megabytes, kilobytes or bytes."""
    for unit, step in (('megabyte', 1_000_000), ('kilobyte', 1000)):
        if n >= step:
            return _count(n // step, unit, unit + 's')
    return _count(n, 'byte', 'bytes')


def _seconds(x):
    return _count(1, 'second', 'seconds') if x == 1 else '%g seconds' % x


def _number(text):
    try:
        return float(text)
    except ValueError:
        return 0.0


def said(names):
    """The sentences `doctor` says of a look (the list `named` made): what stopped it, and how many paths were not read;
    [] when it finished and every path was."""
    out, nested = [], 0
    for n in names:
        if n.startswith(INCOMPLETE):
            why, _, rest = n[len(INCOMPLETE) :].partition(':')
            a, b = ([_number(x) for x in rest.split(':')] + [0.0, 0.0])[:2]
            if why == 'bytes':
                numbers = (_size(int(b)),) * 2  # it tripped by passing the limit
            elif why == 'seconds':
                numbers = (_seconds(a), _seconds(b))
            else:
                numbers = (int(a) + 1, int(b))
            out.append(WHY.get(why, WHY['files']) % numbers + UNTIL)
        elif n.startswith('special:'):
            out.append(
                NOT_READ % _count(int(_number(n[8:])), 'path among the scripts was', 'paths among the scripts were')
            )
        nested += n.startswith(NESTED)
    return out + [_count(nested, 'nested repository was', 'nested repositories were') + ' not read'] * bool(nested)


def lines(names):
    """One line for each name the look put on the list: what holds the release command, and the command found."""
    out = []
    for n in names:
        if n.startswith(BECAUSE):
            k, origin, word = (n[len(BECAUSE) :].split('\t') + ['', ''])[:3]
            way = '; if it only tests, list it in deploy_files_ok' * origin.startswith('file:')
            by = '' if k == origin else ' by running %s' % _what(origin)
            out.append(
                '%s is not run by an agent: it holds or runs a release command (`%s`)%s%s' % (_what(k), word, by, way)
            )
    return out[:20] + ['and %d more' % (len(out) - 20)] * (len(out) > 20)


def allowed(names):
    """One line for each file the owner lists in `deploy_files_ok` that holds a release word and so is let through."""
    out = []
    for n in names:
        if n.startswith(LISTED):
            k, word = (n[len(LISTED) :].split('\t') + [''])[:2]
            out.append(ALLOWED % (_what(k), word))
    return out


def _what(key):
    """A name as it reads in a sentence: a path as it is, the others with their kind."""
    return (
        key[5:]
        if key.startswith('file:')
        else next((v + key[len(k) :] for k, v in KIND.items() if key.startswith(k)), key)
    )


SHELLS = ('sh', 'bash', 'zsh', 'dash', 'ksh', 'mksh', 'ash', 'fish', 'csh', 'tcsh')
MAX_FILES, MAX_BYTES, SECONDS = 20000, 40_000_000, 10.0  # how much of a project the look reads, at most
INCOMPLETE = 'incomplete:'
GRAPH = 'graph:unread'  # a file that says what a task needs first (turbo, nx) could not be read
CAP = 400000  # a script, makefile or package file this large is not read, and is said so
UNREAD, NESTED = 'unread:', 'nested:'
WHY = {  # what stopped the look, with the cure that fits it (the numbers: what was read, then the limit)
    'list': "the list of names this run's guard works from cannot be read%.0s%.0s",
    'files': (
        'this project has at least %d script and build files; Kilburn reads %d: put generated folders in the ignore '
        'file, or raise look_files in the settings'
    ),
    'bytes': (
        'this project has more than %s of script and build files; Kilburn reads %s: put generated folders in '
        'the ignore file, or raise look_bytes in the settings'
    ),
    'seconds': (
        "Kilburn was still reading this project's script and build files after %s (it reads for %s): raise "
        'look_seconds in the settings, or put generated folders in the ignore file'
    ),
}
NOT_READ = '%s not read (a link out of the project, a pipe, a file too large, a name with a line break)'
UNTIL = '; until then no script, target or recipe is run by name (`npm test` and `make` targets included)'
UNREAD_SAY = (
    'this file was not read (a link out of the project, a pipe, a file too large, a name with a line break): it '
    'cannot be judged, so it is not run by name'
)
NESTED_SAY = 'a nested repository was not read: a script inside it cannot be judged, so it is not run by name'
LANDS = (
    re.compile(  # what sends or lands work, which the set-up scan does not count as going live: only a script that runs
        r'git[\s"\',]+push\b|gh[\s"\',]+pr[\s"\',]+(?:merge|review|close)\b|gh api\s[^\n]*/merge', re.I
    )
)  # (a list of words as in `["git", "push"]` is read too)
EXEC = ('-exec', '-execdir', '-ok', '-okdir')
TAKES = {  # the options of each interpreter that take the NEXT word as their value, which is no file (`--import tsx`)
    'node': '--import -r --require --loader --experimental-loader --env-file --conditions -C --inspect-port'
    ' --input-type --title --disable-warning --watch-path --stack-size --redirect-warnings',
    'python': '-W -X --check-hash-based-pycs',
    'ruby': '-r -I -C -E -F -K',
    'php': '-c -d -z',
    'perl': '-I -M',
    'sh': '-o +o -O +O --rcfile --init-file',
    'tsx': '--tsconfig --import -r --require --env-file --conditions --loader',
    'ts-node': '-r --require -P --project -O --compiler-options --cwd -C --compiler --loader --transpiler',
    'deno': '-c --config --import-map --lock --cert --location --seed --env-file -n --name --root --ext --filter'
    ' --reporter --junit-path',
    'bun': '-r --preload --env-file --cwd -c --config --port',
}
FAMILY = {
    'nodejs': 'node',
    'source': 'sh',
    '.': 'sh',
    **dict.fromkeys('bash zsh dash ksh mksh ash fish csh tcsh'.split(), 'sh'),
}
MODULE_TAKES = {  # the options of a `python -m` module that runs a file and take the NEXT word (`pdb -c continue f.py`)
    'pdb': '-c --command',
    'cProfile': '-o -s',
    'profile': '-o -s',
    'trace': '-f --file -C --coverdir --ignore-module --ignore-dir',
}
SUBS = {'deno': 'run test bench install', 'bun': 'run', 'tsx': 'watch'}  # a word before the file that is no file


def first_file(name, args, takes_too=''):
    """[the file an interpreter is given]: the first word that is no option, no option's value and no subcommand; for
    `deno` and `bun` only one that looks like a path (`bun run test` runs a package script, not a file). `deno test`,
    `bench` and `install` take every path-like word, and `deno` passes over a word that is no path: an option's value
    it does not list (`--jobs 2`) must not hide the file behind it."""
    fam = FAMILY.get(name) or ('python' if name.startswith('python') else name)
    takes, skip, out = (TAKES.get(fam, '') + ' ' + takes_too).split(), False, []
    every = fam == 'deno' and any(a in ('test', 'bench', 'install') for a in args[:1])
    for a in args:
        if skip or a in SUBS.get(fam, '').split():
            skip = False
        elif a.startswith(('-', '+')) and a != '-':
            skip = a in takes
        elif fam not in ('deno', 'bun') or '.' in a or '/' in a:
            out.append(a)
            if not every:
                return out
        elif fam == 'bun':
            return []
    return out


CODE = re.compile(r'-[a-zA-Z]*[ceE]|--eval')  # code given on the line, not a file (an interpreter not named below)
LOADS = ('-r', '--require', '--import', '--loader', '--experimental-loader')  # node options that load a module
CODE_FLAGS = {  # each interpreter's own option for code: `-e` is code for perl and ruby, errexit for a shell
    'sh': re.compile(r'-[a-zA-Z]*c'),
    'python': re.compile(r'-[a-zA-Z]*c'),
    'perl': re.compile(r'-[a-zA-Z]*[eE]'),
    'ruby': re.compile(r'-[a-zA-Z]*e'),
    'node': re.compile(r'-[a-zA-Z]*[ep]|--eval|--print'),
    'php': re.compile(r'-[a-zA-Z]*r'),
}


def piped(argv, cmd):
    """The files `cat FILE | interpreter` feeds an interpreter: the same as `interpreter < FILE`."""
    name = re.escape(os.path.basename(argv[0]))
    out = []
    for m in re.finditer(r'(?:^|[;&|]\s*)cat\s+([^|;&<>]+?)\s*\|\s*(?:\S*/)?%s\b' % name, cmd):
        out += [w for w in m.group(1).split() if not w.startswith('-')]
    return out


def code_given(name, args):
    """True when the interpreter `name` is given its code on the line (its own option for it), not a file."""
    fam = FAMILY.get(name) or ('python' if name.startswith('python') else name)
    return any(CODE_FLAGS.get(fam, CODE).fullmatch(a) for a in args)


def keys(argv, cwd, base, names=()):
    """The names a command (already unwrapped) runs: `argv`, from the folder `cwd`; paths are read from `base`. A
    package runner or a monorepo's task runner runs the scripts of packages (see `freshstart.runners`; `names` holds
    the package files the look read: without them, the name alone)."""
    name, args = os.path.basename(argv[0]).lower(), [a for a in argv[1:] if not a.startswith('-')]
    if name in ('mise', 'deno'):
        return taskfiles.keys(name, argv)
    runs = {'make': 'make:', 'gmake': 'make:', 'just': 'just:', 'task': 'task:'}
    if name in runs:
        return [runs[name] + a for a in args]
    if name in ('npx', 'pnpx', 'bunx', 'npm', 'pnpm', 'yarn', 'bun'):  # `npx turbo run build`, `pnpm dlx nx ...`
        for i, w in enumerate(argv[1:4], 2):
            if os.path.basename(w) in runners.MONOREPO:
                return runners.keys(os.path.basename(w), argv[i:], cwd, base, names)
    if name in runners.RUNNERS or name in runners.MONOREPO:
        return runners.keys(name, argv[1:], cwd, base, names)
    return ['run:' + args[0]] if name == 'npx' and args else []


def substituted(inner):
    """The sentence that refuses the text a shell is told to run (`-c`, `eval`) when it holds a substitution."""
    return SUBST if '$(' in inner or '`' in inner else ''


def bypass(argv, raw, cwd):
    """The sentence that refuses a way round the names and the written files, or ''."""
    name, args = os.path.basename(argv[0]).lower(), argv[1:]
    pos = [a for a in args if not a.startswith('-')]
    via = [os.path.basename(x).lower() for x in raw]
    if (argv[0][:1] in ('$', '`') and not re.fullmatch(r'\$(?:[@*]|\{?\d\}?)', argv[0])) or (
        name in INTERPRETERS and pos and any(c in pos[0] for c in '$`')
    ):
        return NAMED_BY
    if name in SHELLS and (('-s' in args) or not (pos or code_given(name, args))):
        return STDIN  # a shell with no file and no code reads its script from its input
    if ('xargs' in via and ((name in INTERPRETERS and '-m' not in args) or name in ('make', 'gmake'))) or (
        name == 'find'
        and any(
            os.path.basename(args[i + 1]).lower() in SHELLS + INTERPRETERS for i, a in enumerate(args[:-1]) if a in EXEC
        )
    ):
        return STDIN
    return ''


def files_run(raw, argv, reads, cwd):
    """The files (as paths) a command runs: `./file`, an interpreter's first file (by its own name, however it is
    spelt: `/bin/sh`), `python -m module`, `source` and `.`, what a shell is fed on its input (`reads`), the file
    `xargs -a` is given and the make file `make -f` reads. `raw` is the command before its wrappers were taken off."""
    name, args = os.path.basename(argv[0]).lower(), argv[1:]
    out = [
        raw[i + 1]
        for i, a in enumerate(raw[:-1])
        if a == '-a' and not raw[i + 1].startswith(('<(', '>(')) and 'xargs' in [os.path.basename(x) for x in raw[:i]]
    ]
    if name == 'find':  # a file `-exec` runs by its path
        out += [args[i + 1] for i, a in enumerate(args[:-1]) if a in EXEC and '/' in args[i + 1]]
    if name in ('make', 'gmake'):
        out += [args[i + 1] for i, a in enumerate(args[:-1]) if a in ('-f', '--file', '--makefile')]
        out += [a.split('=', 1)[1] for a in args if a.startswith(('--file=', '--makefile='))]
    if name in INTERPRETERS or name.startswith('python'):
        out += list(reads)
        fam = FAMILY.get(name) or ('python' if name.startswith('python') else name)
        if fam == 'node':  # a module loaded by option is a file run: `node -r ./f`, `--require ./f`, `--import ./f`
            for i, a in enumerate(args[:-1]):
                opt, eq, val = a.partition('=')
                got = val if eq else args[i + 1]
                if opt in LOADS and got.startswith(('./', '../', '/')):
                    out.append(got)
            out += [
                a.partition('=')[2]
                for a in args
                if a.partition('=')[0] in LOADS and a.partition('=')[2][:2] in ('./', '..')
            ]
        mod, after = codeok.module_of(args) if name.startswith('python') else ('', 0)
        if mod:
            for ending in ('.py', '/__main__.py', '/__init__.py'):  # a module, or a package folder: only if it is there
                path = mod.replace('.', '/') + ending
                out.append('-m' + path)
                for w in raw:  # `PYTHONPATH=<folder> python3 -m mod`: the module is looked for there first
                    if w.startswith('PYTHONPATH='):
                        out += ['-m' + os.path.join(d, path) for d in w.partition('=')[2].split(':') if d]
            if mod in codeok.FILE_MODULES:  # `python3 -m runpy <file>`, `cProfile`, `trace`, `pdb`: they run the file
                out += first_file(name, args[after:], MODULE_TAKES.get(mod, ''))
        elif not code_given(name, args):  # no code given on the line
            out += first_file(name, args)
    elif '/' in argv[0] and not (argv[0][0] == '@' and not os.path.lexists(os.path.join(cwd, argv[0]))):
        out.append(argv[0])  # (`@scope/package`, with no such file, is a package's name, not a path)
    return [
        ('-m' if p.startswith('-m') else '')
        + os.path.normpath(os.path.join(cwd, p.removeprefix('-m').replace('$PWD', cwd).replace('${PWD}', cwd)))
        for p in out
    ]


DISCOVER = {'unittest': ('test*.py',), 'pytest': ('test_*.py', '*_test.py')}  # what each runner takes in under a folder
FOUND_MOST = 3000  # the files one folder is walked for


def discovered(argv, cwd):
    """The files a runner that goes through folders (`unittest discover -s DIR -p PATTERN`, `pytest DIR`, with or
    without `python -m`) would take in under them, and the files a shell pattern given to an interpreter names: paths,
    at most `FOUND_MOST`, each with 0 (a runner takes it in: only the factory's own folder and the checkout above are
    refused for it, a project's own test files run) or 1 (an interpreter runs it); [] for any other command."""
    name, args = os.path.basename(argv[0]).lower(), list(argv[1:])
    if name.startswith('python') and '-m' in args and args.index('-m') + 1 < len(args):
        name, args = args[args.index('-m') + 1], args[args.index('-m') + 2 :]
    pats, here, got = DISCOVER.get('pytest' if name == 'py.test' else name, ()), [], []
    if name == 'unittest' and args[:1] == ['discover']:
        flags = dict(zip(args, args[1:] + ['']))
        here, pats = [flags.get('-s') or flags.get('--start-directory') or '.'], (flags.get('-p') or 'test*.py',)
    elif pats:
        here = [a for a in args if not a.startswith('-')] or ['.']
    elif name in INTERPRETERS:
        got = [(w, 1) for a in args for w in glob.glob(os.path.join(cwd, a)) if re.search(r'[*?\[]', a)]
    for d in (os.path.join(cwd, x.split('::')[0]) for x in here):
        for top, dirs, names in os.walk(d) if os.path.isdir(d) else ():
            dirs[:] = [
                x for x in dirs if not x.startswith('.')
            ]  # a runner skips the dot folders below the one it is given
            got += [(os.path.join(top, n), 0) for n in names if any(fnmatch.fnmatch(n, x) for x in pats)]
        got += [(d, 0)] * (os.path.isfile(d))
    return [(os.path.normpath(x), run) for x, run in got[:FOUND_MOST]]


WRITTEN_AND_RUN = 'write the script in one call and run it in the next, so it can be read first'
UNREAD_FAR = 'a script from outside the work area that cannot be read is not run (%s)'
SHELL_FILE = re.compile(r'\A#!\s*\S*(?:env\s+)?(?:ba|z|da|k|mk|a)?sh\b')
HIDDEN_RUN = '%s is hidden from agents: an agent does not run it, as it does not read it'
NOT_CHECK_FILE = (
    "`%s` is the file the package script `%s` runs, and that script is not one of the project's checks: run the tool "
    "directly, have the task's plan name the script, or ask for it to be added to agent_scripts_ok"
)
LINE_REFUSED = '%s is not run: a line of it is refused, as it would be typed (%s)'
TOO_DEEP = '%s runs scripts that run scripts, deeper than the guard follows (three): it is not run'
HOLDS = '%s holds a release command (`%s`): an agent does not run it, here as inside the work area'


def written_here(commands, cwd, split):
    """The real paths a line writes (a redirection, `tee`, the last word of `cp`, `mv`, `install` and `ln`, `dd of=`),
    from the commands of the line (`split` takes a command's words apart from its redirections): what a later command
    of the same line must not run."""
    out = set()
    for words in commands:
        argv, writes, _ = split(words)
        pos = [a for a in argv[1:] if not a.startswith('-')]
        name = os.path.basename(argv[0]) if argv else ''
        more = pos if name == 'tee' else pos[-1:] if name in ('cp', 'mv', 'install', 'ln') else []
        more += [a[3:] for a in argv[1:] if name == 'dd' and a.startswith('of=')]
        out |= {os.path.realpath(os.path.join(cwd, x)) for x in [*writes, *more]}
    return out


def far(p, ctx, cwd='.'):
    """The sentence that refuses a script run from outside the work area, or '': one that exists is read and judged as
    one inside is (the words of a release, a push or a merge); one that cannot be read is refused. The kit's own folder
    and the system's programs are not read."""
    from freshstart.deploysigns import VERB  # not at the top: that module reads the core, which imports this one

    from . import reads

    real = os.path.realpath(p)
    own = (ctx.get('kit') or '', *reads.SYSTEM)
    if any(d and (real == d or real.startswith(d.rstrip('/') + '/')) for d in own):
        return ''
    if not os.path.lexists(real):  # nothing is there to run (what a line makes first is `WRITTEN_AND_RUN`)
        return ''
    if _readable(real) < 0 or _readable(real) >= CAP:
        return UNREAD_FAR % os.path.basename(real)[:40]
    text = _text(Path(real))
    if m := VERB.search(text) or LANDS.search(text):
        return HOLDS % (os.path.basename(real)[:40], ' '.join(m.group(0).split())[:40])
    if SHELL_FILE.search(text[:200]) or real.endswith(('.sh', '.bash')):  # a shell's script: its lines, as typed
        from sfk import classifier, hook  # not at the top: the guard imports this module

        depth = ctx.get('far_depth', 0)
        if depth >= 3:
            return TOO_DEEP % os.path.basename(real)[:40]
        lines = re.sub(
            r'(?m)^\s*#.*$', '', text.replace('\\\n', '')
        )  # joined as the shell joins; no shebang, no comment
        call = {'tool_name': 'Bash', 'tool_input': {'command': lines}}
        b = hook.check_bash(lines, dict(ctx, far_depth=depth + 1), cwd, 1)
        if not b:  # what the real decision adds to the rules: the classifier's, as for the same line typed alone
            verdict, why = classifier.classify(hook.in_worktree_terms(call, ctx), classifier.settings(ctx))
            b = {'reason': why} if verdict != 'allow' else None
        if b:
            inner = str(b.get('reason', ''))
            return (
                LINE_REFUSED % (os.path.basename(real)[:40], inner[:200]) if not depth else inner
            )  # the nearest says it
    return ''


def _hash(path):
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):  # (a link to a file is read; a pipe or a device never is)
            return ''
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read(20_000_000)).hexdigest()
    except OSError:
        return ''


def _snapshot(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def snapshot(where):
    """{path: hash of its content} of the files of the dependency folders of the work area `where`, as they are now:
    what "was there when the run began" is judged against (a time can be set back; a content hash cannot be faked)."""
    return {d + f.name: _hash(f) for d in DEPENDENCIES for f in sorted(Path(where, d).glob('*')) if f.is_file()}


def record(where, run_dir):
    """Write the snapshot of the work area `where` into the run's folder; the path of the file."""
    path = Path(run_dir) / 'deps.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, json.dumps(snapshot(where)))
    return str(path)


def written(rel, where, ctx):
    """The sentence that refuses the file `rel` of the work tree `where`, or '': it is not in the commit the run began
    at as it is now (made or changed in this run); or git ignores it, and it is no file of a dependency folder with
    the content it had when the run began (the names and hashes the launcher recorded). The ignore rules are the run's
    own, so a run that changed an ignore file is trusted with none."""
    from sfk.common import run

    def git(*a):
        return run(['git', '-C', where, *a]).returncode

    since = ctx['launch']
    if git('check-ignore', '-q', rel) == 0:
        moved = (
            git('diff', '--quiet', since, '--', '.gitignore', '*/.gitignore') != 0
            or git('ls-files', '-o', '--error-unmatch', '--exclude-standard', '--', '.gitignore', '*/.gitignore') == 0
        )
        ok = (
            rel.startswith(DEPENDENCIES)
            and not moved
            and _snapshot(ctx['deps']).get(rel) == _hash(os.path.join(where, rel))
        )
        return '' if ok else IGNORED
    return (
        WROTE if git('cat-file', '-e', since + ':' + rel) != 0 or git('diff', '--quiet', since, '--', rel) != 0 else ''
    )


def _say(argv, key, deploy, hidden=()):
    """The sentence for a name on the list: with what holds the release command when the list says (the way out too,
    when that is a file), else the plain one. A file the owner agreed to hide is said to be hidden, not to hold a
    release word: the project's own checks run it in the full copy."""
    if key == GRAPH:
        return GRAPH_SAY % ' '.join(argv[:3])
    for n in deploy:
        k, origin, word = (n[len(BECAUSE) :].split('\t') + ['', ''])[:3] if n.startswith(BECAUSE) else ('', '', '')
        if k and k.lower() == key.lower() and origin[5:] in hidden:
            return HIDDEN_SAY % (' '.join(argv[:3]), origin[5:])
        if k and k.lower() == key.lower():
            return SAY_WHY % (' '.join(argv[:3]), _what(origin), word) + WAY_OUT * origin.startswith('file:')
    return SAY % ' '.join(argv[:3])


def _installs(argv):
    """Whether a command runs the lifecycle scripts of packages, which can be turned off."""
    name = os.path.basename(argv[0]).lower()
    return name in runners.RUNNERS and runners.installs(name, argv[1:])


def refusal(argv, raw, reads, cwd, ctx):
    """The sentence that refuses a command that runs a listed name, a file this run made or changed, or goes round
    them, or ''."""
    base, names = ctx['worktree'] or ctx['root'] or cwd, {n.lower() for n in ctx['deploy_names']}
    cut = [n for n in names if n.startswith(INCOMPLETE)]
    for here in runners.exec_folders(raw, cwd, base, names) or [cwd]:  # (`npm exec -w x -- cmd` runs in x)
        for k in keys(argv, here, base, names):
            if k.lower() in names or k == GRAPH:
                return _say(argv, k, ctx['deploy_names'], ctx['hidden']) + WAY_SCRIPTS * _installs(argv)
            if cut:
                return said(cut)[0]
    if why := bypass(argv, raw, cwd):
        return why
    if (k := script_of(argv)) and k in ctx['scripts_no']:
        return NOT_CHECK % ' '.join(argv[:3])
    if (k or _installs(argv)) and (why := edited(argv, k, ctx)):
        return why
    nested = [n[len(NESTED) :] for n in names if n.startswith(NESTED)]
    hid = [h.lower() for h in ctx['hidden'] if h != '?']
    no = dict(x.split('\t', 1) for x in ctx.get('files_no', ()) if '\t' in x)
    typed = list(raw)
    inner, into, workspaces = launched(
        argv
    )  # `pnpm exec tsx file`, `yarn node file`, `npx tsx file`: the file is tsx's
    if inner:
        argv = raw = inner
        cwd = os.path.join(cwd, into) if into else cwd
    given = []
    name0 = os.path.basename(argv[0]).lower()
    if name0 in ('pytest', 'py.test', 'unittest') or (
        name0.startswith('python')
        and '-m' in argv
        and argv[argv.index('-m') + 1 : argv.index('-m') + 2] in (['pytest'], ['unittest'])
    ):  # a folder given to a test runner: what is hidden under it is not run either
        given = [(os.path.normpath(os.path.join(cwd, a.split('::')[0])), 2) for a in argv[1:] if not a.startswith('-')]
    for p, run in given + [(x, 1) for x in files_run(raw, argv, reads, cwd)] + discovered(argv, cwd):
        module, p = p.startswith('-m'), p.removeprefix('-m')
        rel = os.path.relpath(p, base)
        if rel.startswith('..') and not (
            real := os.path.relpath(os.path.realpath(p), os.path.realpath(base))
        ).startswith('..'):
            rel = real  # the same file by its real name (a work area reached through a link, as a Mac's /var is)
        if (
            rel.startswith('..')
            and ctx['root']
            and os.path.realpath(p).startswith(os.path.realpath(ctx['root']) + os.sep)
        ):
            return (
                OUTSIDE % rel
            )  # the project's own checkout above the work area: its scripts are not the agent's to run
        if run == 1 and os.path.realpath(p) in ctx.get('wrote', ()):
            if sentence := codeok.own_script(WRITTEN_AND_RUN, typed, ctx, rel):
                return sentence
        if rel.startswith('..') and run and not module and not os.path.isdir(p) and (why := far(p, ctx, cwd)):
            return why
        if run == 1 and rel.startswith('..') and not module and p.endswith(codeok.OUTSIDE_EXT) and os.path.isfile(p):
            from . import reads

            if why := codeok.outside_script(p, ctx, typed, (ctx.get('kit') or '', *reads.SYSTEM)):
                return why
        key = _key(rel).lower()
        if (
            run
            and (key in hid or any(h.endswith('/') and key.startswith(h) for h in hid))
            and 'file:' + key not in names
            and 'file:' + os.path.basename(key) not in names
        ):  # (a deploy name says it in its own, fuller words below)
            return HIDDEN_RUN % key  # a file left out of the work area is not run by an interpreter either
        if run and not module and p.endswith(PROGRAM_EXT) and not rel.startswith('..') and os.path.isfile(p):
            from freshstart.deploysigns import KUBE, VERB  # not at the top: that module reads the core

            if m := VERB.search(text := _text(Path(p))) or KUBE.search(text) or LANDS.search(text):
                return HOLDS % (os.path.basename(p)[:40], ' '.join(m.group(0).split())[:40])
        by_suffix = [v for k, v in no.items() if workspaces and k.endswith('/' + key)]  # a workspace's own folder
        if run and (key in no or by_suffix):
            return NOT_CHECK_FILE % (key, no.get(key) or by_suffix[0])
        if (
            run and (os.path.isdir(p) or p.endswith('/') or run == 2) and not rel.startswith('..')
        ):  # a folder: what is in it
            low = key.rstrip('/') + '/'
            under = [k for k in (*hid, *no) if k.startswith(low)]
            if under:
                return HIDDEN_RUN % under[0] if under[0] in hid else NOT_CHECK_FILE % (under[0], no[under[0]])
            deploy = [n[5:] for n in names if n.startswith('file:') and '/' in n and n[5:].startswith(low)]
            if deploy and run != 2:  # (a test runner's folder: the project's test files run, whatever words they hold)
                return _say(argv, 'file:' + deploy[0], ctx['deploy_names'], ctx['hidden'])
        if run == 2 and not os.path.exists(p):
            continue  # (a word given to a test runner that names no path)
        if rel.startswith('..') or (module and not os.path.isfile(p)) or os.path.isdir(p):
            continue  # (a file that is not there yet is one this very command is making)
        if cut and run:
            return said(cut)[0]
        for r in (rel, os.path.relpath(os.path.realpath(p), os.path.realpath(base))):  # as typed, and as it really is
            r = _key(r).lower()
            if r.startswith('..'):
                continue
            if r.startswith('.factory/'):
                return OWN % r
            if not run:
                continue  # a runner's own discovery: the project's test files run, whatever words they hold
            top = 'file:' + os.path.basename(r)
            if 'file:' + r in names or top in {n for n in names if '/' not in n}:
                return _say(argv, 'file:' + r if 'file:' + r in names else top, ctx['deploy_names'], ctx['hidden'])
            if UNREAD + r in names:
                return UNREAD_SAY
            if any(r.startswith(d + '/') for d in nested):
                return NESTED_SAY
        if run == 1 and ctx['launch'] and (why := written(rel, base, ctx)):  # (a test runner takes a file in)
            if sentence := codeok.own_script(why, typed, ctx, rel):
                return sentence
    return ''
