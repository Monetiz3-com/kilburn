"""freshstart.timed: of the jobs on a timer, which could not be shown harmless (they may write to the repository) and
which only run checks or reports as far as their steps show, and the timer rules that live in infrastructure code,
outside GitHub. "Only runs" is an ALLOW-LIST, never a list of write words. The job has a `permissions:` block of its
own and every `permissions:` block in it reads and grants nothing but read or none (a write only to issues, checks,
statuses or discussions); its steps are in block form; it names no secret or token (but the job's own login,
`GH_TOKEN: ${{ github.token }}`); it uses only actions on a short read-only list (checkout, setup-*, cache,
upload-artifact, download-artifact); and every command of every `run:` step is a program that only checks or reports,
or the project's own tests. Those are echo, ls, cat, pwd, true, date, uname, the test runners and linters (pytest,
ruff, flake8, mypy, pylint, eslint, tsc, jest, vitest, mocha, prettier, phpunit, rspec, rubocop, shellcheck), `go
test|vet`, `cargo test|check|clippy`, `python -m pytest|unittest|ruff`, a program's `--version`, `npm ci`, `npm test`
and `npm run NAME` (also `yarn test` and `pnpm test`), where the package file's script is read one step down and must
pass the same test, `gh issue create|comment|list|view`, `gh run list|view`, `gh pr list|view|checks`, the audits of
the package tools (`npm|pnpm|yarn audit`) and git's own reading verbs (`git log|show|diff|status|shortlog|rev-parse|
ls-files|describe`: no other `git`, and none with an option between `git` and the verb). A pipe,
`&&`, `||` and `;` start a new command and the body of a here-document is no command; a variable or a substitution in
the program's place is a command built while it runs; a script, `make`, any other `git`, `curl`, `docker`, `npx`, an
inline `python -c` or anything else is a step it does not follow. A comment is no words and a line continued with a
backslash is one line. Each job that falls says why, in a few words. It reads and says; nothing decided here lands
anything."""

import json
import re

from . import older

SAFE_GRANTS = ('issues', 'discussions')
NAMED_CHECKS = ('statuses', 'checks')  # a job holding one can post a result under the name of a required check
ISSUES = re.compile(r"issues\s*:\s*['\"]?write", re.I)
WHERE_SETTING = 'in the settings as `timers_checked`'
FLOW = re.compile(r'^\s*-\s*[{\[]|[{,]\s*(?:run|uses)\s*:|steps\s*:\s*[\[{]', re.M)  # a step written in flow form
OWN = re.compile(r'[\w-]+\s*:\s*\$\{\{\s*(?:secrets\.GITHUB_TOKEN|github\.token)\s*\}\}')  # the job's own login
SECRET = re.compile(r'secrets|token', re.I)
USES = re.compile(r'^\s*-?\s*uses\s*:\s*(\S+)', re.M)
READ_ONLY = re.compile(r'actions/(?:checkout|setup-[\w-]+|cache|upload-artifact|download-artifact)@')
PROGRAMS = set(
    'echo ls cat pwd true date uname pytest ruff flake8 mypy pylint eslint tsc jest vitest mocha prettier phpunit '
    'rspec rubocop shellcheck'.split()
)
VERSIONED = set('node python python3 ruby java go cargo npm yarn pnpm'.split())  # with `--version`
COMMANDS = set(
    'go test|go vet|cargo test|cargo check|cargo clippy|npm ci|npm audit|pnpm audit|yarn audit|git log|git show'
    '|git diff|git status|git shortlog|git rev-parse|git ls-files|git describe|gh issue create|gh issue comment'
    '|gh issue list'
    '|gh issue view|gh run list|gh run view|gh pr list|gh pr view|gh pr checks|python -m pytest|python3 -m pytest'
    '|python -m unittest|python3 -m unittest|python -m ruff|python3 -m ruff'.split('|')
)
BUILT = 'it runs a command that is built while it runs'
OUTSIDE = r'schedule_expression|aws_scheduler_schedule|google_cloud_scheduler_job|cloud_scheduler_job|cron\('
WHERE = (':(glob)**/*.tf', ':(glob)**/*.tf.json', ':(glob)**/infra/**', ':(glob)**/infrastructure/**')


def bare(text):
    """The text without its comments (a line that starts with `#`, and a `#` after a space), a continued line joined."""
    return re.sub(r'(?m)^\s*#.*$|\s#.*$', '', re.sub(r'\\\n\s*', ' ', text))


def indented(lines, i, ind):
    """The lines after `lines[i]` that are indented deeper than `ind` (blank lines between them included)."""
    out = []
    while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > ind):
        out, i = out + [lines[i]], i + 1
    return out


def commands(body):
    """The lines of every `run:` step: the value on its line, or the block that follows `run: |`; the body of a
    here-document is left out."""
    lines, out, tag = body.splitlines(), [], None
    for i, line in enumerate(lines):
        m = re.match(r'(\s*)-?\s*run\s*:\s*(.*)$', line)
        if m:
            got = indented(lines, i + 1, len(m.group(1))) if m.group(2).strip()[:1] in ('|', '>') else [m.group(2)]
            for c in got:
                if tag:
                    tag = None if c.strip() == tag else tag
                    continue
                out.append(c)
                tag = (re.search(r"<<-?\s*['\"]?(\w+)['\"]?", c) or [0, None])[1]
    return out


