"""The options of test and build tools that load a file or a module (kind `loader` of `agent_code_guard`), the program
file of awk and sed, and the words that launch another command (`uv run`, `pipenv run`)."""

import os
import shlex

from . import codeok

PATH, MODULE, CODE, INI = 'path', 'module', 'code', 'ini'  # CODE: any value runs; INI: a setting that may hold options
TABLE = {  # tool -> option -> the kind of its value (a tool that finds its own settings file by itself is not judged)
    'jest': dict.fromkeys(
        '-c --config --globalSetup --globalTeardown --setupFiles --setupFilesAfterEnv --testRunner --reporters '
        '--transform --preset --resolver --snapshotResolver --watchPlugins'.split(),
        PATH,
    ),
    'vitest': dict.fromkeys(('-c', '--config'), PATH),
    'playwright': dict.fromkeys(('-c', '--config'), PATH),
    'pylint': {'--load-plugins': MODULE, '--init-hook': CODE, '--rcfile': PATH},
    'webpack': dict.fromkeys(('-c', '--config'), PATH),
    'vite': dict.fromkeys(('-c', '--config'), PATH),
    'eslint': dict.fromkeys(('-c', '--config', '--rulesdir'), PATH),
    'rollup': dict.fromkeys(('-c', '--config'), PATH),
    'babel': {'--config-file': PATH},
    'prettier': dict.fromkeys(('--config', '--plugin'), PATH),
    'mocha': dict.fromkeys(('-r', '--require', '--config', '--file', '--import'), PATH),
    'pytest': {'-c': PATH, '-p': MODULE, '-o': INI, '--override-ini': INI},
    'tox': {'-c': PATH},
    'mvn': dict.fromkeys(('-s', '--settings', '-f', '--file', '-gs', '--global-settings'), PATH),
    'gradle': dict.fromkeys(('--init-script', '-I', '-c', '--settings-file', '-b', '--build-file'), PATH),
    'mypy': {'--config-file': PATH},
    'awk': dict.fromkeys(('-f', '--file'), PATH),
    'gawk': dict.fromkeys(('-f', '--file'), PATH),
    'sed': dict.fromkeys(('-f', '--file'), PATH),
}
RUNNERS = {  # a launcher -> the options that take a value (the rest of its words are the command it runs)
    ('uv', 'run'): {'--with', '-p', '--python', '--project', '--directory', '--extra', '--group', '--env-file',
                    '--package', '--with-requirements', '--with-editable'},
    ('conda', 'run'): {'-n', '--name', '-p', '--prefix', '--cwd'},
    ('pipx', 'run'): {'--spec', '--python'},
    ('npm', 'exec'): {'-w', '--workspace', '--package', '-p', '-c', '--call'},
    ('pnpm', 'exec'): set(), ('yarn', 'exec'): set(), ('pnpm', 'dlx'): set(), ('yarn', 'dlx'): set(),
    ('uvx', ''): {'--from', '--with', '-p', '--python'}, ('npx', ''): {'-p', '--package', '-c', '--call'},
    **{(n, 'run'): set() for n in ('pipenv', 'poetry', 'pdm', 'hatch', 'rye')},
}  # fmt: skip


JS = frozenset((n, v) for n in ('npm', 'pnpm', 'yarn') for v in ('exec', 'dlx')) | {
    ('npx', '')
}  # judged by runsigns too


def runner_inner(argv, js=False):
    """The command a launcher runs (`uv run python f.py` -> `python f.py`, `npm exec jest -- --config x`), or []: it
    is judged as typed."""
    name = os.path.basename(argv[0]).lower() if argv else ''
    keys = [((name, argv[1] if argv[1:] else ''), 2), ((name, ''), 1)]  # `uv run`, then `uvx` and `npx`
    values, skip = next(((RUNNERS[k], n) for k, n in keys if k in RUNNERS and (js or k not in JS)), (None, 0))
    if values is None:
        return []
    words, skipping = argv[skip:], False
    for i, a in enumerate(words):
        if skipping:
            skipping = False
        elif a == '--':
            return words[i + 1 :]
        elif a in ('-m', '--module') and name == 'uv':  # `uv run -m mod` is `python -m mod`
            return ['python', '-m', *words[i + 1 :]]
        elif a.startswith('-'):
            skipping = a in values and '=' not in a
        else:
            return [w for w in words[i:] if w != '--']
    return []


PACKAGE_OPTIONS = frozenset(
    ('--with', '--with-editable', '--from', '--spec', '--with-requirements')
)  # a path may be one


