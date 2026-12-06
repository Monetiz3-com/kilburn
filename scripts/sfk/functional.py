"""The plan check's guard for a functional specification: a document in `docs/plan/functional/` whose requirement ids
were not made after its last change is refused, because the requirements the plan serves would no longer be the
document's. The ids are made by `factory plan ids` (`scripts/planning/requirement_ids.py`), which writes the
document's hash into the sidecar `<name>.ids.json`; this compares it."""

import hashlib
import json
from pathlib import Path

DIR = 'docs/plan/functional'
NOT_REQUIREMENTS = 'not-requirements.json'  # beside a document: the parts of it said not to be requirements


def document_hash(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:10]


def acknowledged(path):
    """The hashes of the parts of the document at `path` that `<name>.not-requirements.json` beside it says are not
    requirements: {"parts": [{"hash": ..., "why": the reason in words}]}; a part with no reason is not said."""
    try:
        said = json.loads(path.with_suffix('.' + NOT_REQUIREMENTS).read_text(encoding='utf-8'))['parts']
        return {x['hash'] for x in said if x.get('why')}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def problems(root):
    """`path:1: sentence` lines for each document whose ids were never made or were made before its last change."""
    from planning import requirement_ids  # it imports this module

    out = []
    for p in sorted((Path(root) / DIR).glob('*.md')):
        try:
            made = json.loads(p.with_suffix('.ids.json').read_text(encoding='utf-8')).get('document')
        except (OSError, ValueError, AttributeError):
            made = None
        if made != document_hash(p):
            rel = p.relative_to(root)
            out.append(
                '%s:1: the document changed since its requirement ids were made: run `factory plan ids %s`' % (rel, rel)
            )
        said = acknowledged(p)  # computed from the document and its own file, never from what the sidecar says
        for first, last, why, h in requirement_ids.left_out(p.read_text(encoding='utf-8')):
            if h not in said:
                out.append(
                    '%s:%d: lines %d to %d were not made into a requirement (%s): '
                    'say in %s.%s that they are not requirements'
                    % (p.relative_to(root), first, first, last, why, p.stem, NOT_REQUIREMENTS)
                )
    return out
