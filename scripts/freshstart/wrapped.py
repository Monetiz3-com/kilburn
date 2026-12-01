"""freshstart.wrapped: how a command is found inside the programs and shell words that only carry it: `sudo`, `env`,
`timeout`, `nice`, `xargs`, `stdbuf`, `ionice`, `flock`, `watch`, `chroot`, `busybox`, a shell's `-c` (with any other
letter of its flags: `-lc`, `-ec`), a shell keyword or a brace group in front of it, and `$'...'` quoting. The guard
(`sfk.hook`) asks `unwrap` for the command that runs, `shell_c` for the text a shell is told to run, and `decode` for
a line with its `$'...'` words undone; it judges what they return.

What it covers: those forms, nested, with their options. What it does not: a command reached through a substitution,
a variable, a here-document piped to a shell, a link or copy of the program under another name, `find -exec`, a git
alias or an interpreter's one-liner (made harder, not closed: the sandbox and the owner's permissions are the authority
there), and a wrapper this list does not name."""

import codecs
import functools
import os
import re
import shlex

from freshstart import deny

WRAPPERS = {
    *'sudo env command nohup time exec nice xargs builtin timeout stdbuf ionice flock watch chroot busybox'.split(),
    *'corepack doas parallel strace systemd-run setsid ssh-agent screen'.split(),
}
KEYWORDS = {'{', 'if', 'then', 'do', 'else', 'elif', 'while', 'until', '!', 'coproc'}
SHELLS = ('sh', 'bash', 'zsh', 'dash', 'ksh')
VALUES = dict(
    sudo='ugphCDRTU',
    env='uC',
    timeout='ks',
    nice='n',
    xargs='nILPsdEa',
    ionice='cnp',
    flock='wE',
    watch='ndw',
    exec='a',
    doas='uC',
    parallel='jnSaNdI',
    strace='aeopsuEPOSbIXU',
    screen='St',
    **{'systemd-run': 'pEHMuc', 'ssh-agent': 'atEPs'},
)  # the options that take the next word as their value
FIRST = {
    'timeout',
    'flock',
    'chroot',
}  # a word after the options that is no part of the command: a time, a file, a folder
TMUX = 'new new-session new-window neww split-window splitw send-keys run-shell run respawn-pane respawn-window'.split()
# the package runners: the words that only lead to the command, by runner, the options that take a value or none (any
# other option is judged both ways: its next word is its value, or it is not), and the package names that give a program
LEAD = dict(
    npx='', pnpx='', bunx='', uvx='', node='', nodejs='', npm='exec x', pnpm='exec dlx x run',
    yarn='exec dlx run workspace workspaces foreach node', bun='x run', deno='run x', uv='run tool', pipx='run',
    poetry='run', bundle='exec', pdm='run', hatch='run', rye='run', mise='exec x', asdf='exec', direnv='exec',
)  # fmt: skip
RUNVAL = '-p --package -F --filter -C --dir --cwd --prefix --from --with --python --spec --registry --cache --userconfig --index-url --config --workspace'.split()  # noqa: E501
RUNBOOL = '-y --yes --no --no-install --ignore-existing -q --quiet --silent --recursive -A --all'.split()
PKGBIN = {
    'aws-cdk': 'cdk', 'awscli': 'aws', 'aws-cli': 'aws', 'aws-sam-cli': 'sam', 'azure-cli': 'az',
    'firebase-tools': 'firebase', 'netlify-cli': 'netlify', '@openai/codex': 'codex', 'claude-code': 'claude',
    '@anthropic-ai/claude-code': 'claude', 'samcli': 'sam', 'gsutil': 'gsutil', '@aws-amplify/cli': 'amplify',
    'cdktf-cli': 'cdktf', '@changesets/cli': 'changeset', '@vscode/vsce': 'vsce', 'eas-cli': 'eas',
}  # fmt: skip
MODULES = {'awscli': 'aws', 'samcli': 'sam', 'azure.cli': 'az', 'gsutil': 'gsutil', 'twine': 'twine'}
EXEC = ('-exec', '-execdir', '-ok', '-okdir')
FINDOPS = ('-o', '-a', '-or', '-and', '-not')  # what stands between two `find` clauses
XLONG = ('--arg-file', '--max-args', '--max-procs', '--max-lines', '--max-chars', '--delimiter', '--process-slot-var')
QUOTED = re.compile(r"\$'((?:[^'\\]|\\.)*)'")


