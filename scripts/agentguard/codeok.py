"""The kinds of code the guard refuses in practice mode, turned on by name in `agent_code_guard`, and the sentence of
each refusal. A kind is a way for an agent to run code the guard cannot read: `inline` (a program written on the command
line), `own-script` (a script the task wrote, run by an interpreter), `loader` (a tool's option that loads a file the
task wrote), `container` (a container run) and `outside-script` (a Python or Node script from outside the work area).
The commands the owner declared (`test_cmd`, a gate's command and the like) are never refused by these rules."""

import os
import re
import shlex
import sys

from hostos import account

KINDS = ('inline', 'own-script', 'loader', 'container', 'outside-script')
# what an owner's message holds: no backticks, no command, no settings edit
WAY = 'Ask for the name %s to be removed from agent_code_guard, or use real mode, where the agent runs in a container'


def guarded(ctx, kind):
    """Is `kind` turned on in the project's `agent_code_guard`?"""
    return kind in (ctx.get('code_guard') or ())


def say(kind, clause):
    """The sentence of a refusal: what it refuses and why (`clause`), then the name to have removed, and real mode."""
    return '%s. %s' % (clause.rstrip('. '), WAY % kind)


def _norm(text):
    """The words of a command with the quotes read, so a declared `python3 -c "print(1)"` and the typed words match."""
    try:
        return ' '.join(shlex.split(str(text)))
    except ValueError:
        return ' '.join(str(text).split())


