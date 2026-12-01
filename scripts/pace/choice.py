"""The pace the owner asked for, from the owner's `pace` control (the controls reader of `management` is its one
reader: this holds what the pace does with what it reads). What it returns is only a number to ask for: the budget caps
it by what the computer holds."""

from sfk.common import FactoryError

NOTE = {'kept': False, 'ignored': None}  # what the last read said of itself, for the words (one project to a process)
LAST = {}  # {project folder: the number the last read that worked gave}


def controls():
    """The owner's-controls module, or None where it is not there."""
    try:
        from management import controls
    except ImportError:
        return None
    return controls


def asked(cfg, root, held=None):
    """The number the owner's live `pace` control asks for, or None (none live, `auto`: the setting stands). `held` is
    what the controls reader gave this tick, read here when not given. A value that is no number the reader accepts is
    ignored and said (NOTE). When the controls cannot be read the number of the last read stands for this tick, and that
    is said too; with none, None."""
    key, reader = str(root), controls()
    NOTE.update(kept=False, ignored=None)
    if reader is None:
        return None
    try:
        held = reader.in_force(cfg, root) if held is None else held
    except FactoryError:
        NOTE['kept'] = True
        return LAST.get(key)
    n, raw = reader.pace(held), held.get('pace')
    NOTE['ignored'] = raw if n is None and raw not in (None, 'auto') else None
    LAST[key] = n
    return n
