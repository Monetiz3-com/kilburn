"""What decides an acceptance line: the one rule for a plan and a spec. A line names what decides it when it holds a
test (a path under `tests/`, a `test_<word>` name, `file::name`), a command (text in backticks that starts with a word
the kit can read as one) or a check (`check: <name>`). A line the rule refuses is told why, and that editing it
reopens an open card. The spec side refuses; the plan side notes (a test does not exist yet when a plan is written),
and refuses only new lines when the owner chooses `plan_acceptance: refuse`."""

import json
import re
from pathlib import Path

from reviewing.goalcontract import is_placeholder

from sfk import tasks
from sfk.common import FactoryError, command_words, git

REOPENS = 'an acceptance line changed on a task with an open card reopens that card once'
TICKS = re.compile(r'`([^`\n]+)`')
CHECK = re.compile(r'\bcheck:\s*\w[\w.-]*', re.I)
HEADING = re.compile(r'^ {0,3}(#+)\s*(.*?)\s*#*\s*$')
ITEM = re.compile(r'^\s*(?:[-*]|\d+[.)])\s+(.*\S)\s*$')
TOKEN = re.compile(r'[\w./+~-]+(?:::\w+)?')
ASSIGN = re.compile(r'[A-Za-z_]\w*=\S*$')  # `CI=1 pytest`: the word before the command
COMMAND = re.compile(r'(?:\.{0,2}/)?[A-Za-z_][\w.+-]*(?:/[\w.+-]+)*$')  # `make`, `scripts/check.sh`, `/usr/bin/python3`
SEGMENT = re.compile(r'(?:^|/)(?:tests?|__tests__)(?:/|$)')  # a folder of tests: tests/, src/test/java/, __tests__/
SPECFILE = re.compile(r'specs?/(?:[\w.-]+/)*[\w.-]+\.\w+')  # the Ruby shape: a spec/ folder at the root, with a file
GENERIC = (
    'Case|Suite|Class|Cases|Suites|Runner|Data|Helper|Fixture|Double|Util|Utils|Harness'  # `TestCase style` is prose
)
TESTFILE = re.compile(
    r'(?:test_\w+(?:\.\w+)*|[\w.-]+(?:\.(?:test|spec)|_(?:test|spec))\.\w+|[A-Z]\w*Tests?(?:\.\w+)?'
    r'|Test(?!(?:%s)\b)[A-Z]\w*|Test[A-Z]\w*\.\w+)' % GENERIC
)
EXT = r'\.(?:sh|bash|py|js|mjs|ts|rb|pl|php|ps1|bat|cmd)'
SCRIPT = re.compile(
    r'\.{1,2}/\w[\w./+-]*'  # ./run.sh, ../tools/verify.py: a name after the slash
    r'|(?:bin|scripts?|tools?|ci)/(?:[\w.-]+/)*(?:[a-z][a-z0-9_-]*|[\w.-]+%s)'  # bin/verify: not README
    r'|[\w.-]+(?:/[\w.-]+)*%s' % (EXT, EXT)
)


def command_of(tick):
    """The first word of a backticked command, or '': a leading `$ ` and `NAME=value` words are not part of it, a
    parenthesised command is read inside its brackets, and a word with a slash is a path to a script."""
    text = tick.strip()
    text = text[2:].lstrip() if text.startswith('$ ') else text
    text = text[1:-1].strip() if len(text) > 2 and text.startswith('(') and text.endswith(')') else text
    try:
        words = command_words(text)
    except FactoryError:
        return ''
    while words and ASSIGN.match(words[0]):
        words = words[1:]
    first = (
        re.split(r'[;&|]', words[0], maxsplit=1)[0] if words else ''
    )  # `pytest; echo $?` is read by its first command
    return first if COMMAND.match(first) else ''


def token_kind(token, root=None):
    """`test` or `command` for a word of a line that is a test or a script (a path, a file, a `file::name`), else ''.
    An absolute path (`/api/orders`, `/tmp`) is a command only when it is a file of the project (`root` is given)."""
    token = token.rstrip('.,;:')
    if '::' in token or TESTFILE.fullmatch(token.rsplit('/', 1)[-1]) or SPECFILE.fullmatch(token):
        return 'test'
    if '/' in token and SEGMENT.search(token):
        return 'test'
    if token.startswith('/'):
        return 'command' if root and (Path(root) / token.lstrip('/')).is_file() else ''
    return 'command' if '/' in token and SCRIPT.fullmatch(token) else ''


def names_decider(line, root=None):
    """`command`, `test`, `check`, or '' when the line names none of the three (or is no more than a placeholder).
    `root` is the project, where a spec can say whether an absolute path names one of its files."""
    if is_placeholder(line):
        return ''
    if any(command_of(tick) for tick in TICKS.findall(line)):
        return 'command'
    kinds = [token_kind(t, root) for t in TOKEN.findall(TICKS.sub(' ', line))]
    if 'test' in kinds or 'command' in kinds:
        return 'test' if 'test' in kinds else 'command'
    return 'check' if CHECK.search(line) else ''