def permission_problem(body):
    """'' when every `permissions:` block of the file reads and grants nothing but read or none (a write only to the
    scopes of `SAFE_GRANTS`), else why not; a block that cannot be read is not shown harmless."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r'(\s*)permissions\s*:\s*(.*)$', line)
        above = [x for x in lines[:i] if x.strip() and len(x) - len(x.lstrip()) < len(m.group(1))] if m else []
        if m and not (above and re.match(r'\s*(?:with|env)\s*:\s*$', above[-1])):  # a key under `with:` is no grant
            text = '\n'.join([m.group(2), *indented(lines, i + 1, len(m.group(1)))])
            for item in (x.strip() for x in re.split(r'[,\n]', re.sub(r'[\'"{}]', '', text))):
                k = re.fullmatch(r'([\w-]+)\s*:\s*([\w-]+)', item)
                if item.lower() == 'write-all' or (
                    k and k[2].lower() not in ('read', 'none') and k[1] not in SAFE_GRANTS
                ):
                    return 'it grants a write (%s)%s' % (
                        item[:30],
                        ': it could post a result under the name of a required check'
                        * bool(k and k[1] in NAMED_CHECKS),
                    )
                if item and item != 'read-all' and not k:
                    return 'I could not read its permissions'
    return ''


def refuse(line, read, depth=0):
    """'' when every command of the line only checks or reports, else why not, in a few words."""
    for part in re.split(r'&&|\|\||[;|]', line):
        w = part.split()
        while len(w) > 1 and re.fullmatch(r'\w+=\S*', w[0]):
            w = w[1:]  # a variable set for one command
        if not w:
            continue
        said = 'it runs `%s`, which I do not follow' % ' '.join(w[:2])[:40]
        if '$(' in part or '`' in part or '$' in w[0]:
            return BUILT
        name = 'test' if w[1:2] == ['test'] else w[2] if w[1:3][:1] == ['run'] and len(w) > 2 else ''
        if w[0] in ('npm', 'yarn', 'pnpm') and name and not depth:  # the project's own script, read one step down
            scripts = (lambda t: t.get('scripts') if isinstance(t, dict) else None)(
                _json(read('package.json') if read else '')
            )
            if not isinstance(scripts, dict) or not isinstance(scripts.get(name), str):
                return 'it runs `%s`, whose script I could not read' % ' '.join(w[:3])[:40]
            if why := refuse(scripts[name], read, 1):
                return 'it runs `%s`, which %s' % (' '.join(w[:3])[:40], why.replace('it runs', 'runs', 1))
        elif not (
            w[0] in PROGRAMS
            or (w[0] in VERSIONED and w[1:2] in (['--version'], ['-V']))
            or ' '.join(w[:2]) in COMMANDS
            or ' '.join(w[:3]) in COMMANDS
        ):
            return said
    return ''


def _json(text):
    try:
        return json.loads(text or '')
    except ValueError:
        return None


def why(text, read=None):
    """'' when the workflow is shown to only run checks or reports (see the top), else why it could not be shown."""
    body = bare(text)
    if not re.search(r'^permissions:', body, re.M):
        return 'it has no permissions block of its own (add `permissions: contents: read` to it)'
    if bad := permission_problem(body):
        return bad
    if FLOW.search(body):
        return 'I could not read its steps (a step written in flow form)'
    if any('/.github/workflows/' in u for u in USES.findall(body)):
        return 'it calls another workflow, which I do not read'
    if SECRET.search(OWN.sub('', body)):
        return "it names a secret or a token beyond the job's own login (if it is safe, name it %s)" % WHERE_SETTING
    if bad := next((u for u in USES.findall(body) if not READ_ONLY.match(u)), ''):
        return 'it uses %s, which I do not know' % bad[:40]
    if ISSUES.search(body):  # a job that can write issues runs nothing but `gh issue` (the kit's cards are issues)
        step = next(
            (
                p
                for c in commands(body)
                for p in re.split(r'&&|\|\||[;|]', c)
                if ' '.join(p.split()[:2]) != 'gh issue' and p.strip()
            ),
            '',
        )
        if step:
            return (
                'it can write issues, but it runs `%s`, which is no `gh issue` command'
                % ' '.join(step.split()[:2])[:40]
            )
    return next((r for r in (refuse(c, read) for c in commands(body)) if r), '')


def shown(text, read=None):
    """True when `why` finds nothing: the one question `adoption.timers.harmless` asks."""
    return not why(text, read)


def split(root, cfg, merging=()):
    """(the timed workflows not shown harmless, those shown to only run, why each of the first could not be shown): the
    first are what set-up asks the administrator to stop (less those `timers_checked` lists), the others are a note."""
    from adoption import timers  # at the call: that package loads this one

    from sfk import tasks

    ref = 'refs/remotes/origin/' + (cfg.get('main') or 'main')
    read = lambda p: tasks.show(root, ref, p)  # noqa: E731
    listed = older.run_command(['git', '-C', str(root), 'ls-tree', '--name-only', '-z', ref, '--', timers.FOLDER])
    texts = {x.rsplit('/', 1)[-1]: read(x) or '' for x in listed.stdout.split('\0') if x.endswith(('.yml', '.yaml'))}
    timed = {n: why(t, read) for n, t in texts.items() if timers.TIMED.search(t)}
    runs = [n for n, w in timed.items() if not w]
    held = list(dict.fromkeys([n for n, _ in timers.on_main(root, cfg)] + [m for m in merging if m not in runs]))
    opens = " (it can open issues; check it does not use the factory's label)"
    return (
        held,
        [n + opens * bool(ISSUES.search(bare(texts[n]))) for n in runs],
        ['%s: %s' % (n, timed.get(n) or 'it merges or pushes by itself') for n in held],
    )


def outside(root):
    """The files of infrastructure code that define a timer (a schedule expression)."""
    return older.grep(root, OUTSIDE, within=WHERE)
