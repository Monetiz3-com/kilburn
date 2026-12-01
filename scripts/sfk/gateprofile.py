"""The gate for a project that is not Python: which acceptance tests a language has, what the code of a test may not
load, how long the gate may take, and the servers its tests need.

A gate profile (`gate_profile` on main; a file of `profiles/` in the kit or of a pack on main) fills the acceptance
settings for a language; what the config sets by hand wins. This module holds the parts that are code: the reading of
a profile (the command for one test), the check that a JVM test does not
load the code it judges, the TypeScript check that a new acceptance
test does not load code under its task's paths (so a builder cannot pass it without the test checking anything), the
time limit measured at adoption, and the servers started around a grade on the machine.
"""

import math
import os
import posixpath
import re
import shlex
import shutil
import tempfile
from contextlib import ExitStack, contextmanager

from readers import jvmtests

from . import common, leaks, servers, tasks, words
from .common import FactoryError, git, made_by, maker

TS_EXT = ('.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs')
LOADS = re.compile(
    r"""(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*|\breadFile(?:Sync)?\s*\(\s*|\bcreateReadStream\s*\(\s*)(['"])([^'"\n]+)\1"""
)


class NotRun(FactoryError):
    """The grade could not be made for a reason that is nobody's change: it is "not run", never a failure."""


def candidates(path):
    path = posixpath.normpath(path)
    yield path
    for ext in TS_EXT + ('.json',):
        yield path + ext
        yield posixpath.join(path, 'index' + ext)


def ts_import_hits(text, rel, paths):
    """Line numbers of the lines of a TypeScript or JavaScript test that load code under `paths`: an import, a
    require, a dynamic import or a file read whose target is one of those files."""
    from .mergejob import matches

    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for m in LOADS.finditer(line):
            spec = m.group(2)
            target = posixpath.join(posixpath.dirname(rel), spec) if spec.startswith('.') else spec
            if any(matches(c, paths) for c in candidates(target)):
                out.append(n)
                break
    return out


def chosen(cfg):
    """The profile `gate_profile` names, as the config carries it."""
    return cfg['_profiles'][cfg.get('gate_profile') or 'python-unittest']


def class_of(profile, rel):
    """The class a test file at `rel` makes: its path below the profile's first test root, dotted. A `*` in a root is
    one folder of any name (`src/*/scala/` is `src/test/scala/` and `src/it/scala/`): where the tests live is the
    project's setting (`acceptance_tests`), and the profile only knows the way its tool lays out a source set."""
    for root in profile.get('test_roots', []):
        found = re.search('/' + re.escape(root).replace(r'\*', '[^/]+'), '/' + rel)
        if found:
            rel = ('/' + rel)[found.end() :]
            break
    return posixpath.splitext(rel)[0].replace('/', '.')


SHAPES = {'launcher': r'(?![ -])[\w./ -]*', 'module': r'(?!-)[\w./-]*'}  # a word of the gate's own: no dash first


def shape_problem(key, value):
    """Why `value` may not be the gate's `key` (`launcher` or `module`), or '': it is put into a command as written,
    so it holds letters, digits, dot, dash, slash and underscore only (a launcher may be more than one word), does not
    start with a dash and never goes up a folder. The one check: the rule check and the command's making both ask it."""
    ok = isinstance(value, str) and re.fullmatch(SHAPES[key], value) and '..' not in re.split(r'[/ ]', value)
    words = 'letters, digits, dot, dash, slash and underscore only, not start with a dash, not go up a folder'
    return '' if ok else '%s may hold %s' % (key, words)