def _parts(text):
    """The simple commands of a command line, split at `&&`, `||`, `;` and `|` outside quotes."""
    lex = shlex.shlex(text, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ''
    try:
        words = list(lex)
    except ValueError:
        return [text]
    out, cur = [], []
    for w in words:
        if w and set(w) <= set(';&|\n'):
            out.append(cur)
            cur = []
        else:
            cur.append(w)
    out.append(cur)
    return [' '.join(c) for c in out if c]


def declared_commands(cfg):
    """The simple commands the owner declared as the project's checks: `test_cmd`, `fast_check_cmd`, `format_cmd`,
    `grade_setup_cmd`, each gate's `cmd` and `setup_cmd`, each `project_checks` entry, split at `&&`, `||`, `;`, `|`."""
    texts = [cfg.get(k) for k in ('test_cmd', 'fast_check_cmd', 'format_cmd', 'grade_setup_cmd')]
    texts += [g.get(k) for g in cfg.get('gates') or [] for k in ('cmd', 'setup_cmd')]
    texts += list(cfg.get('project_checks') or [])
    parts = (p for t in texts if t for p in _parts(str(t)))
    return sorted({_norm(p) for p in parts if _norm(p)})


def declared(words, ctx, rel=''):
    """Is the command `words` one the owner declared? The same text, or a declared command (with the file it runs,
    `rel`, among its words) followed by words that are no option: `python3 tests/run_all.py x`, not `pytest -p plugin`,
    and not `node` declared and `node src/mine.js` typed (the file is not the declared one's)."""
    typed = _norm(' '.join(words))
    for d in ctx.get('declared') or ():
        if typed == d:
            return True
        rest = typed[len(d) :].split()
        if typed.startswith(d + ' ') and rel and rel in d.split() and not any(w.startswith('-') for w in rest):
            return True
    return False


def own_script(sentence, words, ctx, rel):
    """The sentence for a script the task wrote, run by an interpreter (`sentence` is the guard's own verdict), with the
    way out added; '' when `own-script` is not turned on or the command is one the owner declared."""
    if not guarded(ctx, 'own-script') or declared(words, ctx, rel):
        return ''
    return say('own-script', sentence)


HOME_SAY = (
    "a folder of the owner's home (%s) is not entered: the files an agent needs are in its work area. Real mode, where "
    'the agent runs in a container, has no such limit'
)
ARCHIVE_SAY = (
    'an archive this task wrote (%s) is not unpacked into the work area: it could hold a git link. Real mode, where '
    'the agent runs in a container, has no such limit'
)
NO_HOME = "the owner's home folder is not judged here: the password database has no entry for this user"
ARCHIVES = re.compile(r'(?i)\.(?:tar|tgz|tbz2?|txz|zip|7z|cpio)(?:\.(?:gz|bz2|xz|zst))?$')


def owner_home():
    """The owner's home folder as the password database has it, by its real path; '' when there is no entry (a run as
    another user, a container) or no such database (Windows): then the rule that judges it is off."""
    return account.home()


def in_home(target, ctx, areas):
    """The sentence for a folder `target` (a real path) that is the owner's home or under it and is none of the places
    an agent works (`areas`: its work area, run folder, temp folders, the kit); '' otherwise."""
    home = ctx.get('owner_home') or ''
    if not home or not target:
        return ''
    fold = (lambda t: t.lower()) if sys.platform == 'darwin' else (lambda t: t)  # a Mac's disk does not tell case apart
    under = lambda d: fold(target) == fold(d) or fold(target).startswith(fold(d).rstrip('/') + '/')  # noqa: E731
    return HOME_SAY % target if under(home) and not any(under(d) for d in areas if d) else ''


def git_part(path):
    """Whether a path has a `.git` in it, in any case (a Mac's disk does not tell `.GIT` from `.git`)."""
    return any(part.lower() == '.git' for part in re.split(r'[\\/]+', str(path)))


def archives(name, args):
    """The archives a command unpacks (`tar -x`, `unzip`, `7z x`, `cpio -i`): the words that name one; [] for any other
    command and for one that only lists."""
    words = [a for a in args if not a.startswith('-')] if name != 'tar' else list(args)
    listing = (
        name == 'tar' and not any(re.fullmatch(r'-?[a-zA-Z]*x[a-zA-Z]*', a) or a == '--extract' for a in args)
    ) or (name == 'unzip' and any(a in ('-l', '-v', '-t', '-Z') for a in args))
    if name not in ('tar', 'unzip', '7z', '7za', '7zr', 'bsdtar', 'cpio') or listing:
        return []
    return [w for w in words if ARCHIVES.search(w)]


def unpack_to(name, args, cwd):
    """The folder an unpacking command writes into (relative words read against `cwd`): the folder a tar `-C` or
    `--directory`, an unzip `-d`, a 7z `-o` names, else `cwd` itself. The last one named wins."""
    where = None
    for i, a in enumerate(args):
        if name in ('tar', 'bsdtar') and a in ('-C', '--directory') and i + 1 < len(args):
            where = args[i + 1]
        elif name in ('tar', 'bsdtar') and a.startswith('--directory='):
            where = a[len('--directory=') :]
        elif name in ('tar', 'bsdtar') and re.fullmatch(r'-[a-zA-Z]*C[a-zA-Z]*', a) and i + 1 < len(args):
            where = args[i + 1]
        elif name == 'unzip' and a == '-d' and i + 1 < len(args):
            where = args[i + 1]
        elif name.startswith('7z') and a.startswith('-o') and len(a) > 2:
            where = a[2:]
        elif name == 'cpio' and a == '-D' and i + 1 < len(args):
            where = args[i + 1]
    return os.path.normpath(os.path.join(cwd, where)) if where else cwd


OUTSIDE_EXT = ('.py', '.js', '.mjs', '.cjs', '.ts', '.mts', '.cts', '.rb', '.pl', '.php')  # programs of an interpreter


def outside_script(path, ctx, words, own):
    """The sentence for a program of an interpreter that lies outside the work area (`own`: the kit's folder and the
    system's, never judged), when `outside-script` is turned on and the command is not one the owner declared."""
    real = os.path.realpath(path)
    if (
        not guarded(ctx, 'outside-script')
        or declared(words, ctx, '')
        or any(d and (real == d or real.startswith(d.rstrip('/') + '/')) for d in own)
    ):
        return ''
    return say(
        'outside-script',
        'a program from outside the work area (%s) is not run in practice mode' % os.path.basename(real)[:40],
    )


# --- inline programs (KI-1, kind `inline`)
CODE = {  # interpreter -> the options that give it a program on the command line (matched before its first file)
    'python': r'-[a-zA-Z]*c',
    'perl': r'-[a-zA-Z]*[eE]',
    'ruby': r'-[a-zA-Z]*e',
    'node': r'-[ep]|--eval|--print',
    'php': r'-[rBREF]',
    'lua': r'-e',
    'bun': r'-e|-p|--eval|--print',
    'tsx': r'-e|-p|--eval|--print',
    'ts-node': r'-e|-p|--eval|--print|-pe',
    'rscript': r'-e',
    'r': r'-e',
    'julia': r'-e|-E|--eval|--print',
    'groovy': r'-e',
    'osascript': r'-e',
    'gawk': r'-e|--source|--exec',
    'expect': r'-c',
    'gdb': r'-ex|--ex|-iex|-x|--command',
    'script': r'-[a-zA-Z]*c|--command',
    'vim': r'-c|--cmd|-S|\+.*',
    'emacs': r'--eval|--funcall|-f|--load|-l|--batch',
}
ALIAS = {
    'python3': 'python',
    'nodejs': 'node',
    'vi': 'vim',
    'nvim': 'vim',
    'ex': 'vim',
    'view': 'vim',
    'pypy': 'python',
}
BARE = ('python', 'perl', 'ruby', 'node', 'php', 'lua', 'bun', 'tsx', 'ts-node', 'rscript', 'julia', 'deno', 'tclsh')
AWK_CALLS = re.compile(r'system\s*\(|\|\s*&?\s*"|"\s*\|\s*getline|\|\s*getline|@load|\|&')
SED_EXEC = re.compile(
    r'(?:^|[;{}\n])\s*(?:\d+|\$|/[^/]*/)?\s*e(?:\s|$)|\bs(.)(?:(?!\1).)*\1(?:(?!\1).)*\1[a-zA-Z0-9]*e'
)
SQL_SHELL = re.compile(r'\.(?:shell|system)\b')


def _family(name):
    n = os.path.basename(name).lower()
    if n in ALIAS or n in CODE or n in BARE or n in ('sqlite3', 'awk', 'gawk', 'mawk', 'sed'):
        return ALIAS.get(n, n)  # a name that ends in a digit and is itself the tool (`sqlite3`)
    return ALIAS.get(re.sub(r'[\d.]+$', '', n), re.sub(r'[\d.]+$', '', n))


VALUES = {  # interpreter -> the options that take the next word as their value (an option not here takes none)
    'node': set(
        '-r --require --import --loader --experimental-loader --conditions -C --title --input-type --stack-size '
        '--max-old-space-size --max-semi-space-size --inspect-port --env-file --disable-warning --redirect-warnings '
        '--icu-data-dir --openssl-config --diagnostic-dir --report-dir --heap-prof-dir --cpu-prof-dir --watch-path '
        '--test-reporter-destination --experimental-sea-config --snapshot-blob --tls-keylog '
        '--trace-event-file-pattern'.split()
    ),
    'php': {'-c', '-d', '-z'},
    'bun': set('--cwd -c --config --preload -r --tsconfig-override --define -d --loader --env-file'.split()),
    'tsx': {'-r', '--require', '--import', '--tsconfig', '--env-file'},
    'ts-node': {'-r', '--require', '-P', '--project', '-T', '--transpile-only-x', '--compiler', '--cwd'},
    'julia': set('-J --sysimage -p --procs -L --load -t --threads -C --cpu-target -H --home'.split()),
    'lua': {'-l'},
    'python': {'--check-hash-based-pycs'},
    'ruby': set('--disable --enable --encoding --external-encoding --internal-encoding --backtrace-limit'.split()),
}  # fmt: skip
FILE_LIKE = re.compile(r'[/\\]|\.\w+$')  # a word that names a file
SCRIPT_NAME = re.compile(
    r'\.(?:[cm]?js|[cm]?ts|[jt]sx)$'
)  # the entry of node: a path alone is no entry (`--report-dir ./r`)
NO_STOP = frozenset(('script', 'gdb', 'vim', 'emacs'))  # tools whose options may come after the file they open


def _cluster(fam, a):
    """For a cluster of short options (`-le`, `-qc`, `-Ic`): 'code' when a letter of it gives the program, 'stop' when
    the rest is a module or a script, 'value' when the next word is a value of its option, '' otherwise."""
    letters = a[1:]
    for n, ch in enumerate(letters):
        rest = letters[n + 1 :]
        if fam == 'python':
            if ch == 'c':
                return 'code'
            if ch == 'm':
                return 'stop'
            if ch in 'WX':
                return '' if rest else 'value'
        elif fam == 'perl':
            if ch in 'eE':
                return 'code'
            if ch in 'IMmxiFCdDV':
                return '' if rest or ch != 'I' else 'value'
        elif fam == 'ruby':
            if ch == 'e':
                return 'code'
            if ch in 'IrCE':
                return '' if rest else 'value'
            if ch in 'xWKT':
                return ''
    return ''


FILE_MODULES = ('cProfile', 'profile', 'trace', 'pdb', 'runpy')  # `python -m` modules that run the file they are given
TEXT_MODULES = ('timeit', 'code')  # and those that run text: a statement, a console


def module_of(args):
    """(the module `python -m` runs, the index of the word after it) for `-m mod` and `-mmod`; ('', 0) for none."""
    for i, a in enumerate(args):
        if a == '-m' and i + 1 < len(args):
            return args[i + 1], i + 2
        if a[:2] == '-m' and a[2:3].isalpha():
            return a[2:], i + 1
        if not a.startswith('-'):
            break  # a script: the rest are its own words
    return '', 0


def inline(argv, line):
    """What kind of program an agent writes on the command line in `argv` (`python3 -c`, `perl -e`, `node -e`, awk's
    system call, a program given on the input of an interpreter), or ''; `line` is the whole command line."""
    if not argv:
        return ''
    fam, rest = _family(argv[0]), list(argv[1:])
    if fam in ('awk', 'gawk', 'mawk'):
        programs = [a for a in rest if not a.startswith('-')][:1]
        if fam == 'gawk' and any(re.fullmatch(CODE['gawk'], a) for a in rest):
            return 'a program written on the command line (%s)' % argv[0]
        return 'an awk program that runs a command' if programs and AWK_CALLS.search(programs[0]) else ''
    if fam == 'sed':
        scripts = [a for a in rest if not a.startswith('-')][:1] + [
            rest[i + 1] for i, a in enumerate(rest[:-1]) if a == '-e'
        ]
        return 'a sed program that runs a command' if any(SED_EXEC.search(x) for x in scripts) else ''
    if fam == 'deno' and (rest[:1] == ['eval'] or rest[:1] == ['repl'] or (rest[:1] == ['run'] and '-' in rest[1:])):
        return 'a program written on the command line (deno %s)' % rest[0]
    if fam == 'sqlite3' and SQL_SHELL.search(line):
        return 'a database command that runs a program (sqlite3)'
    if fam == 'python' and module_of(rest)[0] in TEXT_MODULES:
        return 'a program written on the command line (python -m %s)' % module_of(rest)[0]
    pattern = CODE.get(fam)
    if pattern:
        skip = False
        for i, a in enumerate(rest):
            if skip:
                skip = False
            elif a.startswith('-') and a != '-':
                if fam in ('python', 'perl', 'ruby') and not a.startswith('--'):
                    verdict = _cluster(fam, a)
                    if verdict == 'code':
                        return 'a program written on the command line (%s %s)' % (os.path.basename(argv[0]), a)
                    if verdict == 'stop':
                        break  # a module's own options are the module's
                    skip = verdict == 'value'
                elif re.match(pattern, a):
                    return 'a program written on the command line (%s %s)' % (os.path.basename(argv[0]), a)
                else:
                    skip = a in VALUES.get(fam, ()) or (
                        fam == 'node'  # a long option of node that is not known, and a word after it that names no file
                        and a.startswith('--')
                        and '=' not in a
                        and i + 1 < len(rest)
                        and not rest[i + 1].startswith('-')
                        and not SCRIPT_NAME.search(rest[i + 1])
                        and not os.path.exists(rest[i + 1])
                    )
            elif fam == 'vim' and a.startswith('+'):
                if re.match(pattern, a):
                    return 'a program written on the command line (%s %s)' % (os.path.basename(argv[0]), a)
            elif fam not in NO_STOP:
                break  # the first word that is no option is the script or the entry: the rest are its own
    if (
        fam in BARE
        and not any(a in ('-V', '--version', '--help', '-h') for a in rest)
        and not any(a for a in rest if not a.startswith('-') or a == '-')
    ):
        fed = re.search(r'\||<<|<', line)
        if fed or '-' in rest:
            return 'a program given to %s on its input' % os.path.basename(argv[0])
    if fam in BARE and rest[:1] == ['-']:
        return 'a program given to %s on its input' % os.path.basename(argv[0])
    return ''


LAUNCHERS = frozenset(
    'docker podman nerdctl kubectl yarn pipenv poetry uv uvx pipx conda npx pnpm pnpx bunx hatch pdm rye'.split()
)


def inline_refusal(argv, line, ctx, words):
    """The sentence for an inline program when `inline` is turned on and the command is not one the owner declared
    (judged with no file: a prefix of a declared command lets no option through)."""
    if not guarded(ctx, 'inline') or declared(words, ctx, ''):
        return ''
    first = os.path.basename(argv[0]).lower() if argv else ''
    starts = [argv[i:] for i in range(len(argv) if first in LAUNCHERS | WRAPPERS else 1)]  # a command handed on
    if not (kind := next((k for a in starts if (k := inline(a, line))), '')):
        return ''
    return say('inline', '%s is not run in practice mode: its text shows nothing of what it does' % kind)


# --- container runs (KI-1, kind `container`)
RUNNERS = ('docker', 'podman', 'podman-remote', 'nerdctl')
RUNS = (
    frozenset(  # verbs that start a program (`pod create`, `service create`, `kube play`, `model run`, `stack deploy`)
        'run exec start create build up restart play watch bake debug deploy ssh'.split()
    )
)
READS = frozenset(  # verbs that run nothing: they look, copy, stop, remove or name
    'ps ls list images logs inspect version info stats top port events diff history pull push search login logout tag '
    'save wait stop kill rm rmi pause unpause rename update cp load import attach commit export df prune'.split()
)
NOT_RUNS = frozenset(
    'volume network secret config context plugin manifest trust'.split()
)  # none of them runs a program
GROUPS = frozenset(
    'container image buildx builder pod kube machine model sandbox service stack system node swarm'.split()
)
COMPOSE_RUNS = frozenset('run exec up start restart create build watch'.split())
COMPOSE_READS = frozenset(
    'ps logs ls config images top port events version pull push kill rm stop down pause unpause cp convert'.split()
)
WRAPPERS = frozenset(
    'timeout nice ionice flock taskset stdbuf time command exec busybox env setarch prlimit chrt strace ltrace sudo '
    'doas nohup setsid xargs watch eatmydata fakeroot unbuffer'.split()
)
GLOBAL_VALUE = frozenset(
    '-H --host -c --context --config -l --log-level --tlscacert --tlscert --tlskey --url -n --namespace --address -a '
    '--connection --root --runroot --storage-driver --identity --cgroup-manager --snapshotter --data-root '
    '--tmpdir --hooks-dir --conmon --runtime --events-backend --imagestore --module --network-cmd-path --storage-opt '
    '--cdi-spec-dir --out --registries-conf --runtime-flag --ssh --hosts-dir --cni-netconfpath --host-gateway-ip '
    '--bridge-ip --builder'.split()
)
NO_VALUE = frozenset('-r --remote -D --debug --tls --tlsverify -h --help -v --version --noheading --syslog'.split())
COMPOSE_VALUE = frozenset('-f --file -p --project-name --profile --env-file --project-directory --ansi'.split())
OTHER_RUNNERS = {  # tool -> the verbs that run something ('' = it runs whatever it is given)
    'kubectl': {'run', 'exec', 'debug', 'attach'},
    'minikube': {'ssh'},
    'buildah': {'run', 'bud', 'build'},
    'ctr': {'run', 'exec', 'task', 'tasks'},
    'crictl': {'exec', 'run', 'runp'},
    'runc': {'run', 'exec', 'start'},
    'crun': {'run', 'exec', 'start'},
    'vagrant': {'up', 'ssh', 'provision'},
    'multipass': {'exec', 'shell', 'launch', 'start'},
    'systemd-nspawn': '', 'chroot': '', 'unshare': '', 'nsenter': '', 'firejail': '', 'bwrap': '',
}  # fmt: skip


def _word_after_options(rest, values):
    skip = False
    for a in rest:
        if skip:
            skip = False
        elif a.startswith('-'):
            skip = a in values
        else:
            return a
    return ''


def _container_run(argv):
    """What kind of container run `argv` starts (`docker run`, `exec`, `build`, `compose run`, `apptainer exec`,
    `limactl shell`, `colima ssh`, `devcontainer up`, `act`, `kubectl exec`, `chroot`), or ''; the reading verbs
    (`ps`, `images`, `logs`, `inspect`, `version`) run nothing."""
    if not argv:
        return ''
    name, rest = os.path.basename(argv[0]).lower(), list(argv[1:])
    if name == 'docker-compose':
        name, rest = 'docker', ['compose'] + rest
    if name in RUNNERS:
        words, skip, compose, loose = [], False, False, False
        for a in rest:
            if skip:
                skip = False
            elif a.startswith('-'):
                skip = a in (COMPOSE_VALUE if compose else GLOBAL_VALUE) and '=' not in a
                loose = loose or not (skip or '=' in a or a in NO_VALUE or a in COMPOSE_VALUE)  # an option not known
            else:
                words.append(a)
                compose = compose or a == 'compose'
        known = RUNS | READS | GROUPS | NOT_RUNS | {'compose'}
        if loose:  # an option nobody listed may take a word as its value: every later word may be the verb
            hit = next((n for n, w in enumerate(words) if w in RUNS and not (n and words[n - 1] in NOT_RUNS)), None)
            return '' if hit is None else '%s %s' % (name, ' '.join(words[: hit + 1]))
        for n, w in enumerate(words):  # a word that is no verb is the value of an option or a name: it is passed over
            if w not in known:
                continue
            after = words[n + 1 :]
            if w == 'compose':
                sub = next((x for x in after if x in COMPOSE_RUNS | COMPOSE_READS), '')
                return '%s compose %s' % (name, sub) if sub in COMPOSE_RUNS else ''
            if w in GROUPS:
                sub = next((x for x in after if x in RUNS | READS), '')
                return '%s %s %s' % (name, w, sub) if sub in RUNS else ''
            return '%s %s' % (name, w) if w in RUNS else ''
        return ''
    if name in OTHER_RUNNERS:
        verbs = OTHER_RUNNERS[name]
        if not verbs:
            return '' if any(a in ('--help', '-h', '--version') for a in rest) else name
        word = _word_after_options(rest, frozenset(('-n', '--namespace', '-c', '--context', '--kubeconfig')))
        return '%s %s' % (name, word) if word in verbs else ''
    if name in ('apptainer', 'singularity'):
        word = next((a for a in rest if not a.startswith('-')), '')
        return '%s %s' % (name, word) if word in ('exec', 'run', 'shell', 'build', 'test', 'instance', 'oci') else ''
    if name == 'lima':
        return '' if not rest or rest[0] in ('--version', '--help', '-h', 'help') else 'lima'  # `lima ls` runs ls
    if name == 'limactl':
        word = next((a for a in rest if not a.startswith('-')), '')
        return 'limactl %s' % word if word in ('shell', 'start', 'create') else ''
    if name == 'colima':
        word = next((a for a in rest if not a.startswith('-')), '')
        return 'colima %s' % word if word in ('ssh', 'start', 'nerdctl', 'exec') else ''
    if name == 'devcontainer':
        word = next((a for a in rest if not a.startswith('-')), '')
        return 'devcontainer %s' % word if word in ('up', 'exec', 'build', 'run-user-commands') else ''
    if name == 'act':
        return '' if any(a in ('-l', '--list', '--version', '-h', '--help') for a in rest) else 'act'
    return ''


def container_run(argv):
    """What kind of container run `argv` starts, also behind a wrapper (`timeout 5 chroot . ls`, `nice docker run x`,
    `env -S "chroot . ls"`): every word after a wrapper word is tried as the start of the real command."""
    if not argv:
        return ''
    if found := _container_run(argv):
        return found
    for i, word in enumerate(argv):
        if os.path.basename(word).lower() not in WRAPPERS:
            continue
        for later in argv[i + 1 :]:
            tail = argv[argv.index(later, i + 1) :]
            if found := _container_run(tail):
                return found
            if ' ' in later:  # `env -S "chroot . ls"`: one word that holds a command line
                try:
                    if found := _container_run(shlex.split(later)):
                        return found
                except ValueError:
                    pass
    return ''


def container_refusal(argv, ctx, words):
    """The sentence for a container run when `container` is turned on and the command is not one the owner declared."""
    if not guarded(ctx, 'container') or not (kind := container_run(argv)) or declared(words, ctx, ''):
        return ''
    return say(
        'container', '%s is not run in practice mode: the program it starts shows nothing of what it does' % kind
    )


def kind_problems(cfg):
    """['agent_code_guard names X, which is no kind'] for each name of the list that is none of `KINDS` (a typo would
    turn a guard off without a word)."""
    names = cfg.get('agent_code_guard') or []
    return [
        'agent_code_guard names %r, which is not a kind (%s)' % (n, ', '.join(KINDS))
        for n in names
        if str(n) not in KINDS
    ]
