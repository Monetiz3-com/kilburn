"""A settings change read for the factory: main's settings at its merge base, its own, and main's now."""

import json
import os


def seen(root, cfg, pr):
    """(old, new, main): the settings at the change's merge base with main, the change's own, and main's as they stand.
    None when the change cannot be read."""
    from sfk import tasks
    from sfk.common import FactoryError, config_path, git
    from sfk.mergejob import CONFIG, Refusal, check_history, fetch

    try:
        head = pr['head']['sha']
        base = check_history(root, fetch(root, cfg['main'], pr), head)
        rel = os.path.relpath(str(config_path(root)), str(root))
        old, new = (json.loads(git(root, 'show', '%s:%s' % (ref, rel)).stdout) for ref in (base, head))
        main = json.loads(tasks.show(root, 'refs/remotes/origin/' + cfg['main'], CONFIG) or '{}')
        return old, new, main
    except (Refusal, FactoryError, ValueError, KeyError, TypeError, AttributeError):
        return None