def fill(cmd, **values):
    """`cmd` with each `{name}` put as its value, quoted for the place it stands in: bare, in double quotes or in
    single quotes, so a value with a space or a quote is one word in each."""
    state = ['']

    def put(m):
        tok = m.group(0)
        if tok.startswith('{'):
            v = values[tok[1:-1]]
            if tok in ('{launcher}', '{module}'):
                return v  # the gate's own words (held to their shape by `test_command`): a launcher may be several
            if state[0] == '"':
                return re.sub(r'(["\\$`])', r'\\\1', v)
            return v.replace("'", "'\\''") if state[0] == "'" else shlex.quote(v)
        if tok in '"\'' and state[0] in ('', tok):
            state[0] = '' if state[0] else tok
        return tok

    return re.sub(r'\\.|["\']|\{(?:%s)\}' % '|'.join(values), put, cmd)


def reader(cfg, rel):
    """The profile that reads test files like `rel` (by their ending): the chosen one first, then any the kit or a pack
    holds. None when no profile does: the factory has no test runner for that kind of file."""
    every = cfg.get('_profiles') or common.gate_profiles()
    for name in [cfg.get('gate_profile') or 'python-unittest'] + sorted(every):
        if posixpath.splitext(rel)[1] in every.get(name, {}).get('suffixes', []):
            return every[name]


def specificity(g, rel):
    """How narrowly the gate's paths name `rel`: the length of what the best matching glob says before its first
    wildcard (`**` says nothing: 0), -1 when no glob of the gate holds the file."""
    from .mergejob import matches

    return max((len(re.split(r'[*?\[]', p)[0]) for p in g['paths'] if matches(rel, [p])), default=-1)


def narrowest(gates, rel):
    """Those of `gates` that name `rel` most narrowly: more than one is a tie."""
    best = max(specificity(g, rel) for g in gates)
    return [g for g in gates if specificity(g, rel) == best]


def tests_of(cfg, g):
    """The globs that name the acceptance tests of the gate `g`: its own profile's, else the project's."""
    name = g.get('profile')
    if not name or name == (cfg.get('gate_profile') or 'python-unittest') or name not in (cfg.get('_profiles') or {}):
        return cfg.get('_project_tests') or cfg['acceptance_tests']
    return cfg['_profiles'][name]['settings'].get('acceptance_tests') or common.DEFAULTS['acceptance_tests']


def gates_of_file(cfg, rel):
    """The gates that guard `rel`, the most specific of them (never the first listed): the gates whose paths name it
    most narrowly; among those the ones whose test tool names it as an acceptance test; and when the only gate that
    holds it is a catch-all (`**`), the gates whose tool names it though their paths do not hold it. More than one:
    a tie."""
    from .mergejob import matches

    gates = gates_of(cfg)
    held = narrowest(gates, rel)
    tool = [g for g in gates if matches(rel, tests_of(cfg, g))]
    mine = [g for g in held if g in tool] or (tool if specificity(held[0], rel) <= 0 else [])
    return narrowest(mine, rel) if mine else held[:1] if specificity(held[0], rel) < 0 else held


def gate_of(cfg, rel):
    """The gate that guards the file `rel`: see `gates_of_file`; the first of a tie."""
    return gates_of_file(cfg, rel)[0]


JUDGED = (
    'acceptance_test_cmd',
    'judge_cmd',
    'judge_settings',
    'judge_env',
    'acceptance_norun_patterns',
    'acceptance_ran_patterns',
    'acceptance_fail_codes',
)


def settings_of(cfg, rel):
    """`cfg` as it judges the test file `rel`: the profile its own gate names gives the command, the patterns that say
    a test ran or did not run (nor compile) and the exits that mean failed; a gate that names none, or the project's
    own profile, leaves `cfg` as it is (what the settings set by hand wins)."""
    name = gate_of(cfg, rel).get('profile')
    if not name or name == (cfg.get('gate_profile') or 'python-unittest') or name not in (cfg.get('_profiles') or {}):
        return cfg
    own = cfg['_profiles'][name]['settings']  # a profile that sets nothing is the kit's defaults
    return dict(
        cfg,
        gate_profile=name,
        **{k: own.get(k, common.DEFAULTS[k]) for k in JUDGED if k in own or k in common.DEFAULTS},
    )


