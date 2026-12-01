"""What decides a settings change (the words are in reporting/settingswords.py, the reading in kitkeeping): the stamp an
owner's approval is for, the item they decide on, and what the merge job refuses a settings file for."""

import hashlib
import json

from freshstart import repo as repo_words

from . import approvals, common
from .setupstops import may_go_live


def stamp(new, main):
    """Which keys the change moves from what main holds now, hashed: an approval covers exactly these values."""
    moved = {k: main.get(k) for k in sorted(set(main) | set(new)) if main.get(k) != new.get(k)}
    return hashlib.sha256(json.dumps(moved, sort_keys=True).encode()).hexdigest()[:8]


def item(pr, seen):
    """The owner's item for a settings change: approve or hold this exact version, over main's values as they stand."""
    name = approvals.item('settings', pr['number'], *([stamp(seen[1], seen[2])] if seen else []))
    return {
        'item': name,
        'title': 'The settings change #%d' % pr['number'],
        'version': pr['head']['sha'],
        'values': ['approve', 'hold'],
    }


def check(raw, root, ref, old, main):
    """The problems of a settings file as set-up reads it, what would stop the next pass (main renamed, the repository
    or the merge account changed) and a key main changed since the change was made ([] when it passes)."""
    if not isinstance(raw, dict):
        return ['the settings must hold a JSON object']
    try:
        cfg = common.apply_profile(common.merge(common.DEFAULTS, common.with_gate_profile(raw, root, ref)))
    except common.FactoryError as e:
        return [str(e)]
    if out := common.kind_problems(cfg):
        return out
    out = common.config_problems(common.with_env_logins(cfg), root)
    was = common.merge(common.DEFAULTS, old)
    if was['lander'] == 'old' and cfg['lander'] == 'factory' and not cfg['deploy_handling'] and may_go_live(cfg, root):
        out.append(repo_words.LANDER_NEEDS_HANDLING)  # the factory lands only once how a live merge is handled is said
    out += [
        '%s changed on main since this was made: bring it up to date' % k
        for k in sorted(set(old) | set(raw))
        if old.get(k) != raw.get(k) and main.get(k) != old.get(k)
    ]
    keys = lambda c: (c.get('main'), c.get('repo'), (c.get('accounts') or {}).get('merger'))  # noqa: E731
    out += [
        'after this the factory stops until it is set up again: %s would change' % w
        for w, a, b in zip(('main', 'repo', 'accounts.merger'), keys(was), keys(cfg))
        if a != b
    ]
    return out
