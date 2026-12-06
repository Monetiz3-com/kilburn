"""The owner's decisions as records: one format, a write-once store and one reader.

A record is one small JSON file: the item, its exact version, the value the owner chose, who, when and through what.
The store is a directory of files named by the hash of their content, so a record can be added and never changed.
The reader returns the records that may be acted on and, for each one it will not honour, the reason. It reads three
things it never trusts from the record itself: who is an owner (`owners` and `approval_accounts` from main), what is
waiting and at which version, and which values that item takes (both given by the caller, from the machine's own
facts). The machine keeps its own ledger of what it has applied (`Applied`), apart from the store.

The people who can write into the store are the trust boundary: a record names its own `who`, and the reader only
checks that name against `owners`. Keep the store writable only by the approval function and the sync command. Two
different values for the same item and version that are both still waiting are never acted on: each is refused, so a
person decides. A decision already applied is history: a later, different value for the same version is a new decision.

With `approval_source: records` the owner's approval is taken only from here, and an approving GitHub review by an
owner login does not count. This module does not change the lander; it gives it the reader.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shlex
import shutil
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hostos import account, textio
from management.pagewords import HONEST_LIMIT, PRACTICE_LINE

from .common import RECORD_VALUES, FactoryError, fmt, now, owner_barred, refuse_inside_agent, run, shell_argv
from .words import say

VALUES = RECORD_VALUES
FIELDS = ('item', 'version', 'value', 'who', 'at', 'via')
SIGNED = ('item', 'version', 'value', 'who', 'at')  # what the signature covers
OPTIONAL = ('sig', 'mark')  # base64 of the signature the approval function made over those five
SOURCES = ('records', 'review')
TIME = re.compile(r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$')
MAX_BYTES = 4096
SYNC_TIMEOUT = 120


ITEM_KINDS = (
    'card',
    'plan',
    'lessons',
    'release',
    'halt',
    'batch',
    'hold',
    'goal',
    'finding',
    'merged',
    'main',
    'settings',
    'inbox',
    'infra',
    'control',
)  # a batch is only pressed, never read by the machine


def item(kind, *parts):
    """The one name of a thing the owner decides on: `<kind>/<id>`: `card/<task id>`, `plan/<pull request number>`,
    `lessons/<pull request number>`, `settings/<pull request number>`, `release/<version>/<count>`, `halt/team` and
    `halt/lander`. The page, the merge job and the release all build it here, so a record written for the item the page
    shows is the item they read."""
    if kind not in ITEM_KINDS:
        raise FactoryError('an item is one of %s, not %r' % (', '.join(ITEM_KINDS), kind))
    ids = [str(x) for x in parts]
    if not ids or any(not x or '/' in x and kind != 'release' for x in ids):
        raise FactoryError('item %s needs a plain id' % kind)
    return '/'.join((kind,) + tuple(ids))


def canonical(rec):
    return json.dumps(rec, sort_keys=True, separators=(',', ':'))


def name_of(rec):
    return hashlib.sha256(canonical(rec).encode()).hexdigest() + '.json'


def problems(rec):
    """Everything wrong with the shape of one record. Empty means well formed."""
    if not isinstance(rec, dict):
        return ['a record is a JSON object']
    out = ['unknown field %r' % k for k in sorted(set(rec) - set(FIELDS) - set(OPTIONAL))]
    if 'sig' in rec and not (isinstance(rec['sig'], str) and rec['sig'].strip()):
        out.append('sig is not a non-empty string')
    for k in FIELDS:
        if not isinstance(rec.get(k), str) or not rec[k].strip():
            out.append('%s is missing or not a non-empty string' % k)
    if out:
        return out
    if rec['value'] not in VALUES:
        out.append('value %r is not one of %s' % (rec['value'], ', '.join(VALUES)))
    if not TIME.match(rec['at']):
        out.append('at %r is not a UTC time like 2030-01-01T10:00:00Z' % rec['at'])
    return out


def signed_text(rec):
    """The exact text the approval function signed: the item, the exact version, the value, who and when, as one
    canonical JSON line. `cloud/approve_handler.py` builds the same text; a test fails if the two differ."""
    return json.dumps({k: rec[k] for k in SIGNED}, sort_keys=True, separators=(',', ':'))


KEYLESS = 'no key: no approval can be believed (approval_public_key is not set and the checks run on the machine)'


NO_OPENSSL = 'openssl is not installed here: no signed approval can be checked, so none the owner gives is believed'


def key_problem(cfg):
    """Why the owner's public key (`approval_public_key`, a file named in the config on main) cannot be used, or ''.
    With none named, records are not signed and the mark says so."""
    path = cfg.get('approval_public_key')
    if not path:
        return KEYLESS if cfg.get('checks_on') == 'machine' else ''
    if not Path(path).is_absolute():
        return (
            'approval_public_key %s is not an absolute path (outside the repository): no record can be believed' % path
        )
    if not Path(path).is_file():
        return 'approval_public_key %s is not a file: no record can be believed' % path
    return ''


def signature_problem(rec, cfg):
    """'' when the record's signature checks with the system's own `openssl` against the owner's public key, or when no
    key is named (the local path, marked `local, not signed`); else the reason it is refused. The machine holds only the
    public half: it can check an approval and cannot make one."""
    path = cfg.get('approval_public_key')
    if key_problem(cfg):  # on the machine path a missing key refuses every record
        return key_problem(cfg)
    if not path:
        return ''
    if not rec.get('sig'):
        return 'the record carries no signature'
    if not shutil.which('openssl'):  # a signature is checked by the system's own openssl
        return NO_OPENSSL
    try:
        raw = base64.b64decode(rec['sig'], validate=True)
    except ValueError:
        return 'the signature is not base64'
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / 'sig').write_bytes(raw)
        textio.write_text((Path(tmp) / 'msg'), signed_text(rec))
        r = run(
            [
                'openssl',
                'dgst',
                '-sha256',
                '-verify',
                str(path),
                '-signature',
                str(Path(tmp) / 'sig'),
                str(Path(tmp) / 'msg'),
            ]
        )
    if r.returncode != 0:
        return "the signature does not match the record (item, version, value, who and time) and the owner's key"
    return ''


def strength(cfg):
    """How the owner's approvals are protected here: `signed` (the machine path: a signature checked with the
    public half of a key the machine cannot sign with), `sandboxed` (on the owner's computer, the agents run in a
    container that never mounts the approval folder) or `practice` (the agents run as the owner's own user: nothing
    keeps them away)."""
    if cfg.get('approval_public_key'):
        return 'signed'
    runtime = (cfg.get('sandbox') or {}).get('runtime') if isinstance(cfg.get('sandbox'), dict) else ''
    # there is no third state: a project that does not say `real` is a practice project, whatever it runs in
    if cfg.get('mode') != 'real':
        return 'practice'
    return 'sandboxed' if runtime in ('docker', 'podman') else 'practice'


MARKS = {
    'signed': 'signed by the approval function',
    'sandboxed': 'local, kept from the agents by the sandbox',
    'practice': 'practice only: not protected from the agents',
    'recorded': 'not kept from the agents here: by your own recorded choice they run on this computer',
}
RECORDED_LINE = 'not kept from the agents here, by your recorded choice that they run on this computer'
PRACTICE_SUMMARY = PRACTICE_LINE + ' ' + HONEST_LIMIT  # what set-up's summary says of approvals in practice mode


def mark(cfg):
    """How the owner's approvals are protected here, in words: shown on the page and by `doctor`."""
    return MARKS['recorded' if cfg.get('mode') == 'real' and strength(cfg) == 'practice' else strength(cfg)]


