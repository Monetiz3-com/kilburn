"""One plain line about the folder of hidden checks, for set-up's doctor and the page. Whether a folder is there and how
many checks it holds is read from `sfk/hidden.py`, which stays in the core."""

from pathlib import Path

from sfk import hidden


def folder_report(cfg):
    """(is it there, one plain line) about the folder `hidden_checks_dir` names, or None when none is named. A named
    folder that is missing stops every behaviour or fix grade (a deleted folder never reads as a pass): the machine's
    set-up creates it, empty, and `sync` fills it."""
    base = cfg.get('hidden_checks_dir')
    if not base:
        return None
    if not Path(base).is_dir():
        return (
            False,
            'the hidden checks folder %s is not on this computer: it belongs on the checks machine, where it must '
            'exist, or every grade of a change that adds or fixes behaviour is "not run" (its set-up makes it, empty; '
            '`factory hidden init` makes it by hand and `factory hidden sync` fills it)' % base,
        )
    return True, 'hidden checks: %s is here and holds %d check(s)' % (base, len(hidden.checks_in(base)))
