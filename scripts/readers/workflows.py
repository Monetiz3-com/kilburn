"""The workflows of a project that run by themselves: each timer with what it costs a month, and the ones that merge or
push, the project's own merge process. Read by doctor and by set-up."""

import re
from fnmatch import fnmatchcase
from pathlib import Path

from sfk.words import say

CRON = re.compile(r"^[ \t]*-?[ \t]*cron:[ \t]*['\"]?([^'\"#\n]+)['\"]?[ \t]*(?:#.*)?$", re.M)


UNREAD = 'a schedule in a form not read here'  # a timer whose cron the line test does not find is still a timer
DAYS = {d: i for i, d in enumerate('SUN MON TUE WED THU FRI SAT'.split())}


def _field(text, low, high):
    """How many values a cron field names (`*`, `*/n`, `a,b`, `a-b`, `a-b/n`)."""
    n = 0
    for part in text.split(','):
        step = 1
        if '/' in part:
            part, _, st = part.partition('/')
            step = int(st) if st.isdigit() and int(st) > 0 else 1
        a, b = (low, high) if part == '*' else tuple(int(x) for x in (part.split('-') + [part])[:2])
        n += len(range(a, b + 1, step))
    return n


def cron_runs_per_month(expr):
    """About how many runs a month a cron schedule starts (a month is 30 days); None when it cannot be read."""
    f = expr.split()
    if len(f) != 5:
        return None
    f[4] = re.sub(r'(?i)[a-z]{3}', lambda m: str(DAYS.get(m.group(0).upper(), m.group(0))), f[4])  # MON-FRI
    try:
        per_day = _field(f[0], 0, 59) * _field(f[1], 0, 23)
        days = (
            30.0 if f[2] == '*' and f[4] == '*' else _field(f[2], 1, 31) if f[2] != '*' else 30 * _field(f[4], 0, 6) / 7
        )
    except ValueError:
        return None
    return int(per_day * days)


def scheduled_workflows(root):
    """[(file, cron, runs a month)] for each timer in the repository's workflows."""
    out = []
    for path in sorted((Path(root) / '.github' / 'workflows').glob('*.y*ml')):
        text = path.read_text(errors='replace', encoding='utf-8')
        if re.search(r'(?<![\w.-])schedule(?![\w-])', text):  # the word, as adoption/timers.py reads it
            out += [(path.name, c.strip(), cron_runs_per_month(c)) for c in CRON.findall(text) or [UNREAD]]
    return out


ON = re.compile(r'^(?:on|"on"|\'on\')[ \t]*:[ \t]*(.*)$', re.M)  # the key, plain or quoted
ALIAS = re.compile(r'(?:^|[\s\[{,:-])\*[\w-]+')  # a YAML alias: what it stands for is not followed, so it counts
BRANCHES = re.compile(r'(?<![\w-])branches[ \t]*:[ \t]*([^\n]*)((?:\n[ \t]*-[ \t]*[^\n]*)*)')


def _on_block(text):
    """The workflow's `on` key as text (a word, a list, a block map or a flow map), comments out; None without it."""
    m = ON.search(text)
    if not m:
        return None
    block = [m.group(1)]
    for line in text[m.end() :].split('\n')[1:]:
        if line.strip() and not line.startswith((' ', '\t', '-', '#')):
            break
        block.append(line)
    return re.sub(r'[ \t]#.*', '', '\n'.join(block))


def _runs_on(block, event):
    return bool(re.search(r'(?<![\w./-])%s(?![\w/-])' % event, block))


def _push_part(block):
    """The text under a `push:` key (a flow or a block map); '' when push is a word or an item of a list."""
    m = re.search(r"""(?<![\w-])['"]?push['"]?[ \t]*:""", block)
    if not m:
        return ''
    rest, depth = block[m.end() :], 0
    if rest.lstrip(' \t').startswith('{'):
        for i, ch in enumerate(rest):
            depth += (ch == '{') - (ch == '}')
            if ch == '}' and depth == 0:
                return rest[: i + 1]
    key = len(re.match(r'[ \t]*', block[block.rfind('\n', 0, m.start()) + 1 :]).group())
    lines = rest.split('\n')
    end = next((n for n, ln in enumerate(lines) if n and ln.strip() and len(ln) - len(ln.lstrip()) <= key), len(lines))
    return '\n'.join(lines[:end])


def _starts_on(block, branch):
    """Whether a push to `branch` starts a workflow whose `on` is `block`. When unsure it says yes: an alias, a branch
    list that says nothing about the branch, a pattern fnmatch reads wider than GitHub does."""
    if ALIAS.search(block) or not _runs_on(block, 'push'):
        return bool(ALIAS.search(block))
    found = [
        i.strip().lstrip('-').strip().strip('\'"')
        for m in BRANCHES.finditer(_push_part(block))
        for i in re.split(r'[,\[\]{}\n]', m.group(1) + m.group(2))
    ]
    found = [i for i in found if i and not i.startswith('!')]
    return not found or any(fnmatchcase(branch, i) for i in found)


def push_workflows(root, branch):
    """([starts on a push to `branch`], [may run after another workflow or a release]): file names. A push with no list
    of branches starts on every push; one that only the other trigger names is listed in the second."""
    first, later = [], []
    for path in sorted((Path(root) / '.github' / 'workflows').glob('*.y*ml')):
        block = _on_block(path.read_text(errors='replace', encoding='utf-8'))
        if block is None:
            continue
        if _starts_on(block, branch):
            first.append(path.name)
        elif _runs_on(block, 'workflow_run') or _runs_on(block, 'release'):
            later.append(path.name)
    return first, later


def push_words(root, branch):
    """What is said before `protect` does anything about the workflows a push or a release would start; '' for none."""
    first, later = push_workflows(root, branch)
    out = []
    if first:
        out.append(
            say(
                'This project has a workflow that starts when something is pushed to %s (%s)'
                % (branch, ', '.join(first)),
                'A commit straight to %s would start it, a deploy if it deploys' % branch,
                'protect never commits to %s: the owners file goes in by pull request' % branch,
            )
        )
    if later:
        out.append(
            say(
                'These workflows may run after another workflow or a release (%s)' % ', '.join(later),
                'They are not read further here, so one of them may still start a deploy',
                'Read them before you merge the owners file',
            )
        )
    return '\n'.join(out)


MERGES = re.compile(r'git push|gh pr merge|auto-merge|/merge\b|merge_method|gh api[^\n]{0,300}git/refs')


def timed_mergers(root):
    """[(workflow file, the label it reads or '')] for each workflow on a timer that merges or pushes: the project's own
    merge process that no label event starts."""
    found = []
    for name in sorted({n for n, _, _ in scheduled_workflows(root)}):
        text = (Path(root) / '.github' / 'workflows' / name).read_text(errors='replace', encoding='utf-8')
        if MERGES.search(text):
            found.append((name, (re.search(r'--label[= ]\s*[\'"]?([^\'"\s]+)', text) or [0, ''])[1]))
    return found
