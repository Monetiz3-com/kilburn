"""Words and small readers for how set-up ends and what it says of an older install (no connection, the cut of a
before/after line, the state before a pull, an install step, the empty guards). It decides nothing."""

import re
from pathlib import Path

NO_NET = (  # what a tool's own words show of a missing connection
    r'error connecting|check your internet|could not resolve|name resolution|network is unreachable|enotfound'
    r'|getaddrinfo|eai_again'
)
GITHUB_NO_NET = (
    NO_NET,
    'there is no connection to GitHub from this computer',
    'Check the connection, then run it again',
)


def around(old, new, room=24):
    """(old, new) as short texts cut round the first place they differ and the last, so both sides show what changed."""
    old, new = str(old), str(new)
    top = min(len(old), len(new))
    p = next((i for i in range(top) if old[i] != new[i]), top)
    s = next((i for i in range(top - p) if old[-1 - i] != new[-1 - i]), top - p)

    def cut(t):
        mid = t[p : len(t) - s]
        long = len(mid) > 2 * room
        tail = '' if long else t[len(t) - s : len(t) - s + room]
        return (
            ('...' * (p > room)) + t[max(0, p - room) : p] + mid[: 2 * room] + '...' * long + tail + '...' * (s > room)
        )

    return cut(old), cut(new)


def old_tests(files):
    """What is said of the files that read older settings, and the item for the administrator."""
    named = ', '.join(files)
    return (
        "These files of the project read the older install's settings (%s). They belong to the older install and will "
        'fail once those settings change; "retire or update these tests" is on the list for whoever administers GitHub.'
        % named,
        'Retire or update these tests, which belong to the older install: %s. They read the settings it left and fail '
        'once those change.' % named,
    )


def key_advice(readers=None):
    """The end of the advice for an unknown key: take it out, unless the project's own tests read the file."""
    from freshstart import older

    from sfk import common

    try:
        files = readers if readers is not None else older.readers(common.project_root(), common.config_path())
    except (common.FactoryError, OSError):
        files = []
    if files:
        return '; do not take that key out, because %s read the settings and would fail' % ', '.join(files)
    return ', or take that key out'


def changed(root, run):
    """{path: hash of its text} of every file git shows changed or new in the working copy now."""
    from freshstart import madeby

    out, got = {}, run(['git', '-C', str(root), 'status', '--porcelain', '-z', '-uall']).stdout.split('\0')
    for x in got:
        if len(x) > 3:
            f = Path(root) / x[3:]
            out[x[3:]] = madeby.digest(f.read_bytes()) if f.is_file() else ''
    return out


def report_changes(root, then, run, say):
    """What is left of the working copy when set-up ends, as `then` (the changes there before it wrote anything) had it.
    Set-up's own writes are put back by its journal. A file an earlier run left, holding exactly what the kit's own
    record says it wrote, goes back to what git holds. Anything else that changed while it ran is the owner's or a
    chat's: it is said, and never touched."""
    from freshstart import madeby

    from sfk import plan

    record = madeby.made_record(root)
    mine, seen = record.get('files') or {}, []
    for name, now in changed(root, run).items():
        if name == plan.PRD and record.get(
            'master_markers'
        ):  # the two lines the owner said yes to: set-up's write, kept
            continue
        if name in then and mine.get(name) == now:
            held = run(['git', '-C', str(root), 'ls-files', '--error-unmatch', '--', name]).returncode == 0
            run(['git', '-C', str(root), 'checkout', 'HEAD', '--', name]) if held else (Path(root) / name).unlink()
        elif then.get(name) != now:
            seen.append(name)
    if seen:
        say('These changed while set-up ran, and I did not touch them: %s.' % ', '.join(sorted(seen)))


def pull_line(root, rels, run):
    """What is true of the working copy after set-up put it back: a tracked file the pull request brings that holds the
    owner's changes stops `git pull`; an untracked one may (it does not when its text is the same); else nothing is."""
    got, held = iter(run(['git', '-C', str(root), 'status', '--porcelain', '-z', '--', *rels]).stdout.split('\0')), []
    for x in got:
        if x.strip():
            held.append((x[:2], x[3:]))
            if x[0] in 'RC':  # a rename or a copy: the old name is the next field
                held.append((x[:2], next(got, '')))
    sure, maybe = [n for c, n in held if c != '??'], [n for c, n in held if c == '??']
    head = 'Your working copy is as it was: the settings and files arrive when you merge the pull request and pull main'
    if run(['git', '-C', str(root), 'status', '--porcelain', '--', 'docs/program/PRD.md']).stdout.startswith(
        (' M', 'M')
    ):
        head = head.replace(
            'as it was:',
            'as it was, but for docs/program/PRD.md (set-up added its two marker lines: it is yours to commit, and '
            'it is not in the pull request):',
        )
    if not (sure or maybe):
        return head + ', and nothing here is in the way of that pull.'
    said = [head]
    if sure:
        said.append(
            ', but `git pull` will be refused while these files hold changes of yours that the pull also brings:'
        )
        said.append(' %s' % ', '.join(sure))
    if maybe:
        said.append(
            '%s may be refused for files git does not track (not when their text is the same): ' % (',' * bool(sure))
        )
        said.append(', '.join(maybe))
    return ''.join(said) + '. Save them with git, or set them aside, before you pull.'


def top(root):
    """(the project's folder, found from `root` or a folder inside it; None when there is no git folder there)."""
    from sfk.common import run

    got = run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'])
    return Path(got.stdout.strip()) if got.returncode == 0 and got.stdout.strip() else None


def install_red(code, text):
    """Why an install step failed, said so that the tests never ran: no connection when the tool's words show it."""
    net = re.search(NO_NET + r'|connection refused|etimedout|timed out', text.lower())
    return (
        "The step that installs your project's packages failed (%s), so your tests were never run: this says nothing "
        'about them'
        % ('there is no connection to the package server from this computer' if net else 'it ended with code %d' % code)
    )


def unproven(names):
    """The checks whose tests were not shown to catch a fault, as words: a check named `tests` is "your tests"."""
    if list(names) == ['tests']:
        return 'your tests were'
    return 'the tests of the %s gate%s were' % (' and '.join(names), 's' * (len(names) > 1))


def named(names):
    """The gates as words wherever the page, doctor and set-up say them: "the gate named tests", never "the tests of
    tests"."""
    return 'the gate%s named %s' % ('s' * (len(names) > 1), ' and '.join(names))


def accepted_notes(names):
    """The lines doctor says for the gates whose tests the owner accepted as not shown to catch a fault."""
    return ['note    the tests of %s were not shown to catch a fault, and you accepted that' % named(names)] * bool(
        names
    )


def empties(items):
    """The guards left empty as one item: set-up's sentences (key -> sentence) said as one, naming each."""
    if len(items) < 2:
        return list(items.values())
    parts = {k: re.sub(r'^.*?\):\s*', '', v).split('; ') for k, v in items.items()}
    each = [
        '%s (%s)' % (k, '; '.join(x.split(', then run')[0].rstrip('.') for x in p if x is p[0] or x[:7] == 'look at'))
        for k, p in parts.items()
    ]
    return [
        'You left %d guards empty: run set-up again and name each of them, or say that it does not apply: %s'
        % (len(items), '; '.join(each))
    ]