def decode(text):
    """`text` with each `$'...'` word written as the plain quoted word the shell makes of it."""
    return QUOTED.sub(lambda m: shlex.quote(codecs.decode(m.group(1), 'unicode_escape')), text)


def shell_c(args):
    """The text a shell is told to run (`-c`, or any flags holding a `c`: `-lc`, `-ec`), or None."""
    for i, a in enumerate(args[:-1]):
        if re.fullmatch(r'-[a-zA-Z]*c[a-zA-Z]*', a):
            return args[i + 1]
    return None


def _text(name, args):
    """What `su -c`, `script -c` or `tmux new|send-keys|run-shell` is told to run, or ''."""
    if name != 'tmux':
        return shell_c(args) or ''
    if sub := [a for a in args if a in TMUX]:  # a tmux command: its words, after the options and their values
        rest = args[args.index(sub[0]) + 1 :]
        return ' '.join(
            a
            for i, a in enumerate(rest)
            if a[:1] != '-' and not (i and rest[i - 1] in '-s -n -t -c -x -y -e -F'.split())
        )
    return ''


def _bin(spec):
    """The program a package spec (`aws-cdk@2`, `npm:aws-cdk`, `@scope/pkg`, a path under `node_modules`) gives."""
    spec = re.sub(r'^(?:npm|jsr):', '', spec)
    m = re.search(r'node_modules/(?:\.bin/([^/]+)|(@[^/]+/[^/]+|[^/]+)/)', spec)
    pkg = (m and (m[1] or m[2])) or (re.match(r'@[^/@]+/[^@]+|[^@]+', spec) or [''])[0]
    return PKGBIN.get(pkg, os.path.basename(pkg)).lower()


def _carried(prog):
    """Is this a program the list names, or one that only starts another (a runner, a wrapper, a python)?"""
    return prog in deny.PROGRAMS or prog in LEAD or prog in WRAPPERS or bool(re.fullmatch(r'python[\d.]*', prog))


def _join(commands):
    """The commands as one shell line, so that the guard judges each of them."""
    return ' ; '.join(shlex.join(c) for c in commands)


def _runner(name, args):
    """The command a package runner or launcher (`npx`, `npm exec`, `pnpm exec|dlx`, `yarn`, `bunx`, `uvx`, `uv run`,
    `pipx run`, `node PATH`, `poetry run` and the like) or `python -m MODULE` runs, when it is a listed program or
    another runner; else None. Where an unknown option makes two readings (its next word is its value, or it is not),
    both are returned, as one shell line."""
    if re.fullmatch(r'python[\d.]*', name):
        for i, a in enumerate(args):
            if a[:2] == '-m' and (a[2:] or args[i + 1 : i + 2]):
                mod, rest = a[2:] or args[i + 1], args[i + 1 + (not a[2:]) :]
                prog = MODULES.get(mod) or (mod if mod in LEAD else '')  # `-m pipx` and `-m uv` are the runners
                return [prog, *rest] if prog else None
        return None

    def end(i, st):  # the command: or the shell line a `-c` or `--shell-mode` made
        if i >= len(args) or name in ('npm', 'uv', 'pipx') and 'l' not in st:
            return ()
        if 'c' in st:
            return (('sh', '-c', ' '.join(args[i:])),)
        prog = _bin(re.sub(r'^[\w.-]+:', '', args[i]) if name == 'hatch' else args[i])  # hatch: `ENV:program`
        return ((prog, *args[i + 1 :]),) if _carried(prog) else ()

    @functools.lru_cache(None)
    def go(i, st):  # st: 'c' a shell line follows, 'l' a leading word was seen; the commands it may be
        a = args[i] if i < len(args) else ''
        k = a.partition('=')[0]
        if a == '--':
            return end(i + 1, st)
        if a[:1] != '-':
            if a in LEAD[name].split():
                return go(i + 1 + (a == 'workspace' or name == 'direnv'), st + 'l')
            return go(i + 1, st) if name in ('mise', 'rtx') and '--' in args[i:] else end(i, st)
        if k == '-m' and name == 'uv':
            return (tuple(_runner('python', args[i:]) or ()),)
        if k in ('--call', '--shell-mode') or re.fullmatch(r'-[a-z]*c', k):
            return (('sh', '-c', a.partition('=')[2]),) if '=' in a else go(i + 1, st + 'c')  # `--call=TEXT`
        if '=' in a or k in RUNBOOL:
            return go(i + 1, st)
        return go(i + 2, st) if k in RUNVAL else go(i + 2, st) + go(i + 1, st)

    try:
        found = [c for c in dict.fromkeys(go(0, '')) if c]
    except RecursionError:  # a chain of thousands of options
        return [deny.TOOLONG]
    return ['sh', '-c', _join(found)] if len(found) > 1 else list(found[0]) if found else None


