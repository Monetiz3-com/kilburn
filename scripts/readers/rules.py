"""Reading by a small table of rules: for each language a few patterns for public names and for imports, applied line
by line after crude comment stripping. It says `rules` and never claims the exactness of a parser. A record is
`{'how': 'rules', 'symbols': [...], 'raw': [{'mod', 'level', 'names', 'line'}]}`: raw imports, resolved later by
`resolve` once every file's place in the project is known."""

import re

from .analyse import MAX_LINE, READERS

MAX_SYMBOLS, MAX_RAW = 400, 2000  # a file lists no more than this; one with more is cut and says so


# One pass over the text: a string is kept whole (so a glob such as "src/**" opens no comment), a comment is blanked
# with its lines kept. A quote that does not close on its line (an apostrophe, a lifetime, a regular expression) keeps
# the rest of its line; a template or a comment with no end runs to the end of the file. Each start is consumed.
_C_TOKEN = re.compile(
    r"""(?P<s>"(?:\\.?|[^"\\\n])*(?:"|(?=\n)|\Z)|'(?:\\.?|[^'\\\n])*(?:'|(?=\n)|\Z)|`(?:\\.?|[^`\\])*(?:`|\Z))|(?P<c>/\*.*?(?:\*/|\Z)|//[^\n]*)""",
    re.S,
)


def _blank(m):
    return m.group('s') if m.group('s') is not None else '\n' * m.group().count('\n')


def clean(data, comment):
    """The text as lines, with comments blanked (their lines stay) for the C-like languages."""
    text = data.decode('utf-8-sig', 'replace')
    if comment == 'c':
        text = _C_TOKEN.sub(_blank, text)
    return text.split('\n')


def hidden(data):
    """[(line number, text)] for every line a block comment covers. A rule reader cannot tell a comment from a stray
    quote or a regular expression that looks like the start of one, so what such a comment hides is read again, for
    imports only, and kept: a commented-out import then gives an edge too many, never a real import lost."""
    text, out, seen, line = data.decode('utf-8-sig', 'replace'), [], 0, 1
    for m in _C_TOKEN.finditer(text):
        if m.group('c') and m.group('c').startswith('/*'):
            line += text.count('\n', seen, m.start())
            seen = m.start()
            out += [(line + i, t[:MAX_LINE]) for i, t in enumerate(m.group('c').split('\n'))]
    return out


def scan(lang, data):
    table = RULES[lang]
    syms, raw, extra = [], [], {}
    lines = clean(data, table.get('comment'))
    skip = {'c': ('//',), 'hash': ('#',)}.get(table.get('comment'), ())
    for n, line in enumerate(lines, 1):
        line = line[:MAX_LINE]
        if line.lstrip().startswith(skip) if skip else False:
            continue
        for rx, kind in table['symbols']:
            m = rx.search(line)
            if m:
                if len(syms) < MAX_SYMBOLS:
                    syms.append({'name': m.group(1), 'kind': kind, 'line': n})
                else:
                    extra['cut'] = True  # the file has more names than the reader keeps
                break
        for m in table['import'].finditer(line) if table.get('import') else ():  # every import on the line
            if len(raw) < MAX_RAW:
                raw.append(table['parse'](m, n))
        m = table['decl'].match(line) if table.get('decl') and len(extra.get('decl', ())) < MAX_SYMBOLS else None
        if m:  # a top-level name a file declares (Kotlin: `fun`, `val`, `class` at the first column)
            extra.setdefault('decl', []).append([extra.get('pkg', ''), m.group(1)])
        m = table['package'].search(line) if table.get('package') and 'pkg' not in extra else None
        if m:
            extra['pkg'] = m.group(1)
    for n, line in hidden(data) if table.get('comment') == 'c' and table.get('import') else ():
        for m in table['import'].finditer(line):
            if len(raw) < MAX_RAW:
                raw.append(dict(table['parse'](m, n), commented=True))
    if table.get('reexport') and raw and not syms and table['reexport'].search('\n'.join(lines)):
        extra['passes'] = True  # a barrel: exports nothing of its own and passes names on from other files
    return dict(extra, how='rules', symbols=syms, raw=raw)


def _py_import(m, n):
    if m.group('from') is not None:
        mod = m.group('from')
        level = len(mod) - len(mod.lstrip('.'))
        names = [x.split(' as ')[0].strip(' ()\\') for x in m.group('rest').split(',')]
        return {'mod': mod.lstrip('.'), 'level': level, 'names': [x for x in names if x], 'line': n}
    mods = [x.split(' as ')[0].strip() for x in m.group('rest').split(',')]
    return {'mod': mods[0], 'level': 0, 'names': [], 'line': n, 'more': mods[1:]}


def _one(m, n):
    """An import that names one thing in its first group."""
    return {'mod': m.group(1), 'level': 0, 'names': [], 'line': n}


def _c(m, n):
    return {'mod': m.group(2), 'level': 0, 'names': [], 'line': n, 'system': m.group(1) == '<'}


def _rust(m, n):
    return {'mod': m.group(1), 'level': 0, 'names': [], 'line': n, 'decl': 'mod' in m.group(0).split()[:2]}


def _t(*rx):
    return [(re.compile(r), k) for r, k in rx]


