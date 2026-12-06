"""The project's own checks, found for set-up to offer (nothing here decides): the commands its scripts and CI files
name, and the check names its main branch's protection already requires. Set-up calls `commands_question` and
`required_question` and puts the answer in `project_checks` and `project_required_checks`."""

import json
import os
import re
import shlex
from pathlib import Path

from sfk import flow
from sfk.common import FactoryError, git

from . import testsfound

CHECK = re.compile(  # a line that names a check tool anywhere: what is looked at, never what is offered
    r'\b(pytest|py\.test|tox|nox|unittest|npm (run )?(test|lint)|yarn (test|lint)|pnpm (run )?(test|lint)|go test'
    r'|go vet|cargo (test|clippy)|mvnw? [\w -]*(test|verify)|gradlew? [\w -]*(test|check)|make (test|check|lint)'
    r'|rake (test|spec)|bundle exec rspec|rspec|phpunit|dotnet test|ruff|eslint|mypy|flake8|jest|vitest|mocha)\b'
)
MORE = re.compile(r'[;&|`<>#\\\n]|\$[({]')  # a second command, a pipe, a redirection, a comment, a substitution
SCRIPTS = ('test', 'lint', 'typecheck', 'check')  # package.json scripts, and make targets, that are checks
SAFE = re.compile(r'^(\.|\w)[\w./:-]*$')  # a word that is a path: no leading / - ~, no =, no glob
FLAGS = {  # each tool and the only flags it may carry (quiet, verbose, fail fast); any other flag: not offered
    k: f.split()
    for ks, f in (
        ('pytest py.test', '-q -v -vv -x --maxfail'),
        ('flake8 mvn gradle cargo', '-q'),
        ('unittest', '-v -f'),
        ('go', '-v -race -short'),
        ('ruff eslint mypy', '-q --quiet'),
        ('jest vitest mocha', '--silent --bail'),
        ('tsc', '--noEmit'),
        ('phpunit', '--stop-on-failure'),
        ('rspec', '--fail-fast'),
        ('npm yarn pnpm bun make rake dotnet', ''),
    )
    for k in ks.split()
}
RUNNERS = ('npx', 'python -m', 'python3 -m', 'poetry run', 'uv run', 'pipenv run', 'pnpm exec', 'bundle exec')
PKG = ('npm', 'yarn', 'pnpm', 'bun')
VERBS = {  # a program and the one word after it that makes it a check: npm test, npm run lint, go vet, make check ...
    **dict.fromkeys(PKG + ('make',), SCRIPTS),
    **dict.fromkeys(('mvn', 'gradle'), ('test', 'verify', 'check')),
    'go': ('test', 'vet'),
    'cargo': ('test', 'clippy', 'check'),
    'rake': ('test', 'spec'),
    'dotnet': ('test',),
}
NOPATH = PKG + ('make', 'rake', 'mvn', 'gradle')  # these take no word after the one that names the check
WRAP = {'./gradlew': 'gradle', './mvnw': 'mvn'}  # the only wrappers a line may run, and the tool each stands for
PLAIN = r'\t|#|\.PHONY\s*:[\w .-]*$|\w[\w.-]*( [\w.-]+)*\s*:[^=$\n]*$'  # the only lines a makefile may hold
SHELLS = ('.npmrc', '.yarnrc', '.yarnrc.yml', '.env')  # project files that may change how a package script runs
MAX = 8


def _words(line, wrap=()):
    """The words of a plain line after its runner (`npx`, `uv run` ...), with `./node_modules/.bin/` taken off the tool
    and a wrapper in `wrap` named as its tool; [] when the line is not plain."""
    try:
        w = [] if MORE.search(line) else shlex.split(line)
    except ValueError:
        w = []
    for r in RUNNERS:
        if w[: len(r.split())] == r.split():
            w = w[len(r.split()) :]
            break
    return [WRAP[w[0]] if w[0] in wrap else re.sub(r'^\./node_modules/\.bin/', '', w[0])] + w[1:] if w else []


def _path(w, root=None):
    """A word that is a path inside the project: judged as text, and (with `root`) resolved: a link out of it is not."""
    return (
        bool(SAFE.match(w))
        and '..' not in w.split('/')
        and (root is None or (root / w).resolve().is_relative_to(root.resolve()))
    )


