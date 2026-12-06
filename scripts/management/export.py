"""`factory records export --redacted`: the run records (each run's own file and the chain of entries) written out as
one JSON line each, with every stretch the kit's own scan takes for a secret withheld and every private name on the
owner's list replaced, and the kit's version in each line's metadata. It reads and prints; it changes nothing. What it
withholds is what the scan knows: a secret in a shape it does not know passes, so read the file before you send it.
A line of the chain that is changed here no longer verifies against its hash: this is a copy to read, not the record."""

import json
import re
import sys
from pathlib import Path

from sfk import __version__, leaks, records
from sfk.common import FactoryError, refuse_inside_agent

NAME = '(a private name)'
LABELS = {'path': '(withheld: a path)', 'host': '(withheld: a host)', 'email': '(withheld: an address)'}
NEEDS = (
    'Nothing was exported: the records hold what the agents ran and said, and a copy with the secrets and private '
    'names left in is not made. Ask again with --redacted to get a copy with them withheld.'
)
SEES = (
    'a chain cut back together with its head.json, or both files removed, is not seen by this check, and nothing '
    'else in the kit keeps the count: keep the number above somewhere else to compare'
)
WARN = 'secrets in a shape the kit does not know are not withheld: read the file before you share it'


def text_of(value, names):
    """One string with what the scan finds withheld, each by its own label, and each private name replaced, in any
    letter case. The names are replaced in the string itself, never in a written-out copy of the record."""
    for kind, found in leaks.scan_text(value, [], 'builtin'):
        value = value.replace(found, LABELS.get(kind, leaks.SECRET_WITHHELD))
    for n in sorted(names, key=len, reverse=True):
        value = re.sub(re.escape(n), NAME, value, flags=re.IGNORECASE)
    return value


def clean(value, names):
    """`value`, every key and every string in it (a file's text too) put through `text_of`."""
    if isinstance(value, str):
        return text_of(value, names)
    if isinstance(value, list):
        return [clean(x, names) for x in value]
    if isinstance(value, dict):
        return {(text_of(k, names) if isinstance(k, str) else k): clean(v, names) for k, v in value.items()}
    return value


def verify(chain):
    """`factory records verify`: each problem, then the count and what this check does not see."""
    before = chain.head.read_text(encoding='utf-8') if chain.head.exists() else ''
    bad = chain.verify()
    if (
        before and not bad and chain.head.read_text(encoding='utf-8') != before
    ):  # the repair is said here too, not on stderr alone
        print('records: head.json was one entry behind the file (a stop between the two writes): repaired')
    for b in bad:
        print('PROBLEM ' + b)
    print('records: %d entries, %s' % (len(chain.entries()), 'chain broken' if bad else 'chain intact'))
    if not chain.key:
        print('(no key is set: this finds damage, not a rewrite)')
    print(SEES)
    return 1 if bad else 0


def lines(root, cfg):
    """[(kind, record)] of every run's own file under the project's runs folder and every entry of the chain; a file
    that is a link is not followed."""
    out = []
    for p in sorted(Path(root).glob('.factory/runs/*/*/run.json')):
        try:
            out.append(('run', json.loads(p.read_text(encoding='utf-8')))) if not p.is_symlink() else None
        except (OSError, ValueError):
            continue
    chain = records.Records(records.records_dir(cfg, root))
    out += [] if chain.file.is_symlink() else [('entry', e) for e in chain.entries()]
    return out


def run(a, root, cfg):
    if a.action == 'verify':
        return verify(records.Records(records.records_dir(cfg, root)))
    refuse_inside_agent('records export')
    if not a.redacted:
        raise FactoryError(NEEDS)
    names = leaks.listed_terms(root)
    state = 'broken' if records.Records(records.records_dir(cfg, root)).verify() else 'intact'
    for kind, rec in lines(root, cfg):
        meta = {'kind': kind, 'kit_version': rec.get('kit') or 'not recorded', 'exported_with': __version__}
        print(json.dumps({'meta': dict(meta, redacted=True, chain=state), 'record': clean(rec, names)}, sort_keys=True))
    print(WARN + ('; chain: broken, run `factory records verify`' if state == 'broken' else ''), file=sys.stderr)
    return 0