def local_packages(argv):
    """The words a launcher is told to install or run as a package that look like a path (`uvx ./pkg`, `uv tool
    install ./pkg`, `uv run --with ./pkg tool`, `uv tool run --from ./pkg tool`, `pipx run --spec ./pkg tool`, `pipx
    install ./pkg`), with `--directory D` put in front."""
    name, sub = os.path.basename(argv[0]).lower() if argv else '', argv[1] if argv[1:] else ''
    tool = name == 'uv' and sub == 'tool'
    if not (name == 'uvx' or tool or (name == 'uv' and sub == 'run') or (name == 'pipx' and sub in ('run', 'install'))):
        return []
    rest = argv[1:] if name == 'uvx' else argv[3:] if tool else argv[2:]
    values = RUNNERS.get((name, sub)) or RUNNERS.get((name, '')) or RUNNERS.get(('uv', 'run'), set())
    found, folder, positional, skip = [], '', name != 'uv' or tool, False
    for i, a in enumerate(rest):
        opt, eq, val = a.partition('=')
        val = val if eq else (rest[i + 1 : i + 2] or [''])[0]
        if skip:
            skip = False
        elif opt in PACKAGE_OPTIONS or opt == '--directory':
            found += val.split(',') if opt != '--directory' else []
            folder, skip = val if opt == '--directory' else folder, not eq
        elif a.startswith('-'):
            skip = a in values and not eq
        elif positional:
            found, positional = found + [a], False
    return [os.path.join(folder, w) for w in found if w[:1] in './~' or '/' in w or w.endswith(('.txt', '.whl'))]


def module_inner(argv):
    """The tool a Python module run names (`python3 -m pytest -c x` -> `pytest -c x`), or []."""
    name = os.path.basename(argv[0]).lower() if argv else ''
    return argv[argv.index('-m') + 1 :] if name.startswith('python') and '-m' in argv[1:-1] else []


def values(argv):
    """[(option, value, kind)] for each option of the tool in `argv` that loads a file or a module (`-c x`, `-cx`,
    `--config=x`); the options a setting of pytest holds (`-o addopts="-p x"`) are read as typed."""
    table = TABLE.get(os.path.basename(argv[0]).lower()) if argv else None
    out, words = [], list(argv[1:])
    for i, a in enumerate(words):
        opt, eq, val = a.partition('=')
        short = [o for o in table or () if len(o) == 2 and a.startswith(o) and len(a) > 2 and a[1] != '-']
        if opt in (table or ()):
            val = val if eq else (words[i + 1] if i + 1 < len(words) else None)
        elif short:
            opt, val = short[0], a[2:]  # `-cx`, `-pplugin`
        else:
            continue
        if val is None:
            continue  # no value: the tool says so itself
        out.append((opt, val, table[opt]))
        if table[opt] == INI and '=' in val:
            try:
                out += values([argv[0], *shlex.split(val.partition('=')[2])])
            except ValueError:
                pass
    return out


def loader_refusal(argv, cwd, ctx, words, judge):
    """The sentence for a file or module the task wrote (or one from outside the work area, or a value the guard cannot
    read) that a tool is told to load, when `loader` is turned on and the command is not one the owner declared.
    `judge(path)` says whether the file of the work area was made or changed in this run."""
    if not codeok.guarded(ctx, 'loader') or not (found := values(argv)) or codeok.declared(words, ctx, ''):
        return ''
    top = os.path.realpath(ctx.get('worktree') or cwd)
    for opt, val, kind in found:
        if kind == INI:
            continue
        if kind == CODE or not val or val[0] in '-$`~':  # a program, or a value built when the command runs or empty
            return codeok.say('loader', '%s %s is a value the guard cannot read' % (opt, val[:30]))
        if kind == MODULE and (':' in val or not val.replace('.', '').replace('_', '').isalnum()):
            continue  # `no:cacheprovider`: a name pytest knows
        paths = [val.replace('.', '/') + e for e in ('.py', '/__init__.py')] if kind == MODULE else [val]
        for p in paths:
            real = os.path.realpath(os.path.join(cwd, p))
            inside = real == top or real.startswith(top.rstrip(os.sep) + os.sep)
            if (inside and os.path.lexists(real) and judge(os.path.relpath(real, top))) or (
                not inside and kind == PATH
            ):
                return codeok.say(
                    'loader', '%s %s names a file this task wrote or one outside the work area' % (opt, val)
                )
    return ''