def _found(argv):
    """The command of every `find -exec`, `-execdir`, `-ok` and `-okdir` clause (one, or all as one shell line), when
    one of them is a listed program or a runner."""
    clauses = []
    for i, a in enumerate(argv):
        if a in EXEC:
            tail = argv[i + 1 :]
            clauses.append(tail[: next((j for j, w in enumerate(tail) if w in (';', '\\;', '+')), len(tail))])
    clauses = [c for c in clauses if c]
    if any('{}' in c[0] for c in clauses):
        return ['sh', '-c', '$program_from_find']  # a found file as the program: refused
    if not any(_carried(_bin(c[0])) for c in clauses):
        return None
    return clauses[0] if len(clauses) == 1 else ['sh', '-c', _join(clauses)]


def unwrap(argv):
    """`argv` without what only carries the command: variables set in front, shell keywords, wrapper programs and
    their options."""
    fed, holes = False, {'{}'}  # fed: a pipe gives the arguments; holes: what `xargs -I` replaces
    first = argv
    while argv:
        name = os.path.basename(argv[0]).lower()
        if (
            re.match(r'^[A-Za-z_]\w*\+?=', argv[0]) or name in KEYWORDS or argv[0] in EXEC + FINDOPS
        ):  # EXEC: a later `find` clause
            if argv[0] in EXEC and argv[1:2] and '{}' in argv[1]:
                return ['sh', '-c', '$program_from_find']  # a found file as the program of a later clause
            argv = argv[1:]
            continue
        if name in ('su', 'script', 'tmux') and (inner := _text(name, argv[1:])):
            return ['sh', '-c', inner]  # a shell told to run a text
        if (name in LEAD or name.startswith('python')) and (inner := _runner(name, argv[1:])):
            argv = inner  # the program a package runner starts is judged as the program
            continue
        if name == 'find' and (inner := _found(argv)):
            argv = inner  # the program a `find -exec` runs
            continue
        if name not in WRAPPERS:
            break
        argv = argv[1:]
        if name == 'xargs':
            fed, holes = (
                True,
                holes
                | {a[2:] for a in argv if a[:2] == '-I' and a[2:]}
                | {b for a, b in zip(argv, argv[1:]) if a == '-I'},
            )
        while argv and argv[0].startswith('-') and argv[0] != '-':
            opt, argv = argv[0], argv[1:]
            if name == 'env' and opt.startswith('-S'):  # a string that holds the command and its words
                argv = shlex.split(opt[2:] or (argv[0] if argv else '')) + argv[(0 if opt[2:] else 1) :]
            elif (len(opt) == 2 or name == 'screen') and opt[-1] in VALUES.get(name, '') and argv or opt in XLONG:
                argv = argv[1:]
        if name in FIRST and argv:
            argv = argv[1:]
        if name == 'flock' and len(argv) > 1 and re.fullmatch(r'-[a-z]*c|--command', argv[0]):
            return ['sh', '-c', argv[1]]  # `flock FILE -c 'command line'`
        if name == 'parallel' and argv and ' ' in argv[0]:
            return ['sh', '-c', argv[0]]  # `parallel 'aws s3 cp a {}' ::: x`: its first word is a command line
        if name == 'corepack' and argv:  # `corepack pnpm@8 exec ...`: the version is no part of the name
            argv = [re.sub(r'@.*', '', argv[0]), *argv[1:]]
    if fed and argv and (argv[0] in holes or argv[0] in LEAD and argv[1:2] and argv[1] in holes):
        return ['sh', '-c', '$program_from_the_pipe']  # the program itself comes from the pipe: refused
    if fed and len(argv) == 1 and os.path.basename(argv[0]) in deny.PROGRAMS:
        return [*argv, '--verb-from-input']  # a listed program whose verb comes from the pipe: not known
    if not argv and first and os.path.basename(first[0]) in (*deny.RUNS, *deny.FETCHERS):
        return first  # `mise watch`, `mise env`: a tool of a project's file whose own verb is no wrapper's name
    return argv
