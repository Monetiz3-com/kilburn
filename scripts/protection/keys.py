"""Two accounts at set-up: the owner's choice, and what the probes of the keys passed (a keyed hash of each key)."""

import hashlib
import hmac
import json
import secrets
from pathlib import Path

from hostos import textio

KEPT, KEY = '.factory/state/probes-passed.json', '.factory/state/probe-key'
QUESTION = (
    'Use two GitHub accounts, not three? One builds; the other reviews and lands, by keys of narrow powers. The runner '
    "acts as the reviewing account too, so the check that a review's run was guarded rests on the guard alone."
)


def apply(cfg):
    acc = dict(cfg['accounts'], merger=cfg['accounts']['reviewer'], runner=cfg['accounts']['reviewer'])
    return dict(cfg, accounts_pool='two', accounts=acc)


def fingerprint(root, role, tok):
    key = Path(root, KEY)
    if not key.exists():
        key.parent.mkdir(parents=True, exist_ok=True)
        key.write_bytes(secrets.token_bytes(32))
    return hmac.new(key.read_bytes(), ('%s:%s' % (role, tok)).encode(), hashlib.sha256).hexdigest()[:24]


def read(root):
    """What has passed; a file that cannot be read, or is no table, is no pass."""
    try:
        got = json.loads(Path(root, KEPT).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def keep(root, role, tok):
    textio.write_text(Path(root, KEPT), json.dumps(dict(read(root), **{role: fingerprint(root, role, tok)})))