def item_key(rec):
    return hashlib.sha256('\0'.join((rec['item'], rec['version'])).encode()).hexdigest()


def decision_key(rec):
    """What makes two records the same decision: pressing a button twice must act once. The item and version come
    first, so a decision for the same item and version with another value can be found."""
    return '%s-%s' % (item_key(rec), rec['value'])


class Store:
    """A folder of write-once record files."""

    def __init__(self, path, cfg=None):
        self.dir = Path(path)
        self.cfg = cfg  # the settings that believe its records: the key and the store as main names them

    def put(self, rec):
        bad = problems(rec)
        if bad:
            raise FactoryError('approval record refused: ' + '; '.join(bad))
        self.dir.mkdir(parents=True, exist_ok=True)
        name, text = name_of(rec), canonical(rec)
        final = self.dir / name
        fd, tmp = tempfile.mkstemp(dir=str(self.dir), prefix='.new-')
        try:
            with os.fdopen(fd, 'w') as f:
                f.write(text)
            os.chmod(tmp, 0o444)
            os.link(tmp, str(final))  # fails if the name exists: a record is never replaced
        except FileExistsError:
            if final.read_text(encoding='utf-8') != text:
                raise FactoryError('approval record %s exists with different content; not replaced' % name) from None
        except OSError as e:
            raise FactoryError(NO_LINKS + ' (%s)' % e) from None
        finally:
            os.unlink(tmp)
        return name

    def files(self):
        if not self.dir.is_dir():
            return []
        return sorted(p for p in self.dir.iterdir() if p.is_file() and not p.name.startswith('.'))