def simple_check(line, wrap=(), root=None):
    """True when `line` is ONE plain check: a tool named bare (or from node_modules/.bin), its one check word where it
    has one, and then only the flags FLAGS lists for it and paths that stay inside the project."""
    w = _words(line, wrap)
    head, rest = (w[0], w[1:]) if w else ('', [])
    rest = rest[1:] if head in PKG and rest[:1] == ['run'] else rest
    bare = [x for x in rest if x[:1] != '-']
    if head not in FLAGS or (head in VERBS and not (bare and bare[0] in VERBS[head])):
        return False
    bare = bare[1:] if head in VERBS else bare
    flags = [x.partition('=') for x in rest if x[:1] == '-']
    return all(f in FLAGS[head] and (not eq or _path(v, root)) for f, eq, v in flags) and (
        all(_path(b, root) for b in bare) and not (bare and head in NOPATH)
    )


def _ok(line, scripts, makes, wrap=(), seen=(), root=None):
    """simple_check, and what the line names followed through the same rule: a package script with no pre or post
    script, or a make target (`makes`), whose own lines pass; a loop, a long chain or a link not read is not ok."""
    if not simple_check(line, wrap, root):
        return False
    w = _words(line, wrap)
    if w[0] not in PKG + ('make',):
        return True
    kind, name = ('make' if w[0] == 'make' else 'npm'), w[-1]
    if (kind, name) in seen or len(seen) > 3:
        return False
    body = scripts.get(name)
    if kind == 'npm' and ('pre' + name in scripts or 'post' + name in scripts):
        body = None
    lines = makes.get(name) if kind == 'make' else [body] if isinstance(body, str) else []
    return bool(lines) and all(_ok(x, scripts, makes, wrap, seen + ((kind, name),), root) for x in lines)


def _run_lines(text):
    """The commands a CI file runs: `run: cmd` and the lines under `run: |`."""
    out, block = [], 0
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if block and line.strip() and indent > block:
            out.append(line.strip())
            continue
        block = 0
        m = re.match(r'\s*-?\s*run:\s*(.*)$', line)
        if m and m.group(1).strip() in ('|', '>', '|-', '>-'):
            block = indent
        elif m:
            out.append(m.group(1).strip())
    return out


def _wrappers(root):
    """The wrappers a line may run: `./gradlew` and `./mvnw` at the project's root, each a regular file (not a link)
    that git tracks."""
    got = [n for n in WRAP if (root / n[2:]).is_file() and not (root / n[2:]).is_symlink()]
    return [n for n in got if git(root, 'ls-files', '--error-unmatch', n[2:], check=False).returncode == 0]


def _make_targets(root):
    """{target: its recipe lines} for the make targets that are checks, read from their one definition; [] when the
    target has a prerequisite, is defined twice, or the makefile is not plain: more than one makefile (make reads the
    first of GNUmakefile, makefile, Makefile), a line that is not a comment, a `.PHONY`, a target or a recipe line
    (an assignment, `export`, `include`, `define`, a special target, `$(shell`), or a `::` rule."""
    names = [n for n in os.listdir(root) if n in ('GNUmakefile', 'makefile', 'Makefile')]
    out = [n for n in names if not (root / n).resolve().is_relative_to(root.resolve())]  # a link out: not read, counted
    text = ''.join((root / n).read_text(errors='replace', encoding='utf-8') for n in names if n not in out)
    plain = len(names) < 2 and all(re.match(PLAIN, x) for x in text.splitlines() if x.strip())
    found = {}
    for k in SCRIPTS:
        m = re.search(r'(?m)^%s\s*:([^\n=]*)\n((?:\t[^\n]*\n?)*)' % k, text)
        if m:
            once = len(re.findall(r'(?m)^[\w .%%-]*\b%s\b[\w .%%-]*:(?!=)' % k, text)) == 1
            ok = once and plain and not re.search(r'(?m)^[^\t#\n]*::', text) and not m.group(1).strip()
            found[k] = [r.lstrip('\t@-+ ') for r in m.group(2).splitlines() if r.strip()] if ok else []
    return {**found, **dict.fromkeys(out, [])}


