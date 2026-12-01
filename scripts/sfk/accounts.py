"""Two accounts (`accounts_pool: two`): each key is tried before an agent starts, and only a change the builder
opened lands. What is tried, and the words, are `protection/twoaccounts.py`."""

import os
import re

from protection import keys, twoaccounts

from .github import GitHub


def start(cfg, root, fresh=False):
    """'' when every key this computer holds is proven; else the sentence that says why nothing starts. Only with
    `accounts_pool: two`. The runner's tick (not `fresh`) starts agents here: it starts none without the reviewing key
    held and tried here. A kept pass (the record is a file an agent may write) only saves that tick the trouble; with
    `fresh` (doctor, the checks machine, which lands and starts no agent) each key held is tried again."""
    if cfg.get('accounts_pool') != 'two':
        return ''
    if not cfg.get('page_issue'):  # the page is made at set-up's end: the settings may be written before it
        return twoaccounts.NO_PAGE
    seen = keys.read(root)
    toks = {r: os.environ.get(cfg['tokens'].get(r) or '') for r in ('reviewer', 'reviewer2', 'merger')}
    for role, tok in toks.items():
        if not cfg['accounts'].get(role) or (tok and not fresh and seen.get(role) == keys.fingerprint(root, role, tok)):
            continue
        if not tok:
            if fresh or role == 'merger':  # a machine proves the keys it holds; agents start where theirs was tried
                continue
            return twoaccounts.NO_KEY % cfg['tokens'].get(role)
        if role == 'merger':  # the landing key is held by the merge job alone: no other role's key may be it
            other = next((r for r, t in toks.items() if r != role and t == tok), '')
            why = ['the landing key is also the %s key: make a key of its own for landing' % other] * bool(other)
        else:
            why = probe_reviewing(GitHub(cfg['repo'], cfg['tokens'][role]), cfg)
        if why:
            return why[0]
        keys.keep(root, role, tok)
    return ''


def not_builders(pr, cfg):
    """'' or why the landing step refuses: with two accounts only a change the builder account opened lands."""
    who = str((pr.get('user') or {}).get('login') or '').strip().lower()
    ok = cfg.get('accounts_pool') != 'two' or (who and who == str(cfg['accounts'].get('builder') or '').strip().lower())
    return (
        ''
        if ok
        else 'with two accounts only the builder account opens a change that lands: this one was opened by %s' % who
    )


def may_not(e):
    """True only when GitHub said in its own words that this key may not (403, "not accessible", read from the raw text
    on `detail`); a rate limit (also 403), a 404, a 429, a 5xx, a time-out or a lost answer proves nothing."""
    raw = str(getattr(e, 'detail', '') or e).lower()
    return bool(re.search(r'\b403\b', raw) and 'not accessible' in raw and 'rate limit' not in raw)


def probe_reviewing(gh, cfg):
    """[] when the key reads and may not make a branch, post a status or write on the page; else what is wrong."""
    for what, e in twoaccounts.tried(gh, cfg):
        if what == twoaccounts.READ and not isinstance(e, Exception):  # it went through: e is main's tip
            if not e:
                return twoaccounts.unsure(what)
        elif e is None:
            return [twoaccounts.TOO_MUCH % what]
        elif what == twoaccounts.READ or not may_not(e):
            return twoaccounts.unsure(what, False if may_not(e) else e)
    return []
