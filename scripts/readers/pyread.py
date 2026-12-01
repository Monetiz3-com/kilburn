"""Python read by the standard library's own parser: public top-level names with their lines, every import (also those
inside functions), and whether the file only passes names on (a package's `__init__` that re-exports). A file the
running Python's parser cannot read (broken syntax, a newer grammar, a parser that gives up on a deeply nested
expression) falls back to the rules reader and says why: the parser of another Python minor may accept other files,
which is why the Python minor version is part of every cached record's key."""

import ast
import warnings

from . import rules
from .analyse import READERS

KINDS = {ast.FunctionDef: 'function', ast.AsyncFunctionDef: 'function', ast.ClassDef: 'class'}


def read(data):
    try:
        with warnings.catch_warnings():  # the parser's remarks about someone else's file are not the reader's to print
            warnings.simplefilter('ignore')
            tree = ast.parse(data.decode('utf-8-sig', 'replace'))
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        rec = rules.scan('Python', data)
        rec['error'] = ('%s: line %s' % (type(e).__name__, getattr(e, 'lineno', None) or '?'))[:80]
        return rec
    syms, raw, names = [], [], []
    for node in tree.body:
        kind = KINDS.get(type(node))
        if kind and not node.name.startswith('_'):
            syms.append({'name': node.name, 'kind': kind, 'line': node.lineno})
        if _is_all(node) and isinstance(node.value, (ast.List, ast.Tuple)):
            names = [e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    passes = all(
        isinstance(n, (ast.Import, ast.ImportFrom))
        or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
        or _is_all(n)
        for n in tree.body
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                raw.append({'mod': a.name, 'level': 0, 'names': [], 'line': node.lineno})
        elif isinstance(node, ast.ImportFrom):
            raw.append(
                {
                    'mod': node.module or '',
                    'level': node.level,
                    'names': [a.name for a in node.names],
                    'line': node.lineno,
                }
            )
    have = {s['name'] for s in syms}
    syms += [{'name': n, 'kind': 'name', 'line': 1} for n in names if n not in have and not n.startswith('_')]
    main = any(
        isinstance(n, ast.If) and any(isinstance(c, ast.Constant) and c.value == '__main__' for c in ast.walk(n.test))
        for n in tree.body
    )
    rec = {
        'how': 'parser',
        'symbols': syms[: rules.MAX_SYMBOLS],
        'raw': sorted(raw, key=lambda r: r['line'])[: rules.MAX_RAW],
    }
    if len(syms) > rules.MAX_SYMBOLS:
        rec['cut'] = True  # the file has more names than the reader keeps
    if passes and raw:
        rec['passes'] = True
    if main:
        rec['main'] = True
    return rec


def _is_all(node):
    return isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__all__' for t in node.targets)


READERS['Python'] = read