def own_tests(cfg, rel):
    """The globs that name the acceptance tests of the gate that guards `rel`."""
    return tests_of(cfg, gate_of(cfg, rel))


def test_command(cfg, rel):
    """The command that runs the test file `rel`: `{path}` is the file, `{class}` the class its profile makes of it,
    `{launcher}` what starts the tool (the gate's own, else the profile's) and `{module}` the gate's module in the
    way the tool names one."""
    gate, mine = gate_of(cfg, rel), chosen(cfg)
    kit = reader(cfg, rel) or mine
    module = gate.get('module') or ''
    launcher = gate.get('launcher') or mine.get('launcher') or kit.get('launcher', '')
    for key, word in (('launcher', launcher), ('module', module)):  # read from files: held to its shape here, where it
        if why := shape_problem(key, word):  # is put into the command (the rule check asks the same of the gate)
            raise FactoryError("the gate's %s" % why)
    return fill(
        cfg['acceptance_test_cmd'],
        path=rel,
        launcher=launcher,
        module=mine.get('module_form', kit.get('module_form', '{}')).replace('{}', module) if module else '',
        **{'class': class_of(kit, rel)},
    )


def passing_test(cfg, rel):
    """The text of a test of the kind of `rel` that passes, for the class and package `rel` makes, or None when the
    profile that reads it has none: put in place of an added test, it shows a judging command runs the real one."""
    p = reader(cfg, rel) or {}
    text = p.get('passing_test', {}).get(posixpath.splitext(rel)[1])
    package, _, name = class_of(p, rel).rpartition('.')
    if text is None or package:
        return text and text.replace('{package}', package).replace('{name}', name)
    return ''.join(x for x in text.replace('{name}', name).splitlines(True) if '{package}' not in x).lstrip('\n')


def jvm_hits(text, profile, paths, stubs=(), why=None):
    """Line numbers of the lines of a test in a JVM language that load code under `paths`: an import of it (a class,
    a package that holds it, a selector naming it), its dotted name or a path to it anywhere, or a package that is
    its package, holds it or sits in it (a name there reaches it without an import). A class the spec lists as a
    stub is what the test is written against: it is no load. `why`, a dict, is given the name each line loaded."""
    f, why = jvmtests.facts(text, profile), {} if why is None else why
    names = jvmtests.judged(profile, paths)
    declared = [d for d, _ in jvmtests.judged(profile, stubs)]
    ours = lambda x: any(x == d or x.startswith(d + '.') for d in declared)  # noqa: E731
    for n, got in f['imports']:
        for g in got:
            for d, _ in names:
                if not ours(g) and (g == d or g.startswith(d + '.') or d.startswith(g + '.')):
                    why.setdefault(n, g)
    frags = [x for x in (g.split('*')[0].lstrip('./') for g in paths) if x and not x.startswith('tests/')]
    for n, line in enumerate(f['lines'], 1):
        for d, _ in names:
            if re.search(r'(?<![\w.])%s(?!\w)' % re.escape(d), line) and not any(
                ours(w) for w in re.findall(r'[\w.]+', line)
            ):
                why.setdefault(n, d)
        for x in frags:
            if x in line:
                why.setdefault(n, x)
    here, at = f['package']
    for d, one in names:
        pk = d.rpartition('.')[0] if one else d
        if here == pk or pk.startswith(here + '.') or (not one and here.startswith(pk + '.')):
            why.setdefault(at, pk or d)
    return sorted(why)


