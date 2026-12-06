"""The files that tell an AI how to work in an old project: found, graded and said in two groups, and what the owner
keeps of them. It reads, lists and asks; what hides a file from an agent is the core's."""

import re
from collections import Counter
from pathlib import Path

from sfk import surfacerules
from sfk.common import run as run_command

from . import grade, surfacenames

FOLDERS = tuple(n.lower() for n in surfacenames.NAMES if n.endswith('/'))  # the one list: `surfacenames`
BIG = 200_000  # a file larger than this is never read: it is hidden for its size


def kits(root, path):
    """True for the kit's own map, today's or an older copy: install writes it, so it is not an old instruction file."""
    from onboarding import install  # at the call: the wizard imports this module

    return install.map_state(
        root, {}, path, lambda: (Path(root) / path).read_text(errors='replace', encoding='utf-8')
    ) in (
        'own',
        'older',
    )


SEEN = []  # [(listing, the files it holds)]: the look asks twice of one tree, and a very large one takes seconds
NAMED = re.compile('|'.join(re.escape(n.lower().strip('/').rstrip('*')) for n in surfacenames.NAMES))  # a superset


def held(listing):
    """The files of `listing` that the usual names hold (a path that holds none of the names is not asked of each)."""
    if SEEN and SEEN[0][0] == listing:
        return SEEN[0][1]
    got = sorted(x for x in listing if x and NAMED.search(x.lower()) and surfacerules.holds(x, {}))
    SEEN[:] = [(listing, got)]
    return got


def find(root):
    """(instruction files, other tool files): the first are graded, the others (a tool's folder, a tool-server file, a
    hook folder) carry hooks, skills or servers and are always among those to hide."""
    listing = run_command(['git', '-C', str(root), 'ls-files', '-z']).stdout.split('\0')
    held_ = held(listing)  # at any depth, as the look counts it
    inside = lambda x: any('/' + f.strip('/') + '/' in '/' + x.lower() for f in FOLDERS)  # noqa: E731
    named = [x for x in held_ if x.lower().endswith(('.md', 'rules')) and not inside(x)]
    return [x for x in named if not kits(root, x)], [x for x in held_ if x not in named]  # the kit's own map is neither


CAP = 5  # a printed list is this many names and a count; a tool folder with more hidden files than this is one entry


def folded(names):
    """`names` (the files to hide) with each tool folder of `FOLDERS` that holds more than CAP of them as the one entry
    `folder/` (every tracked file in a tool folder is among them, so it is wholly hidden), and a file kept as an entry
    of its own where its folder is not: the same files are hidden, and `hiding.files` reads a folder as all it holds."""
    top = {x: next((x[: len(d)] for d in FOLDERS if d.endswith('/') and x.lower().startswith(d)), '') for x in names}
    many = {d for d, n in Counter(top.values()).items() if d and n > CAP}
    return sorted({top[x] if top[x] in many else x for x in names})


LISTFILE = '.factory/hidden-files.txt'  # the whole list, written with the rest of set-up's files after the owner's yes


def shown(entries, files):
    """The entries as the words of a sentence: five and a count, the whole list in a file the words name."""
    if len(entries) <= CAP and len(entries) == files:
        return ', '.join(entries)
    head = ', '.join(entries[:CAP]) + (' and %d more' % (len(entries) - CAP) if len(entries) > CAP else '')
    return '%s (%d files in all; the whole list is written to %s when set-up is done)' % (head, files, LISTFILE)


def skipped(root):
    """How many files named like the old way lie under dependency, generated or fixture folders: not counted."""
    listing = run_command(['git', '-C', str(root), 'ls-files', '-z']).stdout.split('\0')
    led = ['/' + '/'.join(c.rstrip(' .') for c in x.lower().split('/')) for x in listing if x]
    return sum(
        surfacenames.apart(p) and any(surfacenames.matches(p, e, False) for e in surfacenames.LOWER) for p in led
    )


def offers(root, keep_lines):
    """{file: [the candidate lines offered to the owner]} for the instruction files `find` lists, from their first
    `keep_lines` lines; a file larger than `BIG` offers nothing."""
    out = {}
    for x in find(root)[0]:
        f = Path(root) / x
        text = f.read_text(errors='replace', encoding='utf-8') if f.is_file() and f.stat().st_size <= BIG else ''
        out[x] = grade.rules('\n'.join(text.splitlines()[:keep_lines]))
    return out


HONEST = (
    '  Your own chats in this folder still see these files, and a chat opened in the old folder loads what it finds '
    'there. Which lines are offered is a filter by rules, not a proof, so read each one; a file without a known name '
    'is not looked at.'
)
OFFER = (
    'These lines from your old instruction files look like plain style rules. Type yes to each one you want the '
    "factory's agents to follow; everything else stays hidden from them."
)


def ask(a, cfg, root):
    """What the owner decides about the old files: every file found is proposed to be hidden from the kit's agents
    (the paths and the choice), and the candidate lines are offered one by one (the yes of each is the owner's typed
    answer; they come back as `_rules`, which set-up turns into conventions). {} when there are none."""
    from onboarding.wizard import YES_NO, _yes  # at the call: the wizard imports freshstart

    offered = offers(root, int(cfg.get('keep_file_lines') or 40))
    every = sorted(set(offered) | set(find(root)[1]))
    hidden = folded(every)
    if not hidden:
        return {}
    a.out("These files tell an AI how to work here. Hidden from the factory's agents: " + shown(hidden, len(every)))
    n = sum(map(len, offered.values()))
    a.out('  Offered to you: %d line%s.' % (n, 's' * (n != 1)))
    a.out(HONEST)
    a.extra.add('hide_old_files')
    yes = _yes(
        a('hide_old_files', "Hide these files from the kit's agents (they stay in your project) (y/n)", 'y', YES_NO)
    )
    carried = {}
    if any(offered.values()):
        a.out(OFFER)
    for name, lines in offered.items():
        carried[name] = []
        for i, rule in enumerate(lines):
            key = 'keep_rule:%s:%d' % (name, i)
            a.extra.add(key)
            if _yes(
                a(
                    key,
                    '%s says: "%s". Write exactly this line into the kit\'s conventions (y/n)' % (name, rule),
                    'n',
                    YES_NO,
                )
            ):
                carried[name].append(rule)
    return {
        'agent_surfaces': hidden if yes else every,
        'surface_choice': 'hidden' if yes else 'visible',
        '_rules': carried,
        '_hidden_list': every * bool(len(hidden) > CAP or len(hidden) != len(every)),
    }  # a folder entry only where it is hidden
