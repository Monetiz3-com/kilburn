"""The approval function: the one thing the owner's button calls.

NOT RUN IN A REAL ACCOUNT. The logic below is tested with an in-memory store. The cloud binding at the bottom
(`handle_http` and the settings it reads) is a thin wrapper whose provider details, including how the gateway names
the header that carries the signed-in person, are named settings that must be checked on first use.

What it does: takes the identity the sign-in gateway has already verified, an item, its version and a value. It writes
one approval record only when the identity is on its allowed list, the item is listed as waiting in the current
`page.json` at exactly that version, and the item offers that value. It answers in one plain sentence. It holds no
GitHub credential and cannot read the repository: its only inputs are the request, the allowed list and the page; its
only output is a write-once record.

Standard library only, and no import from the kit, so this one file can be deployed alone. The record format is the
one in `scripts/sfk/approvals.py`; `tests/test_approve_handler.py` fails if the two ever differ.

Two presses at the same moment can both be written, with different times; the reader (`scripts/sfk/approvals.py`)
counts records for the same item, version and value once, and refuses two different values for one item and version.

`page` is the parsed page.json: `{"waiting": [{"item": ..., "version": ..., "values": [...]}]}`.
`store` has `names()`, `get(name)` and `put(name, text) -> bool` (False when the name already exists).
"""

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

MAX_BODY = 8192


def canonical(rec):
    return json.dumps(rec, sort_keys=True, separators=(',', ':'))


SIGNED = (
    'item',
    'version',
    'value',
    'who',
    'at',
)  # what the signature covers (`scripts/sfk/approvals.py` says the same)


def signed_text(rec):
    return json.dumps({k: rec[k] for k in SIGNED}, sort_keys=True, separators=(',', ':'))


def record_name(rec):
    return hashlib.sha256(canonical(rec).encode()).hexdigest() + '.json'


def waiting_item(page, item):
    rows = page.get('waiting') if isinstance(page, dict) else None
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and row.get('item') == item:
            return row
    return None


def already_recorded(store, rec):
    for name in store.names():
        try:
            old = json.loads(store.get(name))
        except ValueError:
            continue
        if isinstance(old, dict) and all(old.get(k) == rec[k] for k in ('item', 'version', 'value')):
            return True
    return False


def handle(event, store, page, allowed=None, now=None, sign=None):
    """(accepted, one plain sentence). `allowed` is the list of identities that may approve."""
    who = event.get('identity')
    if not isinstance(who, str) or not who.strip():
        return False, 'You are not signed in, so nothing was recorded.'
    who = who.strip().lower()
    if who not in {str(a).lower() for a in allowed or []}:
        return False, '%s is not allowed to approve, so nothing was recorded.' % who
    item, version, value = (event.get(k) for k in ('item', 'version', 'value'))
    if not all(isinstance(x, str) and x for x in (item, version, value)):
        return False, 'The request is missing the item, its version or your choice, so nothing was recorded.'
    row = waiting_item(page, item)
    if row is None:
        return False, '%s is not waiting for you, so nothing was recorded.' % item
    if row.get('version') != version:
        return False, '%s changed since you opened the page, so nothing was recorded; reload and look again.' % item
    if value not in (row.get('values') or []):
        return False, '%s does not offer %s, so nothing was recorded.' % (item, value)
    at = now or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    members = row.get('members')
    if members is not None:  # a batch: each member is a card that waits at exactly that version and offers the value
        if not isinstance(members, list) or not members:
            return False, '%s lists nothing to approve, so nothing was recorded.' % item
        for m in members:
            one = waiting_item(page, m.get('item')) if isinstance(m, dict) else None
            if one is None or one.get('version') != m.get('version') or value not in (one.get('values') or []):
                return (
                    False,
                    'One of the changes in %s moved since you opened the page, so nothing was recorded.' % item,
                )
        todo = [(m['item'], m['version']) for m in members]
    else:
        todo = [(item, version)]
    written = 0
    for each, ver in todo:
        rec = {'item': each, 'version': ver, 'value': value, 'who': who, 'at': at, 'via': 'page'}
        if sign is not None:  # the signature is made by the cloud binding with a key this logic never sees
            rec['sig'] = sign(signed_text(rec).encode())
        # signed, a press is always written: a record nobody signed in the owner's name must not stand in for it
        if sign is not None or not already_recorded(store, rec):
            store.put(record_name(rec), canonical(rec))
            written += 1
    if members is not None:
        return True, 'Recorded your choice (%s) on %d changes.' % (value, len(todo))
    if not written:
        return True, 'Your choice on %s was already recorded.' % item
    return True, 'Recorded your choice (%s) on %s.' % (value, item)


class DirStore:
    """A folder of write-once files: the store as a local folder, for tests and for a mounted volume."""

    def __init__(self, path):
        self.dir = Path(path)

    def names(self):
        return sorted(p.name for p in self.dir.iterdir()) if self.dir.is_dir() else []

    def get(self, name):
        return (self.dir / name).read_text()

    def put(self, name, text):
        self.dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.dir), prefix='.new-')
        try:
            with os.fdopen(fd, 'w') as f:
                f.write(text)
            os.link(tmp, str(self.dir / name))  # never replaces a file
            return True
        except FileExistsError:
            return False
        finally:
            os.unlink(tmp)


# --- the cloud binding: thin, and kept apart from the logic above


def handle_http(headers, body, store, page, allowed=None, identity_header=None, now=None, sign=None):
    """(status, text). The identity is read only from the header the gateway sets (setting
    APPROVE_IDENTITY_HEADER), never from the body. The allowed list is APPROVE_ALLOWED, comma separated.
    Both settings, and the header name the gateway really uses, must be checked on first use."""
    header = (identity_header or os.environ.get('APPROVE_IDENTITY_HEADER', '')).lower()
    if allowed is None:
        allowed = [a.strip() for a in os.environ.get('APPROVE_ALLOWED', '').split(',') if a.strip()]
    if len(body or '') > MAX_BODY:
        return 413, 'The request is too large.'
    try:
        req = json.loads(body)
    except (TypeError, ValueError):
        return 400, 'The request could not be read.'
    if not isinstance(req, dict):
        return 400, 'The request could not be read.'
    lowered = {str(k).lower(): v for k, v in (headers or {}).items()}
    event = {'identity': lowered.get(header) if header else None}
    event.update({k: req.get(k) for k in ('item', 'version', 'value')})
    ok, text = handle(event, store, page, allowed=allowed, now=now, sign=sign)
    if ok:
        return 200, text
    return (401 if not event['identity'] else 403), text
