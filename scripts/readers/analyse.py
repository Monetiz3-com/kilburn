"""What one file's content says, as a small record that depends on the content and the language and on nothing else
(so it can be kept by content id). Binary, generated and minified files are noted and not read further; the
language's reader, when there is one, adds symbols and imports and says how it read."""

import json

from sfk.common import says_generated

READERS = {}  # language -> function(data: bytes) -> dict, filled by the readers
MAX_LINE = 2000  # a reader looks at no more than this many characters of a line


def analyse(lang, kind, data):
    rec = {'bytes': len(data)}
    if b'\0' in data[:8000]:
        rec['skip'] = 'binary'
        return rec
    rec['lines'] = lines = data.count(b'\n') + (1 if data and not data.endswith(b'\n') else 0)
    if says_generated(data[:1000].decode('utf-8', 'replace')):  # the kit's one rule for a generated header
        rec['skip'] = 'generated'
    elif kind != 'doc' and lang != 'Jupyter notebook' and len(data) > 2000 and len(data) / lines > 300:
        rec['skip'] = 'minified'
    elif lang in READERS:
        rec.update(READERS[lang](data))
    return rec


def dumps(rec):
    return json.dumps(rec, sort_keys=True, separators=(',', ':'))
