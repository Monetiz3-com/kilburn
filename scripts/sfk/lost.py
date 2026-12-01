"""What this project once had on this computer and no longer does: the owner's private words the scan looks for, and the
store of the owner's approval records. One mark on GitHub remembers that each was here, so a computer that lost it
(a new disk, a fresh clone) says so on the page, once, instead of knowing fewer words or fewer records in silence."""

from datetime import timedelta

from circling import words as said

from . import approvals, leaks
from . import marks as kept
from .common import FactoryError, fmt, now
from .flow import _time

MARK = '<!-- factory-had '


def notes(gh, cfg, root):
    """The page's sentences for what this computer had before and has not now ('' ones left out). Once the file is back,
    or made empty on purpose, or the store holds a record again, its sentence goes."""
    store = approvals.open_store(cfg, root)[0] if approvals.source(cfg) == 'records' else None
    here = {
        'terms': (root / leaks.TERMS_FILE).exists(),
        'approvals': bool(store) and store.dir.is_dir() and bool(store.files()),
    }
    try:
        had = kept.find(gh, cfg, root, MARK, {gh.login().lower()})[2]
        seen = dict(had, **{k: True for k, v in here.items() if v})
        if seen != had:  # it is here now: remembered, so its loss is noticed
            kept.write(gh, cfg, root, MARK, seen, 'Kept on a computer.', {gh.login().lower()})
    except FactoryError:  # no page issue: nowhere to remember it
        return []
    out = [said.lost(k) for k in sorted(here) if had.get(k) and not here[k]]  # what was once here and is not now
    if had.get('rebuilt') and now() - _time(had['rebuilt']) < timedelta(days=1):  # and what a runner rebuilt since
        out.append(said.rebuilt())
    return out


def rebuilt(gh, cfg, root):
    """A runner started on a computer that kept nothing, where one had run before: remembered, so the page says it."""
    try:
        had = kept.find(gh, cfg, root, MARK, {gh.login().lower()})[2]
        kept.write(gh, cfg, root, MARK, dict(had, rebuilt=fmt(now())), 'Kept on a computer.', {gh.login().lower()})
    except FactoryError:  # no page issue: nowhere to remember it
        pass
