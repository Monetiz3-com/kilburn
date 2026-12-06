"""The bound on cost: what one refresh may start. The runs of a day are counted (the checker's with the writer's) and no
run starts past `analysis_runs_per_day`; the areas are taken most-imported first (the map's own ranking of what the rest
of the code uses), those with no description or a stale one only; and one refresh rewrites at most
`analysis_paragraphs_per_landing` paragraphs, the rest waiting and showing as stale. What waits is kept, so the page can
say "N areas wait" and a first run, a partial one and a stopped one are all states it reports and none is an error."""

import json
from pathlib import Path

from hostos import textio

from analysis import checker, store, writer
from sfk.common import fmt, now


class Capped(Exception):
    """The day's runs are used: no further run starts."""


def _state(root):
    return Path(store.folder(root)) / 'state.json'


def load(root):
    """{'day', 'runs', 'waiting', 'capped'} as the last refresh left it (empty when none ran or the file is cut)."""
    try:
        got = json.loads(_state(root).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def keep(root, got):
    store.folder(root).mkdir(parents=True, exist_ok=True)
    tmp = _state(root).with_name('.state-write')
    textio.write_text(tmp, json.dumps(got, sort_keys=True))
    tmp.replace(_state(root))


def runs_today(root):
    got = load(root)
    return got.get('runs', 0) if got.get('day') == fmt(now())[:10] else 0


def metered(root, limit, ask):
    """`ask` that counts each run it makes in the day's total and refuses the one past `limit` (`Capped`)."""

    def counted(prompt):
        used = runs_today(root)
        if used >= limit:
            raise Capped()
        keep(root, dict(load(root), day=fmt(now())[:10], runs=used + 1))
        return ask(prompt)

    return counted


def needs(root, area, held):
    """True when the area has no description, an empty one, a stale paragraph, or one that no checker let stand yet."""
    got = store.read(root, area)
    return (
        not got
        or not got['paragraphs']
        or not all(store.fresh(p, held) and store.checked(p) for p in got['paragraphs'])
    )


def only_the_check(root, area, held):
    """True when the area's paragraphs are all as they were and some wait for the check: no writer run."""
    got = store.read(root, area)
    return bool(got and got['paragraphs'] and all(store.fresh(p, held) for p in got['paragraphs']))


def order(root, ref, areas):
    """The areas most imported first (by the map's own record of who imports each), then by name."""
    from codemap import query

    return sorted(areas, key=lambda a: (-len((query.area(root, ref, a) or {}).get('imports_in') or []), a))


def refresh(root, cfg, ref, areas, ask_write, ask_check, same_family=False, steps=None, at_most=None):
    """Write and check the descriptions that are missing or stale, within the day's runs and this landing's paragraphs:
    {'wrote': areas written, 'kept': paragraphs kept, 'waiting': areas left, 'capped': whether the day's runs ran out}.
    `at_most` stops after that many areas (a pass of the runner does one); `steps` is the writer and the checker (the
    tests' stand-ins go here)."""
    limit, most = cfg.get('analysis_runs_per_day', 40), cfg.get('analysis_paragraphs_per_landing', 10)
    held = store.blobs(root, ref)
    todo = [a for a in order(root, ref, areas) if needs(root, a, held)]
    write, check = steps or (writer.write_area, checker.check_area)
    wrote, kept, capped = 0, 0, False
    for area in todo:
        if kept >= most or wrote >= (at_most or len(todo)):
            break
        try:
            made = {} if only_the_check(root, area, held) else write(root, ref, area, metered(root, limit, ask_write))
            got = check(root, ref, area, metered(root, limit, ask_check), same_family)
        except Capped:
            capped = True
            break
        wrote, kept = wrote + 1, kept + got.get('kept', made.get('kept', 0))
    left = todo[wrote:]
    keep(root, dict(load(root), waiting=len(left), capped=capped or (bool(left) and runs_today(root) >= limit)))
    return {'wrote': wrote, 'kept': kept, 'waiting': left, 'capped': load(root)['capped']}
