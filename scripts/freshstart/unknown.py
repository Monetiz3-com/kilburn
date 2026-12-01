"""Settings an older version wrote hold keys this version lacks: the look reads around them, an upgrade drops them."""

import datetime
import json

from sfk import common, words

from . import look
from .surfacenames import few

REL = '.factory/config.json'


def without(cfg):
    """`cfg` without those keys (`common.older_keys` decides which), their names kept in `_unknown`."""
    gone = common.older_keys(cfg)
    return common.with_env_logins({**{k: v for k, v in cfg.items() if k not in gone}, '_unknown': gone})


def shown(names):
    """The names for a sentence: each cut, escaped and, when it looks like a secret, not said; five and a count."""
    return few([common.shown_key(k) for k in names])


def said(why):
    """The sentence for those keys when nothing else is wrong with the settings and git holds the folder; else None."""
    if 'is not a setting the kit knows' not in why:
        return None
    try:
        root, cfg = common.project_root(), common.load_config(common.project_root())
        if not look._git(root, 'rev-parse', '--git-dir') or common.kind_problems(without(cfg)):
            return None
    except (common.FactoryError, OSError, ValueError, AttributeError):
        return None
    return common.older_keys(cfg) and words.say(
        'This project was set up with an older version of the kit: its settings hold %s, which this version lacks'
        % shown(common.older_keys(cfg)),
        'The factory will not start from them',
        'Run `factory fresh --look`: it reads the project, says what an upgrade would do, and writes nothing',
    )


def left(builder, main):
    """(the keys main's settings hold that this version lacks, the dated copy of that file to keep beside it, at a
    name no file has yet)."""
    text = builder.file_on(main, REL, True)[0] or ''  # as the bytes are, a mark included: the copy is byte for byte
    gone = look._try(lambda: common.older_keys(dict(common.DEFAULTS, **json.loads(text.lstrip('\ufeff'))))) or []
    base, name, n = '%s.older-%s' % (REL, datetime.date.today()), '', 1
    while not name or builder.file_on(main, name)[0] is not None:
        name, n = base + '-%d' % n * (n > 1), n + 1
    return gone, [(name, text)] * bool(gone)


def nested(cfg):
    """One line for each key that an object with a fixed set of keys holds and this version does not know: said by the
    look and doctor, kept as it is, no refusal (five and a count)."""
    from sfk import sandbox

    known = {'sandbox': {*sandbox.DEFAULTS, *sandbox.LIMITS}, 'agent_budget': {*sandbox.DEFAULTS, *sandbox.LIMITS}}
    known.update({k: set(common.DEFAULTS[k]) for k in ('accounts', 'tokens')})
    found = [(k, o) for o, keys in known.items() if isinstance(cfg.get(o), dict) for k in cfg[o] if k not in keys]
    lines = [
        '%s inside %s is not a setting the kit knows; it is kept as it is and does nothing' % (common.shown_key(k), o)
        for k, o in found
    ]
    return lines[:5] + ['and %d more of the same' % (len(lines) - 5)] * (len(lines) > 5)