RULES = {
    'Python': {
        'symbols': _t((r'^(?:async\s+)?(?:def|class)\s+([A-Za-z]\w*)', 'definition')),
        'import': re.compile(r'^\s*(?:from\s+(?P<from>\.*[\w.]*)\s+import|import)\s+(?P<rest>[\w., ()\\*]+)'),
        'parse': _py_import,
    },
    'JavaScript': {
        'comment': 'c',
        'symbols': _t(
            (
                r'export\s+(?:default\s+)?(?:declare\s+)?(?:async\s+)?(?:function\*?|class|const|let|var|abstract\s+class|interface|type|enum|namespace)\s+([\w$]+)',
                'export',
            ),
            (r'(?:module\.)?exports\.([\w$]+)\s*=', 'export'),
        ),
        'import': re.compile(r"""(?:\bfrom\s+|\bimport(?:\s*\()?\s*|\brequire\s*\(\s*)['"]([^'"]+)['"]"""),
        'parse': _one,
        'reexport': re.compile(r"""\bexport\s+(?:type\s+)?(?:\*(?:\s+as\s+[\w$]+)?|\{[^}]*\})\s*from\s*['"]"""),
    },
    'Go': {
        'comment': 'c',
        'symbols': _t(
            (r'^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)', 'function'), (r'^(?:type|var|const)\s+([A-Z]\w*)', 'name')
        ),
        'import': re.compile(r'^(?:import\s+|\t)(?:[\w.]+\s+)?"([^"]+)"\s*$'),
        'parse': _one,
    },
    'Java': {
        'comment': 'c',
        'symbols': _t(
            (
                r'^\s*public\s+(?:(?:final|abstract|static|sealed|non-sealed|strictfp)\s+)*(?:class|@interface|interface|enum|record)\s+(\w+)',
                'class',
            )
        ),
        'import': re.compile(r'^\s*import\s+(?:static\s+)?([\w.*]+)\s*;'),
        'package': re.compile(r'^\s*package\s+([\w.]+)\s*;'),
        'parse': _one,
    },
    'Kotlin': {
        'comment': 'c',
        'symbols': _t(
            (
                r'^\s*(?:public\s+)?(?:(?:data|sealed|open|abstract)\s+)*(?:class|interface|object|fun)\s+(\w+)',
                'definition',
            )
        ),
        'import': re.compile(r'^\s*import\s+([\w.*]+)'),
        'package': re.compile(r'^\s*package\s+([\w.]+)'),
        'decl': re.compile(
            r'^(?!private)(?:\w+\s+)*?(?:class|interface|object|typealias|val|var|fun)\s+'
            r'(?:<[^>]*>\s*)?(?:[\w<>?,. ]*\.)?(\w+)'
        ),
        'parse': _one,
    },
    'Rust': {
        'comment': 'c',
        'symbols': _t(
            (
                r'^\s*pub(?:\([^)]*\))?\s+(?:async\s+)?(?:fn|struct|enum|trait|mod|const|static|type)\s+(\w+)',
                'definition',
            )
        ),
        'import': re.compile(r'^\s*(?:pub(?:\([^)]*\))?\s+)?(?:use|mod)\s+([\w:]+)'),
        'parse': _rust,
    },
    'C': {'comment': 'c', 'symbols': [], 'import': re.compile(r'^\s*#\s*include\s+([<"])([^>"]+)[>"]'), 'parse': _c},
    'Ruby': {
        'comment': 'hash',
        'symbols': _t((r'^\s*(?:class|module)\s+([A-Z]\w*)', 'class'), (r'^\s*def\s+(?:self\.)?(\w+)', 'function')),
        'import': re.compile(r"""^\s*require(?:_relative)?(?:\s*\()?\s*['"]([^'"]+)['"]"""),
        'parse': lambda m, n: dict(_one(m, n), relative='require_relative' in m.group(0)),
    },
    'PHP': {
        'comment': 'c',
        'symbols': _t(
            (r'^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait|enum)\s+(\w+)', 'class'),
            (r'^\s*function\s+(\w+)', 'function'),
        ),
        'import': re.compile(r"""^\s*(?:use\s+([\w\\]+)|(?:require|include)(?:_once)?(?:\s*\()?\s*['"]([^'"]+)['"])"""),
        'parse': lambda m, n: {
            'mod': m.group(1) or m.group(2),
            'level': 0,
            'names': [],
            'line': n,
            'path': m.group(2) is not None,
        },
    },
    'C#': {
        'comment': 'c',
        'symbols': _t(
            (
                r'^\s*public\s+(?:(?:static|sealed|abstract|partial)\s+)*(?:class|interface|enum|struct|record)\s+(\w+)',
                'class',
            )
        ),
        'import': re.compile(r'^\s*using\s+(?:static\s+)?([\w.]+)\s*;'),
        'package': re.compile(r'^\s*namespace\s+([\w.]+)'),
        'parse': _one,
    },
    'Swift': {
        'comment': 'c',
        'symbols': _t(
            (r'^\s*(?:public|open)\s+(?:final\s+)?(?:class|struct|enum|protocol|func)\s+(\w+)', 'definition')
        ),
        'import': re.compile(r'^\s*import\s+(\w+)'),
        'parse': _one,
    },
}
for _alias, _real in (('TypeScript', 'JavaScript'), ('Vue', 'JavaScript'), ('Svelte', 'JavaScript'), ('C++', 'C')):
    RULES[_alias] = RULES[_real]


def register(langs):
    for lang in langs:
        READERS[lang] = lambda data, lang=lang: scan(lang, data)


register([lang for lang in RULES if lang != 'Python'])