def stub_problem(cfg, rel, text):
    """'' when `text` is the smallest stub of `rel`: signatures and the statement that fails, nothing else; else why
    not. What counts as a signature and as the failing statement is the profile's (`stub`); comments are blanked
    first, so code behind an empty comment is code."""
    rule = (reader(cfg, rel) or {}).get('stub', {}).get(posixpath.splitext(rel)[1])
    lines = [x for x in jvmtests.plain(text).splitlines() if x.strip()]
    if not rule:
        return 'no profile says what a stub of a %s file is' % (posixpath.splitext(rel)[1] or 'such')
    more = next((x for x in lines if not any(re.search(p, x) for p in rule['allow'] + rule['fail'])), None)
    if more is not None:
        return 'a stub holds signatures and the failing statement only, not: %s' % more.strip()[:80]
    if not any(re.search(p, x) for p in rule['fail'] for x in lines):
        return 'a stub must fail by running: it holds no failing statement'
    return '' if len(lines) <= 40 else 'a stub is at most 40 lines'


def still_stub(cfg, rel, text):
    """Whether `text` still holds the failing statement of a stub: the build has not replaced it."""
    rule = (reader(cfg, rel) or {}).get('stub', {}).get(posixpath.splitext(rel)[1])
    return bool(rule) and any(re.search(p, x) for p in rule['fail'] for x in jvmtests.plain(text).splitlines())


def in_roots(profile, paths):
    """Whether any of `paths` is code the profile reads: under a source root (the whole root, `src/main/scala/**`,
    included; without regard to case, a root being whole folders), or a pattern (a wildcard first, a brace group, a
    wildcard before the last folder) that names the profile's language by its extension. A file under a root that is
    not of the language (`docs/src/main/java/-notes.md`) is not its code."""
    roots, suffixes = (
        [r.lower() for r in profile.get('source_roots', [])],
        [x.lower() for x in profile.get('suffixes', [])],
    )
    for g in (x.lower() for x in paths):
        head, ext = re.split(r'[*?\[]', g, maxsplit=1)[0].lstrip('./'), posixpath.splitext(g)[1]
        if roots and ext in suffixes and (not head or '{' in g or '*' in g.rsplit('/', 1)[0]):
            return True  # a pattern that names its language
        if any(('/' + head).find('/' + r) >= 0 for r in roots) and (head != g or not ext or ext in suffixes):
            return True
    return False


def language_problem(cfg, added, paths, held=()):
    """'' when each language the task's code is in is judged by an added test its profile reads; else why not: a script
    in another language that only starts the build tool is not a test of that code. The code is what the paths name
    and what they hold (`held`: the files of main under them, so a folder or a pattern is read as well as a file). Where
    a project with a JVM gate has paths that name no file and hold none, or are a pattern that names no language,
    the kit cannot tell, and says so."""
    every = cfg.get('_profiles') or common.gate_profiles()
    names = [cfg.get('gate_profile') or 'python-unittest'] + [g['profile'] for g in gates_of(cfg) if g['profile']]
    what, told = list(paths) + list(held), False
    for name in sorted(every):
        p = every[name]
        told = told or in_roots(p, what)
        if in_roots(p, what) and not any(posixpath.splitext(f)[1].lower() in p.get('suffixes', []) for f in added):
            return (
                'the task changes code under %s, but none of its acceptance tests is a test that the %s profile reads '
                '(%s files): write the test in the language of the code; a script in another language that starts the '
                'build tool is not a test' % (', '.join(p['source_roots']), name, ', '.join(p['suffixes']))
            )
    jvm = any(every[n].get('source_roots') for n in names)
    if jvm and not told and not held and not any(re.fullmatch(r'\.\w+', posixpath.splitext(x)[1]) for x in paths):
        return (
            'cannot tell what language the code under %s is: it holds no file yet; name the files the build will write'
            % ', '.join(paths)
            if paths
            else 'cannot tell what language the code is in: the task names no path; name the files the build will write'
        )
    return ''


def timeout_minutes(cfg):
    """The gate's time limit: the default, or twice the slower of the two timed runs when that is longer."""
    default = float(cfg.get('test_timeout_minutes', 30))
    measured = float(cfg.get('gate_measured_seconds') or 0)
    return max(default, math.ceil(2 * measured / 60))


