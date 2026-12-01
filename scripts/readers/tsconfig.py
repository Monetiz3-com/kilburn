"""A tsconfig.json or jsconfig.json read as the compiler reads it, from the text of that one file: JSON with comments,
trailing commas and maybe a byte-order mark. It returns what the file says; following `extends` and matching an alias
against the project's files is the map's, which knows the project."""

import json
import re

from . import rules


def parse(text):
    """{'extends': [names], 'baseUrl': text or None, 'paths': {pattern: [targets]} or None} for the text of a config;
    None when it is not JSON once comments, trailing commas and a byte-order mark are set aside."""
    clean = '\n'.join(rules.clean(text.lstrip('﻿').encode(), 'c'))
    try:
        obj = json.loads(re.sub(r',(\s*[}\]])', r'\1', clean))
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    ext = obj.get('extends')
    opts = obj.get('compilerOptions')
    opts = opts if isinstance(opts, dict) else {}
    return {
        'extends': [e for e in (ext if isinstance(ext, list) else [ext]) if isinstance(e, str)],
        'baseUrl': opts['baseUrl'] if isinstance(opts.get('baseUrl'), str) else None,
        'paths': opts['paths'] if isinstance(opts.get('paths'), dict) else None,
    }
