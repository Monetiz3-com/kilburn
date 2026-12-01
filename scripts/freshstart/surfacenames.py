"""freshstart.surfacenames: what the gate on the old way's files reads and says (`sfk/surfacerules.py` decides). The
names are the usual ones; the setting `agent_surfaces` adds the project's own. An entry ending in `/` is a folder, at
any depth; any other is a file name, at any depth, or a path from the top; one ending in `*` is the start of a name."""

import re

NAMES = (
    'CLAUDE.md',
    'AGENTS.md',
    'GEMINI.md',
    '.cursorrules',
    '.windsurfrules',
    '.mcp.json',
    '.claude/',
    '.codex/',
    '.cursor/',
    '.agents/',
    '.githooks/',
    '.husky/',
    '.github/copilot-instructions.md',
    '.github/instructions/',
    '.clinerules',
    '.roo/',
    '.aider*',  # an entry ending in `*` is a name's start
    '.continue/',
    'CLAUDE' + '.local.md',
    'AGENT.md',
    'CONVENTIONS.md',
    'AGENTS.override.md',
    '.junie/',
    '.zed/',
    '.vscode/settings.json',
    'QWEN.md',
    'COPILOT.md',
    '.rules',
    '.windsurf/',
    '.kiro/',
    '.amazonq/',
    '.gemini/',
)
LOWER = {n.lower() for n in NAMES}
TOP = ('/.husky', '/.githooks', '/.vscode/settings.json', '/.zed')  # common to other tools: counted from the top only
APART = {
    'fixtures',
    'fixture',
    '__fixtures__',
    'out',
}  # a folder of test data; the kit's own list of dependency folders too


def apart(p):
    """True when the lower-cased path `p` (led by `/`) lies under a dependency, generated or fixture folder."""
    from readers import langs  # at the call: the readers load this module's neighbours

    from sfk.common import GENERATED_DIRS  # the kit's own list of folders a build writes

    return bool((langs.ALWAYS_SKIPPED | GENERATED_DIRS | APART) & set(p.split('/')[:-1]))


def matches(p, e, skip=True):
    """True when the lower-cased path `p` (led by `/`) is held by the entry `e`. The usual names hold at any depth,
    not under a dependency, generated or fixtures folder (unless `skip` is off, to count what was left out), and a
    name common to other tools (`TOP`, where the look counted it before) only from the top of the project; an entry
    of the project's own holds as chosen."""
    f = '/' + e.strip('/')
    if not e.endswith('*') and f[1:] not in p:  # every other way of holding names it: most paths stop here, at once
        return False
    if skip and e in LOWER and apart(p):
        return False
    if e.endswith('*'):
        return any(x.startswith(e[:-1]) for x in p.split('/'))
    if e in LOWER and f in TOP:
        return p.startswith(f)
    return p.endswith(f) or (e.endswith('/') and f + '/' in p) or (e not in LOWER and f + '/' in p)


NOT_CHECKED = ('.githooks/', '.husky/', '.vscode/settings.json', '.zed/')  # named in a check, no old instruction


def ere(text):
    """`text` as a POSIX extended expression that matches it literally: only what means something in one is escaped
    (Python's `re.escape` also writes `\\-`, `\\ ` and `\\#`, which a Mac's `git grep -E` reads in its own way)."""
    return re.sub(r'([.^$*+?{}\[\]\\|()])', r'\\\1', text)


PATTERN = '|'.join(  # for `git grep -E`: what a check names when it reads an old instruction file
    ere(n.rstrip('*/')) + ('/' if n.endswith('/') else '') for n in NAMES if n not in NOT_CHECKED
)
CHOOSE = (
    'This project holds files that tell an AI how to work (%s), and nobody has said what to do with them'
    ' (surface_choice is empty)'
)
CHOOSE_MEANS = 'No agent starts, because it would start on the old way without your word'
CHOOSE_TODO = (
    'Run set-up or doctor to look at them and choose: a new home, in place with the files hidden, or in place with '
    'them visible. The names are a list of known ones, not a measure of what a tool loads'
)
FOUND = (
    'This project holds files that tell an AI how to work (%s) that nobody has chosen what to do with: they were not '
    'there when you chose, or set-up never listed them'
)
BESIDE = " (holds your own lines beside the kit's map)"
OLDER = " (an older copy of the kit's map)"
BLIND = (
    'The names of the files on main could not all be looked at (they could not be read, or there are more than %d), so '
    'nobody can say whether files that tell an AI how to work are there'
)
SCOPE = (
    '%s is a file that tells an AI how to work (or is named like one): only you change it, and a change an agent made '
    'to it does not land'
)
OLDER_SAID = "%s holds an older copy of the kit's map"
OLDER_MEANS = "No agent starts, because the kit cannot tell an older copy of its own map from someone else's text"
OLDER_TODO = 'Run `factory install --tool %s` in this folder again'


def few(names, n=5):
    """The first five names, each whole, and how many more."""
    return ', '.join(names[:n]) + (' and %d more' % (len(names) - n)) * (len(names) > n)


def found(names, limit):
    """(what was found, what it means, what to do): for the files that nobody has chosen about, for an older copy of
    the kit's own map (written again by install), and for a tree that could not all be looked at (`names` empty)."""
    older = [n[: -len(OLDER)] for n in names if n.endswith(OLDER)]
    if names and not [n for n in names if not n.endswith(OLDER)]:
        from sfk.adapters import INSTALL_TARGETS

        tool = next((t for t, v in INSTALL_TARGETS.items() if v['instructions'] == older[0]), 'NAME')
        return OLDER_SAID % ', '.join(older[:3]), OLDER_MEANS, OLDER_TODO % tool
    what = FOUND % few([n for n in names if not n.endswith(OLDER)]) if names else BLIND % limit
    return what, CHOOSE_MEANS, CHOOSE_TODO