def measured_seconds(runs):
    """What adoption measured: the slower of the two runs, rounded up to whole seconds."""
    return int(math.ceil(max([r['seconds'] for r in runs] or [0])))


DEADLINE_MINUTES = 60  # `gate_servers_deadline_minutes`: how long servers may fail to start before the owner is told


@contextmanager
def serving(cfg, root, main_sha, names=None):
    """Start the servers the gate names, run the grade, stop them (servers.up). They run from a clean checkout of
    main, never from the change under grade. A server that does not start is "not run", with the first line it
    printed."""
    with ExitStack() as stack:
        try:  # only the start is wrapped: what the grade itself raises passes through as it is
            stack.enter_context(
                servers.up(root, cfg, main_sha, cfg.get('gate_servers') or [] if names is None else names)
            )
        except servers.NotStarted as e:
            raise NotRun(
                'the test servers did not start (exit %d: %s%s); no change is blamed'
                % (e.code, e.name, ' said ' + e.detail.split(' | ')[0][:100] if e.detail else '')
            ) from None
        except FactoryError as e:
            raise NotRun('the test servers cannot be started (%s); no change is blamed' % e) from None
        yield


def main_untested(gh, cfg, root):
    """Page lines: main untested because its servers did not start, read from the account that tests main."""
    from .mergejob import MAIN

    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    who = {maker(cfg, 'machine' if cfg.get('checks_on') == 'machine' or cfg.get('merge_mode') == 'job' else 'runner')}
    st = next(made_by(gh, main, MAIN, who - {''}), None) if main else None
    m = re.search(r'not tested: (.*?)(?:; no change is blamed)?$', (st or {}).get('description') or '')
    return ['main was not tested: ' + re.sub(r'\(exit \d+: ', '(', m.group(1))] if m else []


# --- one gate per build tool

GATE_KEYS = ('name', 'paths', 'profile', 'cmd', 'setup_cmd', 'timeout_minutes', 'servers', 'launcher', 'module')
SECRET_NAME = re.compile(  # a setting that carries a credential, or belongs to the factory or to a model's account
    r'TOKEN|SECRET|API_?KEY|PASS(?:WORD|WD)?|CREDENTIAL|AUTH|COOKIE|PRIVATE|(?:^|_)PAT$|'
    r'^(?:GITHUB|GH|FACTORY|ANTHROPIC|OPENAI|CODEX|CLAUDE|AWS|AZURE|GOOGLE)_',
    re.I,
)


def env_names(cfg, dropped=None):
    """The settings a graded command may pass through besides the allowlist: the names in `gate_env` (read from main),
    less any that look like a secret by name or, on this machine, by value (those are added to `dropped`, to be said).
    The values are the machine's own, never the change's, never main's."""
    names = [n for n in cfg.get('gate_env') or [] if isinstance(n, str) and not SECRET_NAME.search(n)]
    bad = [n for n in names if leaks.scan_text(os.environ.get(n, ''), [], 'builtin')]
    if dropped is not None:
        dropped.extend(bad)
    return [n for n in names if n not in bad]


def gates_of(cfg):
    """The project's gates, never none: each `gates` entry with its blanks filled, or, when none is set, ONE gate over
    the whole project that is `test_cmd` with its set-up and time limit (a project with one test command is
    unchanged)."""
    own = [g for g in cfg.get('gates') or [] if isinstance(g, dict)]
    base = {'profile': '', 'setup_cmd': '', 'timeout_minutes': timeout_minutes(cfg), 'servers': []}
    if own:
        return [dict(base, **{k: v for k, v in g.items() if k in GATE_KEYS}) for g in own]
    return [
        dict(base, name='tests', paths=['**'], cmd=cfg.get('test_cmd', ''), setup_cmd=cfg.get('grade_setup_cmd', ''))
    ]


