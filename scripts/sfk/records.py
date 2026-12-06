"""Append-only, hash-chained run records, written by the runner only.

Each line of `records.jsonl` holds one entry: a sequence number, the time, the run and agent it belongs to, its
kind (run, tool_call, transcript, flag, resume, ...), its data, the previous entry's hash and its own hash over all
of that. `head.json` keeps the last sequence number and hash, so entries cut off the end alone are caught; a chain cut
back together with its head, or both files removed, is not seen, and nothing else keeps the count. With
FACTORY_RECORDS_KEY set the hashes are HMACs: whoever can write the folder without the key cannot add or change an
entry that verifies; with no key the check finds damage, not a rewrite. Rows are withheld by `leaks.withhold` before
they are written; a secret in a shape the scan does not know stays in clear.

The folder is the runner's: `.factory/records/` by default, or `records_dir` in the config (a path outside the
repository is best). It is never inside an agent's worktree, the pre-tool hook refuses agents' reads and writes of
it, and in container isolation it is not mounted. `factory records verify` checks the whole chain.
"""

import hashlib
import hmac
import json
import os
import sys
import threading
from pathlib import Path

from hostos import textio

from . import leaks
from .common import FactoryError, fmt, now

GENESIS = '0' * 64
TEXT_LIMIT = 256 * 1024
_LOCK = threading.Lock()


def records_dir(cfg, root):
    d = (cfg or {}).get('records_dir') or ''
    if not d:
        return Path(root) / '.factory' / 'records'
    p = Path(os.path.expanduser(d))
    return p if p.is_absolute() else Path(root) / p


def canonical(entry):
    return json.dumps({k: v for k, v in entry.items() if k != 'hash'}, sort_keys=True, separators=(',', ':'))