def sentence(i, line):
    """Why line `i` is refused, as one sentence that starts with its place: said the same on a plan and a spec."""
    return (
        'acceptance line %d names nothing that decides it (a test, a command in backticks or `check: <name>`): %r. %s'
        % (
            i,
            line.strip()[:60],
            REOPENS[0].upper() + REOPENS[1:],
        )
    )


def section(text):
    """[(line number, text)] of the bullets under the contract's `## Acceptance` heading (outside code fences), or None
    when it has no such heading: a contract that does not use the section is not read for it."""
    out, inside, fenced, seen = [], False, False, False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(('```', '~~~')):
            fenced = not fenced
        elif fenced:
            continue
        elif m := HEADING.match(line):
            inside = len(m.group(1)) == 2 and m.group(2).lower() == 'acceptance'
            seen = seen or inside
        elif inside and (item := ITEM.match(line)):
            out.append((n, item.group(1)))
    return out if seen else None


def spec_problems(text, task_dir):
    """The problems of a contract's `## Acceptance` section: a line that names nothing that decides it, and a test path
    a line names that is neither a file of the project nor listed under the design part's `Tests`. The rule reads only
    the lines and the tests they name: a test file no line names is never refused."""
    lines = section(text)
    if not lines:
        return []
    task_dir = Path(task_dir)
    root = task_dir.parents[2] if len(task_dir.parents) > 2 and task_dir.parent.name == 'tasks' else None
    listed = tasks.design_names(text).get('Tests', [])
    out = []
    for i, (n, line) in enumerate(lines, 1):
        if not names_decider(line, root):
            out.append('line %d: %s' % (n, sentence(i, line)))
            continue
        for path in sorted({m.rstrip('.,;:') for m in re.findall(r'(?<![\w/.-])tests?/[\w./-]*\w', line)}):
            held = (root / path).exists() if root else True
            if not held and not any(path == x.rstrip('/') or path.startswith(x.rstrip('/') + '/') for x in listed):
                out.append(
                    'line %d: the test "%s" is not in the spec (not a file of this project, not listed under Tests)'
                    % (n, path)
                )
    return out


def lines_on_main(root, ref, wave_dir):
    """The acceptance lines of the wave files on `ref`: a line already there is never refused as new. None when git
    cannot list `ref`: what is new is not known then, so nothing is refused."""
    listed = git(root, 'ls-tree', '--name-only', ref, wave_dir.rstrip('/') + '/', check=False)
    if listed.returncode != 0:
        return None
    names = listed.stdout.split()
    found = set()
    for name in names:
        try:
            data = json.loads(tasks.show(root, ref, name) or '{}')
        except ValueError:
            continue
        for t in (data.get('tasks') if isinstance(data, dict) else None) or []:
            found |= {x for x in (t.get('acceptance') if isinstance(t, dict) else None) or [] if isinstance(x, str)}
    return found


def note_of(where, weak, total):
    """One note for a task: how many of its acceptance lines name no test, command or check, and which."""
    n = len(weak)
    count = (
        'its one acceptance line names no test, command or check'
        if total == 1
        else 'none of its %d acceptance lines names a test, command or check' % total
        if n == total
        else '%d of its %d acceptance lines name no test, command or check (line%s %s)'
        % (n, total, '' if n == 1 else 's', ' and '.join(', '.join(str(i) for i, _ in weak).rsplit(', ', 1)))
    )
    return '%s: %s: name what decides each, a test file, a command in backticks or `check: <name>`. %s' % (
        where,
        count,
        REOPENS[0].upper() + REOPENS[1:],
    )


def plan_lines(parsed, texts, line_of, on_main, refuse, readable):
    """(problems, notes) of the acceptance lines of a plan's wave files. A line `readable` already refuses is left to
    it. With `refuse` set, a line that is not on main is a problem of its own; every other line that names no decider
    is in one note for its task (never one for each line). A line that is on main is never refused (the queue checks
    the plan on main every pass), and with `on_main` None (git could not say what is on main) nothing is refused."""
    problems, notes = [], []
    for path, w in parsed.items():
        for t in (w.get('tasks') if isinstance(w, dict) else None) or []:
            if not isinstance(t, dict):
                continue  # the plan check refuses a wave whose tasks are not objects, in its own words
            accept = t.get('acceptance') if isinstance(t.get('acceptance'), list) else []
            lines = [(i, x) for i, x in enumerate(accept, 1) if isinstance(x, str) and x.strip()]
            weak = [(i, x) for i, x in lines if not names_decider(x) and not readable(x)]
            where = '%s:%d: task %s' % (path, line_of(texts[path], t.get('id')), t.get('id'))
            fresh = [(i, x) for i, x in weak if refuse and on_main is not None and x not in on_main]
            problems += ['%s: %s' % (where, sentence(i, x)) for i, x in fresh]
            if rest := [x for x in weak if x not in fresh]:
                notes.append(note_of(where, rest, len(lines)))
    return problems, notes