def gate_problems(cfg):
    """What is wrong with `gates` and `gate_env` as written: [] when usable."""
    out, seen = [], set()
    for i, g in enumerate(cfg.get('gates') or [], 1):
        at = 'gates[%d]' % i
        if not isinstance(g, dict):
            out.append('%s must be an object' % at)
            continue
        out += [
            '%s: %s is not a gate field (%s)' % (at, k, ', '.join(GATE_KEYS)) for k in sorted(set(g) - set(GATE_KEYS))
        ]
        name = g.get('name')
        if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9][a-z0-9._-]*', name):
            out.append('%s: name must be lower-case letters, digits, dot, dash or underscore' % at)
        elif name in seen:
            out.append('%s: the name %s is used twice' % (at, name))
        seen.add(name)
        paths = g.get('paths')
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and p for p in paths):
            out.append('%s: paths must be a list of the folders or files the gate guards' % at)
        for p in paths if isinstance(paths, list) else ():
            bad = tasks.path_problem(p)
            out += ['%s: %s' % (at, bad)] if bad else []
        out += [
            '%s: %s must be text' % (at, k)
            for k in ('cmd', 'setup_cmd', 'profile')
            if not isinstance(g.get(k, ''), str)
        ]
        if not g.get('cmd'):
            out.append('%s: cmd is the command that runs the gate' % at)
        if g.get('profile') and cfg.get('_profiles') and g['profile'] not in cfg['_profiles']:
            out.append('%s: profile %s is not one of: %s' % (at, g['profile'], ', '.join(sorted(cfg['_profiles']))))
        if not isinstance(g.get('servers', []), list) or not all(
            isinstance(x, str) and re.fullmatch(r'[a-z0-9][a-z0-9._-]*', x) for x in g.get('servers', [])
        ):
            out.append('%s: servers is a list of the names of the servers the gate needs' % at)
        for k in ('launcher', 'module'):  # put into the command as written
            if why := shape_problem(k, g.get(k, '')):
                out.append('%s: %s' % (at, why))
        t = g.get('timeout_minutes', 1)
        if isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0:
            out.append('%s: timeout_minutes must be a number above zero' % at)
    for n in cfg.get('gate_env') or []:
        if not isinstance(n, str) or not re.fullmatch(r'[A-Z][A-Z0-9_]*', n):
            out.append('gate_env: %r is not the name of a setting (capital letters, digits, underscore)' % (n,))
        elif SECRET_NAME.search(n):
            out.append('gate_env: %s looks like a secret and is never passed to a gate' % n)
    return out


def unknown_servers(cfg, root):
    """Sentences for each server a gate names that no recipe on main defines (a typo would show only as "not run" at
    every grade). Nothing is read from main unless a gate names a server."""
    named = [(g['name'], n) for g in gates_of(cfg) for n in g['servers']]
    known = servers.parse(servers.files(root, cfg))[0] if named else {}
    return ['gate %s names the server %s, which no recipe on main defines' % (g, n) for g, n in named if n not in known]


def affected_files(cfg, root, changed, ref):
    """(the changed files and the files that import them, sure): from the code map of `ref` (main), one hop through a
    file that only passes names on (the reader lists that file as an importer too). Not sure (False) when the map is
    off or cannot be made, a changed file has no record, the importer list is cut, or the reader cannot tell for a
    language: then everything must run."""
    from . import codemap

    files = set(changed)
    if not codemap.on(cfg):
        return files, False
    old = [f for f in changed if git(root, 'cat-file', '-e', '%s:%s' % (ref, f), check=False).returncode == 0]
    if not old:  # only new files: nothing on main imports them
        return files, True
    r = codemap.ask(root, ref, 'reach', old, None)  # every importer, not the first twenty
    if not r or r.get('cut') or r.get('cannot_tell') or r.get('unmatched'):
        return files, False
    return files | {i['path'] for i in r['importers']}, True