class Records:
    def __init__(self, folder, key=None):
        self.dir = Path(folder)
        self.file = self.dir / 'records.jsonl'
        self.head = self.dir / 'head.json'
        k = key if key is not None else os.environ.get('FACTORY_RECORDS_KEY', '')
        self.key = k.encode() if k else b''

    def digest(self, entry):
        body = canonical(entry).encode()
        if self.key:
            return hmac.new(self.key, body, hashlib.sha256).hexdigest()
        return hashlib.sha256(body).hexdigest()

    def _head(self):
        if not self.head.exists():
            return 0, GENESIS
        h = json.loads(self.head.read_text(encoding='utf-8'))
        return int(h['seq']), h['hash']

    def _last(self):
        """The file's last line as an entry (None when there is none, or it is not one), read from the end."""
        try:
            with open(str(self.file), 'rb') as f:
                size, n = f.seek(0, 2), 1 << 16
                while True:
                    f.seek(max(0, size - n))
                    tail = f.read().rstrip(b'\n').split(b'\n')
                    if len(tail) > 1 or n >= size:
                        break
                    n *= 4
            e = json.loads(tail[-1])
        except (OSError, ValueError):
            return None
        return e if isinstance(e, dict) else None

    def _adopt(self, e):
        """When `e`, the file's last entry, follows the head exactly and holds (a stop fell between the entry's line and
        the head), the head takes it and says so; True then. Anything else that disagrees is left to the caller."""
        seq, prev = self._head()
        if not (e and e.get('seq') == seq + 1 and e.get('prev') == prev and self.digest(e) == e.get('hash')):
            return False
        tmp = self.head.with_name('head.json.tmp')
        textio.write_text(tmp, json.dumps({'seq': e['seq'], 'hash': e['hash']}))
        os.replace(str(tmp), str(self.head))
        print(
            'records: head.json was one entry behind the file (a stop between the two writes): now %d' % e['seq'],
            file=sys.stderr,
        )
        return True

    def append(self, kind, data=None, run='', agent=''):
        """Add one entry after the head. A head one entry behind the file's last line, which follows it and holds, is
        repaired first; any other disagreement between the two is refused in words."""
        with _LOCK:
            self.dir.mkdir(parents=True, exist_ok=True)
            last = self._last()
            try:
                have = (last.get('seq'), last.get('hash')) if last else None
                if have != self._head() and not (self._head() == (0, GENESIS) and not self.file.exists()):
                    if not self._adopt(last):
                        raise ValueError('the last line of records.jsonl is not the recorded head')
                seq, prev = self._head()
            except (OSError, ValueError, KeyError) as why:
                raise FactoryError('run records not written: %s; run `factory records verify`' % why) from why
            entry = {
                'seq': seq + 1,
                'at': fmt(now()),
                'run': run,
                'agent': agent,
                'kind': kind,
                'data': leaks.withhold(data or {}, (), ('path', 'host', 'email')),
                'prev': prev,
            }
            entry['hash'] = self.digest(entry)
            with open(str(self.file), 'a') as f:
                f.write(json.dumps(entry, sort_keys=True) + '\n')
                f.flush()
                os.fsync(f.fileno())
            tmp = self.head.with_name('head.json.tmp')
            textio.write_text(tmp, json.dumps({'seq': entry['seq'], 'hash': entry['hash']}))
            os.replace(str(tmp), str(self.head))
            return entry

    def entries(self, run=None):
        if not self.file.exists():
            return []
        out = []
        for ln in self.file.read_text(errors='replace', encoding='utf-8').splitlines():
            try:
                e = json.loads(ln)
            except ValueError:  # a cut-off line is told by `verify`, which every reader of the entries runs first
                continue
            if isinstance(e, dict) and (run is None or e.get('run') == run):
                out.append(e)
        return out

    def verify(self):
        """Every problem in the chain: an edited, deleted, inserted or reordered entry, or a tail cut off while the head
        stayed. A head one entry behind (a stop between the two writes) is repaired. A chain cut back together with its
        head, or both files removed, is not seen here."""
        problems, prev, seq, e = [], GENESIS, 0, None
        if not self.file.exists():
            return [] if not self.head.exists() else ['records.jsonl is missing but head.json exists']
        for i, ln in enumerate(self.file.read_text(errors='replace', encoding='utf-8').splitlines(), 1):
            try:
                e = json.loads(ln)
                if not isinstance(e, dict):
                    raise ValueError(ln)
            except ValueError:
                problems.append('line %d is not JSON' % i)
                prev = None
                continue
            if e.get('seq') != seq + 1:
                problems.append(
                    'line %d: sequence %s after %d (an entry was deleted, added or moved)' % (i, e.get('seq'), seq)
                )
            if prev is not None and e.get('prev') != prev:
                problems.append('line %d: does not follow the previous entry (chain broken)' % i)
            if self.digest(e) != e.get('hash'):
                problems.append('line %d: content does not match its hash (edited)' % i)
            seq, prev = e.get('seq') if isinstance(e.get('seq'), int) else seq + 1, e.get('hash')
        try:
            hseq, hhash = self._head()
        except (OSError, ValueError, KeyError):
            return problems + ['head.json is unreadable']
        if (hseq, hhash) != (seq, prev) and not (not problems and self._adopt(e)):
            problems.append(
                'the last entry (%d) is not the recorded head (%d): entries were cut off or added' % (seq, hseq)
            )
        return problems


def ingest_run(rec, run_id, agent, run_dir, text_limit=TEXT_LIMIT):
    """Move one finished agent run into the records: its meta, every hook decision, and its transcript. Returns
    the whole transcript text (the record keeps the first `text_limit` characters), or None without one."""
    run_dir = Path(run_dir)
    text = None
    meta = {}
    if (run_dir / 'meta.json').exists():
        try:
            meta = json.loads((run_dir / 'meta.json').read_text(encoding='utf-8'))
        except ValueError:
            meta = {'unreadable': True}
    rec.append('run', dict(meta, run_dir=run_dir.name), run=run_id, agent=agent)
    from management import boxrecord

    from .hook import guard_lines  # the box's own folder too: what the agent's side wrote is a row, never a verdict

    for ln, src in guard_lines(run_dir, 'events.jsonl'):
        row = boxrecord.row(ln) or {'unreadable': ln[:200]}
        rec.append('tool_call', {'from_the_box': row} if src == 'box' else row, run=run_id, agent=agent)
    log = run_dir / 'agent.log'
    if log.exists():
        text = log.read_text(errors='replace', encoding='utf-8')
        text = text.split('\n--- stdout\n', 1)[-1]  # the agent's own output; the prompt is the runner's
        rec.append(
            'transcript',
            {
                'text': text[:text_limit],
                'truncated': len(text) > text_limit,
                'sha256': hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest(),
            },
            run=run_id,
            agent=agent,
        )
    return text


def verify_or_raise(rec):
    bad = rec.verify()
    if bad:
        raise FactoryError('run records failed verification:\n  ' + '\n  '.join(bad))
