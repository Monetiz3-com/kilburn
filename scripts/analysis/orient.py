"""What the analysis gives a planner and a builder: for the areas a task or a trace names, the descriptions that are
fresh and checked, each with the label and the freshness words, and for a stale one only its name (a planner is never
handed what may no longer be true). It comes after the measured facts and never before them, and it is only text for a
model: nothing that decides reads it."""

from mapquery.reading import task_paths

from analysis import store, words
from sfk.codemap import ask, plain
from sfk.common import git

MOST_LINES = 30


def landings(root, ref, commit):
    """How many landings (commits on main's first-parent history) came after `commit`; 0 when it is not found."""
    r = git(root, 'rev-list', '--first-parent', '--count', '%s..%s' % (commit, ref), check=False)
    return int(r.stdout.strip() or 0) if r.returncode == 0 else 0


def lines(root, ref, areas, most=MOST_LINES):
    """The orientation lines for the map's areas `areas` at `ref`: nothing when none has a description."""
    held, out = store.blobs(root, ref), []
    for a in areas:
        got = store.read(root, a)
        for p in (got or {}).get('paragraphs', []):
            if not store.checked(p):
                continue  # not checked: it is not given at all
            fresh = store.fresh(p, held)
            text = words.labelled(
                plain(p['text'], 600), p.get('commit', ''), landings(root, ref, p.get('commit', '')), fresh
            )
            quotes = [
                '  quoted: %s: %s' % (plain(q['path'], None), plain(q['quote'], 200)) for q in p.get('quotes', [])
            ]
            out += ['Analysis of %s:' % plain(a, None)] + text.splitlines() + quotes * fresh
    return out[:most]


def section(root, cfg, tid, body, most=MOST_LINES):
    """The analysis for one task's areas, for the prompt of the roles that plan or build: '' when it has nothing."""
    ref = 'refs/remotes/origin/' + cfg['main']
    paths = task_paths(root, cfg, tid, body)
    found = ask(root, ref, 'matching', paths) if paths else None
    return '\n'.join(lines(root, ref, (found or {}).get('areas', []), most))


def after(measured, root, cfg, tid, body):
    """The measured slice, then (after it, never before it) the analysis of the task's areas when there is any."""
    extra = section(root, cfg, tid, body)
    return measured + ('\n\n' + extra if extra else '')
