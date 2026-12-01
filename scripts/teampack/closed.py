"""The paths a team closed to tasks: `.factory/packs/<pack>/closed.json`, `[{"path": ..., "reason": ...}]`. A module
the team froze, or an old one kept beside its replacement: no rule can know which twin is the live one, so the team
says. The plan check and the merge job refuse a task that names one, with the reason in the team's words."""

import json


def rows(text):
    """The list in one file, or None when it is not a list of {"path", "reason"} objects of text."""
    try:
        data = json.loads(text)
    except ValueError:
        return None
    ok = isinstance(data, list) and all(
        isinstance(x, dict) and all(isinstance(x.get(k), str) and x[k].strip() for k in ('path', 'reason'))
        for x in data
    )
    return data if ok else None


def paths(files):
    """[(path pattern, reason)] from the closed files `files` ({path: text}); a file that does not read adds none."""
    return [(x['path'].strip(), x['reason'].strip()) for text in files.values() for x in rows(text) or []]
