"""A goal check's record: one file for each wave and delivered sha, written without following a link, and read for the
CURRENT delivered sha only (a demonstration of another revision never stands for this one)."""

import json
import re
from pathlib import Path

from sfk.common import FactoryError, tree_read, tree_write

DIR = '.factory/goal'


def rel(wave, sha=''):
    """The file of `wave` at `sha`; with no sha, the one that names the last delivered sha that settled."""
    tail = re.sub(r'[^0-9a-f]', '', str(sha).lower())[:40] if sha else 'latest'
    return '%s/%s-%s.json' % (DIR, re.sub(r'[^\w.-]', '_', str(wave)), tail)


def save(root, path, data):
    Path(root, DIR).mkdir(parents=True, exist_ok=True)
    tree_write(root, path, json.dumps(data, sort_keys=True))


def load(root, path):
    try:
        got = json.loads(tree_read(root, path))
    except (OSError, ValueError, FactoryError):
        return None
    return got if isinstance(got, dict) else None


def write(root, wave, sha, data):
    save(root, rel(wave, sha), dict(data, wave=str(wave), sha=sha))


def read_current(root, wave, sha):
    """The record of `wave` at `sha`, or None (none, or one that cannot be read)."""
    got = load(root, rel(wave, sha))
    return got if got and got.get('sha') == sha else None


def settle(root, wave, sha):
    """The last delivered sha of `wave` that has a record that stands: a later pass starts from it."""
    save(root, rel(wave), {'sha': sha})


def latest(root, wave):
    got = load(root, rel(wave)) or {}
    return got['sha'] if isinstance(got.get('sha'), str) else ''