class Applied:
    """The machine's own ledger of decisions it has acted on: one empty file per decision."""

    def __init__(self, path):
        self.dir = Path(path)

    def has(self, rec):
        return (self.dir / decision_key(rec)).exists()

    def mark(self, rec):
        self.dir.mkdir(parents=True, exist_ok=True)
        try:
            os.close(os.open(str(self.dir / decision_key(rec)), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass


def who_problem(who, cfg):
    who = who.lower()
    agents = owner_barred(cfg)  # an agent's account is never the owner, by records as by reviews
    allowed = {str(x).lower() for x in list(cfg.get('owners') or []) + list(cfg.get('approval_accounts') or [])}
    if who in agents:
        return '%s is an agent account, never an owner' % who
    if who not in allowed:
        return '%s is not an owner' % who
    return ''


def refusal(path, rec, cfg, items):
    """The first reason this record is not honoured, or ''. `items` is {item: {'version': v, 'values': [...]}}."""
    bad = problems(rec)
    if bad:
        return '; '.join(bad)
    if path.name != name_of(rec):
        return 'file name is not the hash of its content'
    why = who_problem(rec['who'], cfg) or signature_problem(rec, cfg) or mark_problem(rec, cfg, path.parent)
    item = items.get(rec['item'])
    if why:
        return why
    if rec['value'] == 'accept' and not rec['item'].startswith('plan/'):
        return 'accept is for a plan only: %s is not a plan' % rec['item']
    if item is None:
        return 'item %s is not waiting for the owner' % rec['item']
    if rec['version'] != item['version']:
        return 'version %s is not the current version of %s' % (rec['version'][:12], rec['item'])
    if rec['value'] not in item['values']:
        return '%s does not offer %r' % (rec['item'], rec['value'])
    return ''


NOT_OWNERS = "this approval was not made by the owner's command"
NO_KEY = 'this project has no approval key yet: run set-up again'


def stops(rec):
    """True for a record that only adds a stop, in the exact form the stopping command writes (a plain numbered
    version): a pause of a team, card, role or side, the halt, a hold. Without the mark a record can only add a stop; it
    can never end, shorten or replace one (an `until:`, a resume, the same word on a pace, first or other). A record
    dated more than SLACK ahead of now is no stop: a stop dated in the future would outlast every resume."""
    kind, _, scope = rec['item'].partition('/')
    if rec['at'] > slack(fmt(now())):
        return False
    if kind != 'control':
        return rec['value'] == 'hold'
    stop = rec['value'] == 'pause' and (scope == 'team' or scope.partition(':')[0] in ('card', 'role', 'side'))
    return rec['version'].isdigit() and (stop or (rec['value'] == 'halt' and scope == 'halt'))


SLACK = timedelta(
    minutes=5
)  # how far ahead of now a stop may be dated, and how far past a stop an owner's record reaches


def slack(at):
    """`at` (a UTC time like 2030-01-01T10:00:00Z) moved on by SLACK."""
    return fmt(datetime.strptime(at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc) + SLACK)


def sealed(rec):
    """True for a record the owner made: marked by their command or signed by the approval function. Only a record the
    reader honoured is asked, and `mark_problem` has checked its mark or `signature_problem` its signature."""
    return bool(rec.get('mark') or rec.get('sig'))


def key_file(store_dir):
    home = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'kilburn'
    return home / ('approval-%s.key' % hashlib.sha256(str(Path(store_dir).resolve()).encode()).hexdigest()[:16])


def make_key(store_dir):
    """Set-up makes the owner's mark key, outside the project and every agent's work area; never replaced."""
    f = key_file(store_dir)
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        os.close(os.open(str(f), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        textio.write_text(f, secrets.token_hex(32))


def keyed(cfg, root):
    """`cfg`, after set-up has made the owner's mark key where marks are what stand for a signature."""
    if cfg.get('approval_store') and not cfg.get('approval_public_key'):
        make_key(Path(root) / cfg['approval_store'])
    return cfg


def mark_text(rec):
    return '\0'.join(rec[k] for k in ('item', 'version', 'value', 'who', 'at', 'via')).encode()


def seal(store, rec):
    """`rec` with the owner's mark: an HMAC over item, version, value, who, time and strength, by the set-up key."""
    f = key_file(store.dir)
    if not f.is_file():
        raise FactoryError(NO_KEY)
    return dict(rec, mark=hmac.new(f.read_bytes(), mark_text(rec), 'sha256').hexdigest())


def mark_problem(rec, cfg, store_dir):
    """'' for a record whose mark checks, for an unmarked one that only stops, or where a signature stands in for the
    mark; else why it is refused. A record carries what its project uses and no more (a mark where the owner's command
    writes, a signature where the approval function does), so what `sealed` counts has been checked."""
    if cfg.get('approval_public_key'):
        return NOT_OWNERS if 'mark' in rec else ''
    f = key_file(store_dir)
    if 'sig' in rec or ('mark' not in rec and not stops(rec)):
        return NOT_OWNERS if f.is_file() or 'sig' in rec else NO_KEY
    if 'mark' not in rec:
        return ''
    if not f.is_file():
        return NO_KEY
    good = hmac.new(f.read_bytes(), mark_text(rec), 'sha256').hexdigest()
    return '' if hmac.compare_digest(good, str(rec['mark'])) else NOT_OWNERS


def hold_ran_out(rec, cfg):
    """True when the owner's `hold` is older than `hold_deadline_hours`: it no longer applies."""
    at = datetime.strptime(rec['at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return now() - at > timedelta(hours=cfg.get('hold_deadline_hours', 72))


def held_at(ok):
    """When the owner's hold was given, from records `read` returned ('' when there is none): a hold that ran out is
    never among them."""
    return next((r['at'] for r in ok if r['value'] == 'hold'), '')


def applied_dir(cfg, root):
    """Where the machine's ledger of records acted on is: `approval_applied`, else `.factory/applied`."""
    return Path(root) / (cfg.get('approval_applied') or '.factory/applied')


def open_store(cfg, root):
    """(store, ledger) of the owner's records: the one place that opens them, and every reader goes through it. The
    store and the key are main's (`trusted`); a relative `approval_store` is under the project, whatever folder the
    machine was started in; `None, None` when main names none."""
    cfg = trusted(root, cfg)
    if not cfg.get('approval_store'):
        return None, None
    store = Store(Path(root) / cfg['approval_store'], cfg)
    return store, Applied(applied_dir(cfg, root))


def write_local(cfg, root, item, version, value, who=''):
    """`factory approve-local`: the owner's own record, on the owner's computer where no approval function signs. It is
    marked `local` and carries no signature; with `approval_public_key` set every record must be signed, so this
    refuses. Agents never run it (the guard refuses the command and the folder is closed to them). Returns the name."""
    refuse_inside_agent('approve-local')
    if cfg.get('approval_public_key'):
        raise FactoryError("this project signs the owner's approvals: press the button on the page")
    store, _ = open_store(cfg, root)
    if store is None:
        raise FactoryError('approval_store is not set: there is nowhere to write the record')
    owners = [str(o) for o in cfg.get('owners') or []]
    who = (who or (owners[0] if len(owners) == 1 else '')).strip().lower()
    if not who:
        raise FactoryError('say who approves (--who): there is more than one owner')
    why = who_problem(who, cfg)
    if why:
        raise FactoryError(why)
    page = Path(root) / '.factory' / 'page.json'  # the page's own list says which version each item waits on
    rows = (
        {w['item']: w for w in json.loads(page.read_text(encoding='utf-8') or '{}').get('waiting', [])}
        if page.is_file()
        else {}
    )
    full = rows.get(item, {}).get('version', '')
    if not (full and (version == full or len(version) >= 12 and full.startswith(version))):  # all of it, or 12 or more
        now_on = (
            'waits on %s for %s' % (rows[item]['version'], item)
            if item in rows
            else 'waits for nothing under %s' % item
        )
        raise FactoryError(
            say(
                'Nothing was written: the page %s' % now_on,
                'A record for any other item or version would be refused, and the card would go on waiting',
                'Copy the command the page prints, or give the version it names',
            )
        )
    version = rows[item]['version']  # the start of it is enough: the record carries the whole
    via = 'practice' if strength(cfg) == 'practice' else 'local'  # every record says how strong it is
    rec = {'item': item, 'version': version, 'value': value, 'who': who, 'at': fmt(now()), 'via': via}
    rec = seal(store, rec)
    return store.put(rec)


FIRST = {}  # folder -> what set-up proposes for keys main does not hold yet (an empty main or an older one): in memory,
# set by set-up after the owner's yes to writing, never read from a file


def trusted(root, cfg):
    """`cfg` with the key and the store taken from main, as the merge job takes them, so the page, the runner and the
    merge job never disagree on which record is believed. With no settings on main, or settings that cannot be read,
    there is no store and no key: a branch's own settings file never names them."""
    from . import tasks

    raw = tasks.show(root, 'refs/remotes/origin/' + str(cfg.get('main') or 'main'), '.factory/config.json')
    try:
        on_main = json.loads(raw) if raw else {}
    except ValueError:
        on_main = {}
    on_main = on_main if isinstance(on_main, dict) else {}
    on_main = {
        **FIRST.get(str(root), {}),
        **{k: v for k, v in on_main.items() if v},
    }  # main's word first, if it has one
    return dict(cfg, **{k: on_main[k] if isinstance(on_main.get(k), type(v)) else v for k, v in KEYS_FROM_MAIN.items()})


def unread(root, cfg):
    """The sentence the page says where an approval would be shown, when main names no store; '' otherwise."""
    if source(cfg) == 'records' and not trusted(root, cfg).get('approval_store'):
        return 'approvals are read once the settings are on main: nothing you approve is counted until then'
    return ''


KEYS_FROM_MAIN = {'approval_public_key': '', 'approval_store': '', 'owners': [], 'approval_accounts': {}}  # and types


def given(root, cfg, item, version):
    """The owner's records `read` honours for one item at one version ([] with no store or no version)."""
    store, ledger = open_store(cfg, root)
    if source(cfg) != 'records' or store is None or not version:
        return []
    return read(store, ledger, cfg, {item: {'version': version, 'values': ['approve', 'hold']}})[0]


def hold_of(root, cfg, item, version):
    """`held_at` for one item at one version, read from the approval store ('' with no store or no version)."""
    return held_at(given(root, cfg, item, version))


def approved_at(root, cfg, item, version):
    """When the owner approved this exact version and nothing has acted on it yet ('' when not): the owner's own record,
    whatever the merge job said or did not say about it."""
    return next((r['at'] for r in given(root, cfg, item, version) if r['value'] == 'approve'), '')


def reader(root, cfg):
    """`approved_by(item, head)` for `flow.facts`: did the owner approve this exact version. The page asks the same."""
    return lambda item, head: approved_at(root, cfg, item, head)


def replaced_holds(good, refused, applied):
    """`good` without each hold that a later record of another value for the same item and version replaced: the owner
    held and then decided, which is a change of mind and not two answers at once. The replaced hold is listed as
    refused."""
    out = []
    for key in good:
        at, name, rec = key
        later = any(  # a sealed answer also ends an unmarked hold dated up to SLACK past it
            r['value'] != 'hold'
            and item_key(r) == item_key(rec)
            and ((a, n) > (at, name) or (sealed(r) and not sealed(rec) and rec['at'] <= slack(r['at'])))
            for a, n, r in good
        )
        if rec['value'] == 'hold' and later and not applied.has(rec):
            refused.append((name, 'a later decision replaced the hold'))
        else:
            out.append(key)
    return out


def read(store, applied, cfg, items):
    """(records to act on, [(file name, reason)] for each record refused). Nothing is dropped silently."""
    good, refused, ran_out = [], [], set()
    cfg = store.cfg or cfg
    for path in store.files():
        try:
            if path.stat().st_size > MAX_BYTES:
                raise ValueError('record is larger than %d bytes' % MAX_BYTES)
            rec = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError) as e:
            refused.append((path.name, 'not valid JSON (%s)' % e))
            continue
        why = refusal(path, rec, cfg, items)
        if why and not problems(rec) and applied.has(rec):
            why = 'already applied'  # acted on, and its item has moved on since: history, never a refusal
        if not why and rec['value'] == 'hold' and hold_ran_out(rec, cfg):
            ran_out.add(path.name)  # it holds nothing now, but an approval it contradicts stays a conflict for a person
        if why:
            refused.append((path.name, why))
        else:
            good.append((rec['at'], path.name, rec))
    good = replaced_holds(good, refused, applied)
    refused[:] = [  # a hold that ran out says so, whether or not a later decision replaced it as well
        (n, 'the hold ran out after %d hours' % cfg.get('hold_deadline_hours', 72) if n in ran_out else why)
        for n, why in refused
    ]
    # `at` is only the order records are looked at in; who may decide is decided from `owners`, never from the record
    out, seen, values = [], set(), {}
    for _, _name, rec in sorted(good, key=lambda g: g[:2]):
        if not applied.has(rec):  # a decision already applied is history, not a conflict
            values.setdefault(item_key(rec), set()).add(rec['value'])
    for _, name, rec in sorted(good, key=lambda g: g[:2]):
        key = decision_key(rec)
        if len(values.get(item_key(rec), ())) > 1 and not applied.has(
            rec
        ):  # the owner said two different things: a person decides, nothing acts
            refused.append(
                (
                    name,
                    'conflicting decisions for %s at %s: %s'
                    % (rec['item'], rec['version'][:12], ', '.join(sorted(values[item_key(rec)]))),
                )
            )
        elif name in ran_out:
            refused.append((name, 'the hold ran out after %d hours' % cfg.get('hold_deadline_hours', 72)))
        elif applied.has(rec) or key in seen:
            refused.append((name, 'already applied'))
        else:
            seen.add(key)
            out.append(rec)
    return out, refused


def records_of(store, cfg, name):
    """Every record for the item `name` the reader would honour as a decision of the owner's, whatever its version or
    value (a hold, a drop or an approval): the owner's whole history of the item, for what a later one overrides."""
    out = []
    cfg = store.cfg or cfg
    for path in store.files():
        try:
            rec = json.loads(path.read_text(encoding='utf-8'))
            if rec.get('item') == name and not refusal(
                path, rec, cfg, {name: {'version': rec['version'], 'values': list(VALUES)}}
            ):
                out.append(rec)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def versions_of(store, name):
    """The versions the store holds records for, for the item `name` (whatever the value, whoever the author)."""
    out = set()
    for path in store.files():
        try:
            rec = json.loads(path.read_text(encoding='utf-8'))
            if rec['item'] == name and isinstance(rec['version'], str):
                out.add(rec['version'])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out


def source(cfg):
    """`approval_source` from main: where the owner's approval is read from. Anything else is refused."""
    s = cfg.get('approval_source', 'review')
    if s not in SOURCES:
        raise FactoryError('approval_source must be one of %s, not %r' % (', '.join(SOURCES), s))
    return s


NOTES = []  # what the last sync left out or left waiting, for the page (one sentence, or none)
TAKE_IN = 200  # new records one sync takes in; the rest wait for the next one
NO_LINKS = 'this file system cannot keep a record write-once and read-only (it has no hard links): use another disk'


def stale(folder, prefix):
    """Remove the kit's own leftovers of a killed run (`prefix*`, made by this account, over a day old) in `folder`."""
    for p in Path(folder).glob(prefix + '*'):
        try:
            if account.owns(p.stat()) and time.time() - p.stat().st_mtime > 86400:
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink()
        except OSError:
            pass


def unfit(data, name, cfg):
    """Why the file called `name` holding `data` (None: over the size of a record) from the cloud is not taken in, or
    '': not a whole record (cut short, garbled, too big, not named by the hash of its content), or with
    `approval_public_key` its signature fails ('signature')."""
    try:
        rec = json.loads(data.decode())
        if problems(rec) or name != name_of(rec):
            return 'whole'
    except (AttributeError, ValueError, TypeError, KeyError):
        return 'whole'
    return 'signature' if signature_problem(rec, cfg) else ''


PASS = None  # {store folder: True} during a machine pass: the sync runs once for it; None elsewhere (every call runs)
LOOKS = 2000  # files from the cloud one sync judges; the rest are said and judged by the next one
KEY_MEMO = '.judged'  # a hidden file in the store (never a record): {key, files: {name: kind and sha256}} rejected
NOT_SIGNED = (
    'files in the cloud store are not signed by your key and are ignored: check that the key is the one your '
    'approval function uses, and look in the cloud folder for files it did not write.'
)
BARE = 'approval_sync holds {store} in quotes: the kit quotes it itself, so it must be bare in the text form'


def sync(cfg, store):
    """Bring new records in with the command from config on main. The command is given a fresh empty folder for each
    call (`{store}` is that folder, never the store: it cannot overwrite a record). Then the files that are whole
    records the store does not hold (and, with `approval_public_key`, are signed by it) are taken in as they came, at
    most TAKE_IN of them (the rest wait for the next sync); the readers check each as any other. A file under the name
    of a held record is a copy of it (the name is the hash of the content). A file rejected is remembered by its
    content beside the store (until the key changes) and not judged again; at most LOOKS new ones are judged in one
    sync. NOTES says, in one sentence, what was left out or waits. In a machine pass (PASS) only the first call runs,
    unless it failed. Returns whether a command ran. A failing command is an error."""
    cmd = cfg.get('approval_sync') or []
    if not cmd or (PASS is not None and str(store.dir) in PASS):
        return bool(cmd)
    if isinstance(cmd, str) and ('"{store}"' in cmd or "'{store}'" in cmd):
        raise FactoryError(BARE)
    NOTES[:] = []
    store.dir.mkdir(parents=True, exist_ok=True)
    stale(tempfile.gettempdir(), 'sfk-sync-')
    stale(store.dir, '.new-')
    memo, key = store.dir / KEY_MEMO, str(cfg.get('approval_public_key') or '')
    try:
        known = json.loads(memo.read_text(encoding='utf-8'))
        known = known['files'] if known.get('key') == key + str(os.stat(key).st_mtime_ns if key else '') else {}
    except (OSError, ValueError, AttributeError, KeyError):
        known = {}
    left, waiting, looked, taken, fresh = {'whole': 0, 'signature': 0}, 0, 0, 0, tempfile.mkdtemp(prefix='sfk-sync-')
    try:
        words = [str(c).replace('{store}', fresh) for c in cmd] if isinstance(cmd, list) else None
        r = run(words or shell_argv(cmd.replace('{store}', shlex.quote(fresh))), timeout=SYNC_TIMEOUT)
        if r.returncode != 0:
            raise FactoryError('approval_sync failed (%d): %s' % (r.returncode, (r.stderr or r.stdout).strip()[:300]))
        for f in sorted(Path(fresh).iterdir()):
            if f.name.startswith('.') or f.is_symlink() or not f.is_file() or (store.dir / f.name).exists():
                continue
            data = f.read_bytes() if f.stat().st_size <= MAX_BYTES else None
            digest = hashlib.sha256(data or f.name.encode()).hexdigest()
            kind, _, before = known.get(f.name, '').partition(' ')
            if kind in left and before == digest:  # rejected before, and the same bytes
                left[kind] += 1
            elif looked >= LOOKS:
                waiting += 1
            elif why := (unfit(data, f.name, cfg) if data else 'whole'):
                looked += 1
                known[f.name] = '%s %s' % (why, digest)
                left[why] += 1
            elif taken >= TAKE_IN:
                waiting += 1
            else:
                fd, tmp = tempfile.mkstemp(dir=str(store.dir), prefix='.new-')
                try:
                    with os.fdopen(fd, 'wb') as out:
                        out.write(data)
                    os.chmod(tmp, 0o444)
                    os.link(tmp, str(store.dir / f.name))  # never replaces
                    taken += 1
                except FileExistsError:
                    pass  # another pass took it in just now
                except OSError as e:
                    raise FactoryError(NO_LINKS + ' (%s)' % e) from None
                finally:
                    os.unlink(tmp)
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    try:
        textio.write_text(memo, json.dumps({'key': key + str(os.stat(key).st_mtime_ns if key else ''), 'files': known}))
    except OSError:
        pass  # the memo is only a saving
    said = [
        (left['signature'], NOT_SIGNED),
        (left['whole'], 'files in the cloud store are not whole approval records and are ignored.'),
        (waiting, 'more files in the cloud store are read by the next pass.'),
    ]
    NOTES[:] = [' '.join('%d %s' % (n, say) for n, say in said if n)] * any(n for n, _ in said)
    if PASS is not None:
        PASS[str(store.dir)] = True
    return True
