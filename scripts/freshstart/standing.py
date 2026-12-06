"""The owner's standing answers that have no row on the status page, read from the approvals store: each answer's item,
who gave it and when. A yes for a plan of a fresh start is listed under the plan it names, and only until that plan's
push is done."""

import json

from sfk import approvals, setupstops


def listed(cfg, root):
    """[{'item', 'who', 'at'}]: the latest record of each answer (read through the store, so one that is refused is not
    listed); a plan's yes is left out once its push is noted in the records place."""
    store, _ = approvals.open_store(cfg, root)
    names = set()
    for path in store.files() if store else ():
        try:
            names.add(json.loads(path.read_text(encoding='utf-8'))['item'])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    out = []
    for name in sorted(n for n in names if n == setupstops.DEPLOY_ITEM or n.startswith(setupstops.FRESH_YES)):
        for last in sorted(approvals.records_of(store, cfg, name), key=lambda r: r['at'])[-1:]:
            if not setupstops.pushed_note(cfg, root, last['version']).exists():
                out.append({k: last[k] for k in ('item', 'who', 'at')})
    return out
