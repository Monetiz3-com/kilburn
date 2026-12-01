"""The dependency specs of a `pyproject.toml`, read with no TOML library: one reading on every Python. Text in, specs
out, or `CannotRead` naming the line (what the wave limit then does with a file it cannot read is `sfk/limits.py`)."""

import re


class CannotRead(Exception):
    """A dependency file the check cannot read; its message is what the refusal says."""


PLAIN = r"""(?:"[^"\\\n]*"|'[^'\n]*')"""  # one string on one line, with no escape in it
PIECE = re.compile(r"""\"\"\"|\'\'\'|"(?:[^"\\\n]|\\.)*"|'[^'\n]*'|#.*|[\[\]{}]|[^"'#\[\]{}]+""")
POETRY = r'tool\.poetry\.(?:group\.[^.]+\.)?(?:dev-)?dependencies'  # a table whose KEYS are the packages
LISTS = ('project.optional-dependencies', 'dependency-groups', 'tool.pdm.dev-dependencies')  # each key: a list of specs
ONE = (('project', 'dependencies'), ('build-system', 'requires'), ('tool.uv', 'dev-dependencies'))  # one such list
HIDES = (  # a key that would carry packages in a form this reader does not read
    ('project', 'optional-dependencies'), ('tool.poetry', 'dependencies'), ('tool.poetry', 'dev-dependencies'),
    ('tool.poetry', 'group'), ('tool.pdm', 'dev-dependencies'), ('tool', 'poetry'), ('tool', 'uv'), ('tool', 'pdm'),
    ('', 'project'), ('', 'dependency-groups'), ('', 'build-system'), ('', 'tool'),
)  # fmt: skip
CLOSE = {'"""': re.compile(r'(?:[^"\\]|\\.|"(?!""))*"""'), "'''": re.compile(r"[^\n]*?'''")}


def pyproject_specs(path, text):
    """The dependency specs of a project, read with no TOML library: one reading on every Python. It reads `[project]`
    (dependencies and optional-dependencies), `[dependency-groups]`, `[build-system] requires`, uv's `dev-dependencies`,
    PDM's dev groups and the names of Poetry's dependency tables, but ONLY in the plain shape it fully understands (a
    header written plainly; each list made of plain strings, one to a line or many, with no escape in them). Whatever
    else it meets where a package could be named, in a form it does not read, it refuses, naming the line, so a package
    is never counted as absent. Other tables are only walked, to find where the next header is."""
    delim, depth, table, specs, held = '', 0, '', [], None
    for n, line in enumerate((text or '').splitlines(), 1):
        cannot = CannotRead(
            '%s line %d is not in a form this reader knows (%s); the package limit cannot be checked'
            % (path, n, line.strip()[:60])
        )
        again, clean, pos = bool(delim or depth), '', 0
        while pos < len(line):
            if delim:
                m = CLOSE[delim].match(line, pos)
                if m and line[m.end() : m.end() + 1] == delim[0]:  # a run of four quotes or more: not read
                    raise cannot
                clean, pos, delim = (
                    clean + (line[pos : m.end()] if m else line[pos:]),
                    m.end() if m else len(line),
                    '' if m else delim,
                )
                continue
            m = PIECE.match(line, pos)
            if not m:  # a quote that never closes, or a stray character
                raise cannot
            t, pos = m.group(), m.end()
            if t in ('"""', "'''"):
                delim = t
            elif t[0] == '#':
                break
            depth += (t in '[{') - (t in ']}')
            clean += t
        if depth < 0:
            raise cannot
        strict = table in ('', 'project', 'build-system', 'dependency-groups', 'tool.poetry') or table.startswith(
            'project.'
        )
        strict = strict or re.fullmatch(POETRY, table) or re.fullmatch(r'tool\.poetry\.group\.[^.]+', table)
        if again:
            if held is not None:
                held += ' ' + clean
        elif clean.strip():
            s = clean.strip()
            if s[0] == '[':
                key = r"""(?:[A-Za-z0-9_-]+|"[^"\\\n]*"|'[^'\n]*')"""  # a name; a string with no escape in it
                head = re.fullmatch(r'\[{1,2}\s*(%s(?:\s*\.\s*%s)*)\s*\]{1,2}' % (key, key), s)
                if not head:
                    raise cannot
                table = '.'.join(x.strip('"\'') for x in re.findall(key, head.group(1)))
                if sub := re.fullmatch(POETRY + r'\.([^.]+)', table):  # `[tool.poetry.dependencies.rich]`
                    specs.append(sub.group(1))
                continue
            m = re.fullmatch(r'([A-Za-z0-9_-]+|"[^"\\\n]*"|\'[^\'\n]*\')\s*=\s*(.*)', s, re.S)
            name = m.group(1).strip('"\'') if m else ''
            others = table in ('tool', 'tool.uv', 'tool.pdm') and re.match(r'(?:dev-)?dependencies|poetry|uv|pdm', s)
            hidden = (table, name) in HIDES or (
                name == 'dependencies' and re.fullmatch(r'tool\.poetry\.group\.[^.]+', table)
            )
            if not m and (strict or others) or m and hidden:
                raise cannot
            if m and ((table, name) in ONE or table in LISTS):
                held = m.group(2)
            elif m and re.fullmatch(POETRY, table) and name != 'python':
                specs.append(name)
        if held is not None and not (delim or depth):
            if not re.fullmatch(r'\[\s*(?:%s\s*,\s*)*(?:%s\s*,?\s*)?\]' % (PLAIN, PLAIN), held):
                raise cannot
            specs += [x[1:-1] for x in re.findall(PLAIN, held)]
            held = None
    if delim or depth:
        raise CannotRead('%s ends inside a string or a list; the package limit cannot be checked' % path)
    return specs