EVERYTHING = re.compile(  # a change to what builds, installs, configures or tests the project can break any gate
    r'(?:^|/)(?:pom\.xml|[^/]*\.sbt|build\.properties|(?:build|settings)\.gradle(?:\.kts)?|gradle[^/]*|package(?:-lock)?\.json'
    r'|npm-shrinkwrap\.json|yarn\.lock|pnpm-[^/]*|pyproject\.toml|setup\.(?:py|cfg)|requirements[^/]*\.txt|Pipfile[^/]*'
    r'|poetry\.lock|uv\.lock|tox\.ini|pytest\.ini|conftest\.py|[^/]*\.versions\.toml|\.sbtopts|\.jvmopts|mvnw(?:\.cmd)?'
    r'|(?:jest|vitest|vite|webpack|rollup|babel|playwright|cypress)\.config\.[a-z]+|karma\.conf\.[a-z]+|lombok\.config|tsconfig[^/]*\.json|\.babelrc[^/]*|\.mocharc[^/]*'
    r'|\.tool-versions|\.(?:nvmrc|node-version|python-version|java-version|sdkmanrc|npmrc|coveragerc)|\.yarnrc(?:\.yml)?'
    r'|lerna\.json|nx\.json|turbo\.json|noxfile\.py|constraints[^/]*\.txt|environment\.ya?ml'
    r'|Makefile|Cargo\.(?:toml|lock)|go\.(?:mod|sum)|Dockerfile|docker-compose[^/]*)$'
    r'|^\.factory/|(?:^|/)(?:\.mvn|gradle|\.yarn)/|(?:^|/)buildSrc/|(?:^|/)project/[^/]*\.scala$',
    re.I,
)


def touched_gates(cfg, root, changed, ref, deleted=False):
    """The gates a change runs: those whose paths hold a file it changes or a file that imports one. All of them when
    that cannot be told, when a file is deleted or renamed, when a changed file builds, installs, configures or tests
    the project (`EVERYTHING`) or is in no gate's paths, and when there is only one gate."""
    from .mergejob import matches

    gates = gates_of(cfg)
    files, sure = affected_files(cfg, root, changed, ref) if len(gates) > 1 and changed else (set(changed), False)
    if deleted or not sure or any(EVERYTHING.search(f) for f in changed):
        return gates
    if any(not matches(f, [p for g in gates for p in g['paths']]) for f in changed):
        return gates
    return [g for g in gates if any(matches(f, g['paths']) for f in files)]


CACHES = (  # only what the build tools fetched, never their settings: those hold the passwords of private hosts
    '.m2/repository',
    '.ivy2/cache',
    '.ivy2/local',
    '.sbt/boot',
    '.gradle/caches',
    '.gradle/wrapper',
    '.npm/_cacache',
    '.cache/coursier',
)


@contextmanager
def run_home(cfg):
    """A home folder for one run of the gates: a copy of the build tools' fetched packages kept in `gate_cache_dir`
    (read from main), so a change's build can write only into its own copy and never into the next run's or main's. No
    settings or credentials file is ever copied in. Yields the config with `_home` set, or the config as it is when no
    folder is named."""
    store = cfg.get('gate_cache_dir')
    if not store:
        yield cfg
        return
    with tempfile.TemporaryDirectory(prefix='factory-home-') as home:
        copy_caches(store, home)
        yield dict(cfg, _home=home)


def copy_caches(src, dst):
    """Each fetched-package folder of `src` that exists, replacing the one in `dst`."""
    for c in CACHES:
        if os.path.isdir(os.path.join(src, c)) and os.path.realpath(os.path.join(src, c)) == os.path.join(
            os.path.realpath(src), c
        ):  # a folder a command made a link is not followed: its host files are not kept
            shutil.rmtree(os.path.join(dst, c), ignore_errors=True)
            shutil.copytree(os.path.join(src, c), os.path.join(dst, c), symlinks=True)