def _scripts(root):
    """(the package file's scripts, whether the file is malformed): only an object of scripts is read; a file that does
    not parse, is not an object, or holds scripts that are a list, a string or a number is counted, never read."""
    if not (root / 'package.json').is_file():
        return {}, False
    try:
        data = json.loads((root / 'package.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError, MemoryError):  # a file nested without end is one that does not parse
        return {}, True
    got = data.get('scripts') if isinstance(data, dict) else 0
    return (got, False) if isinstance(got, dict) else ({}, got is not None)


def _named(root):
    """(command, whether it is one plain check) for each check the files name: a package script or a make target by
    its name, a line of a CI file as it stands; each judged with what it runs followed through (`_ok`)."""
    scripts, bad = _scripts(root)
    makes, wrap = _make_targets(root), _wrappers(root)
    shell = any(  # a settings file that is a link out of the project is not read: it counts as a setting
        not (root / n).resolve().is_relative_to(root.resolve())
        or re.search(
            'script[-_]?shell|node[-_]options|onload[-_]script',
            (root / n).read_text(errors='replace', encoding='utf-8'),
            re.I,
        )
        for n in SHELLS
        if (root / n).is_file()
    )
    pm = testsfound.of(root)  # the program the project's own scripts are run by
    own = [(pm + ' test' if k == 'test' and pm != 'bun' else pm + ' run ' + k) for k in SCRIPTS if k in scripts] + [
        'make ' + k for k in makes
    ]
    for path in sorted((root / '.github' / 'workflows').glob('*.y*ml')):
        own += [c for c in _run_lines(path.read_text(errors='replace', encoding='utf-8')) if CHECK.search(c)]
    for c in own + ['package.json'] * bad:
        yield c, _ok(c, {} if shell else scripts, makes, wrap, (), root)


def check_found(root):
    """(the commands offered, how many lines were looked at and not offered, how many honest ones passed the cap
    of MAX): only one simple check is offered, and a package script or make target only when its body is one."""
    pairs = list(_named(Path(root)))
    found = list(dict.fromkeys(c for c, ok in pairs if ok))
    return found[:MAX], sum(not ok for _, ok in pairs), len(found[MAX:])


def protected_names(gh, branch):
    """(the check names the branch requires today, whether they could all be read): the branch's protection and the
    rules of its rulesets. An answer that failed or a rule whose settings are not there to read is not "none"."""
    from protection.shape import read_rules

    try:
        checks = (gh.protection(branch) or {}).get('required_status_checks') or {}
        got = read_rules(gh.branch_rules(branch))
    except FactoryError:
        return [], False
    names = list(checks.get('contexts') or []) + [c.get('context') for c in checks.get('checks') or []]
    return [n for n in dict.fromkeys(names + sorted(got['checks'])) if n], not got['unreadable']


def required_names(gh, cfg):
    """(the names to keep requiring, whether they could all be read): those the branch requires that the kit does not
    require itself."""
    own = set(flow.own_checks(dict(cfg, merge_mode='job', project_required_checks=[])))
    names, read = protected_names(gh, cfg['main'])
    return [n for n in names if n not in own], read


def commands_question(root):
    """(the commands to offer as a list, the sentence to ask with): only what is one simple check is offered, and
    what was found and not offered is said in a line, so that no default holds a command that does more."""
    found, skipped, extra = check_found(root)
    left = (
        ' %d line%s of your scripts and workflows run more than a check and %s not offered.'
        % (skipped, '' if skipped == 1 else 's', 'is' if skipped == 1 else 'are')
        if skipped
        else ''
    )
    left += (
        ' %d more of them are beyond the first %d offered: type them if you want them.' % (extra, MAX) if extra else ''
    )
    left += (
        " ./gradlew and ./mvnw are your project's own wrapper." if any(c.startswith(tuple(WRAP)) for c in found) else ''
    )
    if not found:
        return (
            [],
            'I found no other plain test or lint command in your scripts or CI files.%s Which commands must stay green?'
            % left,
        )
    return found, 'These commands in your scripts and CI files each run one check: %s.%s Which must stay green?' % (
        ', '.join(found),
        left,
    )


def required_question(gh, cfg):
    """(the check names to keep requiring as a list, or None when they could not be read; the sentence to say). None is
    not "none": the answer is not to be taken as no checks, and none of the owner's is dropped."""
    names, read = required_names(gh, cfg)
    if not read:
        said = (
            'I could not read all that your %s branch requires, so I have not taken it to require nothing. Run set-up '
            'again when GitHub answers, or name the checks yourself.'
        )
        return None, said % cfg['main']
    if not names:
        return [], 'Your %s branch requires no check of its own today.' % cfg['main']
    said = "Your %s branch already requires %s. I keep requiring them and add the kit's own."
    return names, said % (cfg['main'], ', '.join(names))