def keep_caches(cfg):
    """Put the run's fetched packages back as the kept ones: only after every gate passed on main's head, never for a
    change."""
    if cfg.get('_home'):
        copy_caches(cfg['_home'], cfg['gate_cache_dir'])


def run_set(cfg, work, log, ref, all_gates=False):
    """'' when every gate that has to run passes, else the reason, naming the gate. A change in `work` runs the gates it
    touches (`touched_gates`); `all_gates` (the scheduled run, a release) runs every one. Each gate runs its own
    set-up first, with its own time limit. With one gate the reason is the one a project with a test command has always
    had."""
    from .mergejob import run_cmd

    rows = [
        r.split('\t', 1)
        for r in git(work, 'diff', '--name-status', '--no-renames', ref, 'HEAD', check=False).stdout.splitlines()
    ]
    deleted = any(r[0] == 'D' for r in rows)  # a rename shows as a delete and an add
    gates = gates_of(cfg) if all_gates else touched_gates(cfg, work, [r[1] for r in rows if len(r) > 1], ref, deleted)
    with run_home(cfg) as cfg:
        for g in gates:
            if not g['cmd']:
                continue
            c = dict(cfg, test_timeout_minutes=g['timeout_minutes'], gate_measured_seconds=0)
            setup = g['setup_cmd'] if g['setup_cmd'] != cfg.get('grade_setup_cmd') else ''  # that one ran at the start
            with serving(cfg, work, ref, g['servers']):  # its own servers: up before the gate, down after it
                if setup and (code := run_cmd(setup, work, c, log)):
                    return 'the set-up of gate %s failed (exit %d)' % (g['name'], code)
                if run_cmd(g['cmd'], work, c, log):
                    return 'test_cmd failed' if not cfg.get('gates') else 'gate %s failed' % g['name']
        if all_gates:  # main's own full run, every gate green: its caches are the next runs' start
            keep_caches(cfg)
    return ''


def judge_writable(cfg):
    """The sentence for a judge whose interpreter, or that interpreter's site-packages, the account the checks run as
    can write (a change run in the gate could alter the judge itself), or '' (no judge, a wrapper, nothing writable)."""
    py = shutil.which('python3', path=common.clean_env().get('PATH')) if cfg.get('judge_cmd') else None
    site = (
        common.run([py, '-I', '-c', 'import sysconfig;print(sysconfig.get_paths()["purelib"])']).stdout.strip()
        if py
        else ''
    )
    if (
        py
        and not os.environ.get('FACTORY_GRADE_WRAPPER')
        and any(os.access(x, os.W_OK) for x in (os.path.dirname(py), site) if x)
    ):
        return (
            "the judge's interpreter (%s) is writable by the checks' account: use a container or another account" % py
        )
    return ''


def judge_cannot_import(cfg):
    """The sentence for a judge whose interpreter (the first `python3` on the checks' path, run with `-I`) cannot import
    the runner its command names with `-m`, or '': every grade of a new acceptance test would stop with "No module named
    ...", which is safe and tells a person nothing. Behind a wrapper the interpreter is the image's."""
    m, boxed = re.search(r'-m (\w+)', cfg.get('judge_cmd') or ''), os.environ.get('FACTORY_GRADE_WRAPPER')
    py = m and not boxed and shutil.which('python3', path=common.clean_env().get('PATH'))
    probe = 'import importlib.util as u, sys; sys.exit(u.find_spec(sys.argv[1]) is None)'
    if py and common.run([py, '-I', '-c', probe, m[1]]).returncode:
        return words.say(
            "The judge runs %s and it cannot import %s (it reads no user's own site)" % (py, m[1]),
            "Every grade of a new acceptance test would stop with 'No module named %s'" % m[1],
            'Install it for that interpreter where only an administrator can write: `sudo python3 -m venv '
            '/opt/factory-judge`, `sudo /opt/factory-judge/bin/pip install %s`, and put /opt/factory-judge/bin first '
            'on the PATH of the process that runs the factory' % m[1],
        )
    return ''
