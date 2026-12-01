"""Scala (2 and 3, with braces or without) read by rules: one file in, its names and imports out.

What it reads, per file: the packages (chained `package a` / `package b`, `package a.b`, braced, `package object`),
the classes, traits, objects, case classes, enums (and their cases), type aliases and the top-level and member
definitions, the imports (selectors `{C, D}`, wildcards `_` and `*`, renames `=>` and `as`, `given`, relative imports,
imports inside blocks), and the capitalised names a file uses. What it does NOT read: macros, implicit or given
resolution by type, members a class inherits or an export passes on, type-level references, names built at run time,
names in strings and comments, and a member written on the same line as its class. Following the imports to files is
the map's (`codemap.resolve_scala`)."""

import re

from .analyse import MAX_LINE, READERS

MAX_SYMBOLS, MAX_RAW, MAX_DECL, MAX_USES, MAX_JOIN = 600, 2000, 800, 1500, 60

LEXEME = re.compile(r'//[^\n]*|/\*|"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n]|\\u[0-9a-fA-F]{4})\'')
IDENT = r'(?:`[^`\n]+`|[A-Za-z_$][\w$]*)'
PATH = r'%s(?:\s*\.\s*%s)*' % (IDENT, IDENT)
MODS = (
    r'(?:@[\w.]+(?:\([^)\n]*\))?\s+)*'
    r'(?:(?:(?:private|protected)(?:\[[\w.]+\])?|final|sealed|abstract|implicit|lazy|override|case|open|inline|'
    r'transparent|opaque|infix|erased)\s+)*'
)
DECL = re.compile(
    r'^\s*(?P<mods>' + MODS + r')'
    r'(?P<kind>package\s+object|class|trait|object|enum|type|def|val|var|given)\s+(?P<name>' + IDENT + r')?'
)
CASES = re.compile(r'^\s*case\s+([A-Z]\w*(?:\s*,\s*[A-Z]\w*)*)\s*(?:[(\[:=,]|extends|$)')
PACKAGE = re.compile(r'^\s*package\s+(' + PATH + r')\s*(\{|:)?\s*$')
MIDLINE = re.compile(r'[{;]\s*(import\s+[^;\n}]*(?:\{[^}\n]*\}[^;\n}]*)?)')
USED = re.compile(r'\b[A-Z][A-Za-z0-9_$]*')
CLASSLIKE = {'class', 'trait', 'object', 'enum', 'package object'}


def strip(text):
    """The text with comments (block comments nest) and the inside of strings blanked; every new line stays."""
    out, pos = [], 0
    while True:
        m = LEXEME.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        tok = m.group()
        if tok == '/*':
            depth, i, a, b = 1, m.end(), -2, -2  # a, b: the next `/*` and `*/` (searched again only once passed)
            while depth and i < len(text):
                if a != -1 and a < i:
                    a = text.find('/*', i)
                if b < i:
                    b = text.find('*/', i)
                if b < 0:
                    i = len(text)
                    break
                if 0 <= a < b:
                    depth, i = depth + 1, a + 2
                else:
                    depth, i = depth - 1, b + 2
            body = text[m.start() : i]
            out.append(re.sub(r'[^\n]', ' ', body))
            pos = i
            continue
        if tok == '"""':
            end = text.find('"""', m.end())
            end = len(text) if end < 0 else end + 3
            while end < len(text) and text[end] == '"':  # `""""` closes after the extra quotes
                end += 1
            out.append(re.sub(r'[^\n]', ' ', text[m.start() : end]))
            pos = end
            continue
        out.append(re.sub(r'[^\n]', ' ', tok) if not tok.startswith('//') else ' ' * len(tok))
        pos = m.end()
    return ''.join(out)


def name_of(ident):
    return ident.strip('`') if ident else ident


def dotted(path):
    return '.'.join(name_of(x.strip()) for x in re.split(r'\s*\.\s*', path.strip()))


def split_top(text, sep=','):
    """`text` cut at `sep` where no braces or brackets are open."""
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in '{[(':
            depth += 1
        elif ch in '}])':
            depth -= 1
        if ch == sep and depth <= 0:
            parts.append(''.join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append(''.join(cur))
    return [p.strip() for p in parts if p.strip()]


def imports_of(stmt, line, scope):
    """The raw imports one `import ...` statement makes, one for each name, wildcard or given."""
    out = []
    body = re.sub(r'^import ', '', ' '.join(stmt.split()))  # whitespace runs become one space
    for chunk in split_top(body):
        sel = None
        m = re.match(r'^(' + PATH + r')\s*\.\s*\{(.*)\}\s*$', chunk, re.S)
        if m:
            prefix, sel = dotted(m.group(1)), split_top(m.group(2))
        else:
            chunk = re.sub(r'\s+(?:as|=>)\s+[\w$`]+\s*$', '', chunk)  # `a.B as C`, `a.B => C`: the name is B
            m = re.match(r'^(' + PATH + r')\s*$', chunk)
            if not m:
                continue
            path = dotted(m.group(1))
            if path.startswith('$'):  # Ammonite `import $ivy.`...``: a library or a script, named whole
                out.append({'mod': path, 'level': 0, 'names': [], 'line': line, 'sc': scope})
                continue
            prefix, _, last = path.rpartition('.')
            sel = [last] if prefix else []
            if not prefix:
                prefix, sel = path, ['_']  # `import a`: the name `a` itself
        if prefix.startswith('_root_.'):
            prefix = prefix[7:]
        have = set()
        for s in sel:
            s = s.strip()
            if re.search(r'(?:=>|\bas)\s*_\s*$', s):  # `x => _`: hidden
                continue
            s = re.sub(r'\s*(?:=>|\bas\b)\s*.*$', '', s).strip()
            if s in ('_', '*', 'given') or s.startswith('given '):
                if 'wild' not in have:
                    have.add('wild')
                    out.append({'mod': prefix, 'level': 0, 'names': [], 'line': line, 'wild': True, 'sc': scope})
            elif re.match(r'^' + IDENT + r'$', s):
                mod = prefix + '.' + name_of(s) if prefix else name_of(s)
                out.append({'mod': mod, 'level': 0, 'names': [], 'line': line, 'sc': scope})
    return out


def indent_of(line):
    return len(line) - len(line.lstrip(' \t'))


GIVEN = re.compile(
    r'^\s*(?:@[\w.]+\s+)*(?:(?:inline|private|protected|final|override)\s+)*given\s+(' + IDENT + r')(?:\[[^\]]*\])?'
    r'(?:\([^)]*\))*\s*:'
)  # a named given; `given Ordering[X] with` has no name to declare


class Scan:
    """One pass over the stripped lines, keeping the stack of what is open (a package, a class, a block, a body)."""

    def __init__(self, script):
        self.script = script  # a worksheet or an sbt file: its own names are not the project's to import
        self.syms, self.raw, self.decl, self.uses = [], [], [], set()
        self.chain, self.vis, self.stack = [], [], []
        self.pending, self.waited, self.parens, self.cont = None, 0, 0, False

    def package(self):
        return self.chain[-1] if self.chain else ''

    def cur_pkg(self):
        pk = self.package()
        for s in self.stack:
            if s[0] in ('package', 'package object'):
                pk = pk + '.' + s[1] if pk else s[1]
        return pk

    def qual(self):
        return [s[1] for s in self.stack if s[0] in CLASSLIKE and s[0] != 'package object']

    def see(self, pk):
        if pk and pk not in self.vis:
            self.vis.append(pk)

    def declare(self, pkg, name):
        if len(self.decl) < MAX_DECL and not self.script:
            self.decl.append([pkg, name])

    def header(self, ln, line):
        """The declaration this line starts: [kind, name, brace?, indent, ''] when it opens a scope, else None."""
        m = DECL.match(ln)
        g = GIVEN.match(ln)
        if g:
            kind, name, mods = 'given', name_of(g.group(1)), ln[: g.start(1)]
        elif m and m.group('kind') != 'given' and m.group('name'):
            kind, name, mods = m.group('kind'), name_of(m.group('name')), m.group('mods')
        else:
            anon = re.match(r'^\s*(?:(?:inline|private|protected|final)\s+)*given\b', ln)
            if anon and re.search(r'(?:\bwith|:)\s*$', ln):  # an unnamed given with a body: what it holds is local
                return ['given', '', False, indent_of(ln), ''], True
            return None, False
        ind = indent_of(ln)
        if kind == 'package object':
            self.see(self.cur_pkg() + '.' + name if self.cur_pkg() else name)
            self.declare(self.cur_pkg(), name)
            return ['package object', name, False, ind, ''], True
        top = not self.stack or self.stack[-1][0] in CLASSLIKE or self.stack[-1][0] in ('package', 'package object')
        if top:
            private = re.search(r'\bprivate\b(?!\[)', mods) is not None
            q = self.qual()
            if not private and len(self.syms) < MAX_SYMBOLS:
                self.syms.append({'name': '.'.join(q + [name]), 'kind': kind, 'line': line})
            if not q:  # a top-level private class is seen by its own package: a name to follow there
                self.declare(self.cur_pkg(), name)
        if kind in CLASSLIKE:
            return [kind, name, False, ind, ''], True
        if kind == 'given' and re.search(r'\bwith\s*$', ln):
            return ['given', '', False, ind, ''], True
        if kind == 'def' and ln.rstrip().endswith('='):  # a braceless body: what it holds is local
            return ['def', '', False, ind, ''], True
        return None, True

    def run(self, lines):
        i = 0
        while i < len(lines):
            ln = lines[i]
            i += 1
            code = ln.strip()
            if not code:
                continue
            ind = indent_of(ln)
            while (
                self.stack
                and not self.stack[-1][2]
                and ind <= self.stack[-1][3]
                and not code.startswith(('}', ')', 'end '))
            ):
                self.stack.pop()
            if re.match(r'^import\b', code):
                stmt, n = ln, 0
                while (
                    (stmt.count('{') > stmt.count('}') or re.search(r'\bimport\s*$|,\s*$', stmt))
                    and i < len(lines)
                    and n < MAX_JOIN
                ):
                    stmt += ' ' + lines[i].strip()
                    i += 1
                    n += 1
                stmt = re.sub(r'\.\s*\*', '._', stmt)
                for r in imports_of(stmt, i - n, self.cur_pkg()):
                    if len(self.raw) < MAX_RAW:
                        self.raw.append(r)
                continue
            for m in MIDLINE.finditer(ln):  # an import after other code on the line: `{ import a.B; ... }`
                self.raw += imports_of(m.group(1), i, self.cur_pkg())[: MAX_RAW - len(self.raw)]
            for u in USED.findall(ln):
                if len(self.uses) < MAX_USES:
                    self.uses.add(u)
            opened = None
            pm = PACKAGE.match(ln) if not code.startswith('package object') else None
            if pm:
                name = dotted(pm.group(1))
                if pm.group(2) is None and not self.stack:  # `package a.b`: a later clause is inside this one
                    self.chain.append(self.chain[-1] + '.' + name if self.chain else name)
                    self.see(self.chain[-1])
                    continue
                opened = ['package', name, False, ind, '']
            elif self.parens <= 0:
                opened, _ = self.header(ln, i)
                if opened is None:
                    cm = CASES.match(ln) if self.stack and self.stack[-1][0] == 'enum' else None
                    for c in re.split(r'\s*,\s*', cm.group(1)) if cm else ():
                        if len(self.syms) < MAX_SYMBOLS:
                            self.syms.append({'name': '.'.join(self.qual() + [c]), 'kind': 'case', 'line': i})
            if opened and opened[0] == 'package':
                self.see(self.cur_pkg() + '.' + opened[1] if self.cur_pkg() else opened[1])
            self.parens = max(0, self.parens + ln.count('(') - ln.count(')'))
            self.braces(ln, code, opened, ind)
        return {
            'pkg': self.package() or (self.vis[0] if self.vis else ''),
            'vis': self.vis,
            'decl': self.decl,
            'uses': sorted(self.uses),
            'symbols': self.syms,
            'raw': self.raw,
            'how': 'rules',
        }

    def braces(self, ln, code, opened, ind):
        """Open and close the scopes this line's braces make; a header with no brace waits for one."""
        if opened:
            self.pending = None
        elif self.pending and (
            self.waited > 8 or not (self.cont or code.startswith(('{', 'extends', 'with', '(', ')')))
        ):
            self.pending = None  # a header with no body: the brace that follows is not its own
        self.waited += 1
        for ch in ln:
            if ch == '{':
                if opened is None and self.pending:
                    opened, self.pending = self.pending, None
                if opened:
                    opened[2] = True
                    self.stack.append(opened)
                    opened = None
                else:
                    self.stack.append(['block', '', True, ind, ''])
            elif ch == '}':
                while self.stack and not self.stack[-1][2]:
                    self.stack.pop()
                if self.stack:
                    self.stack.pop()
        if opened:
            if code.rstrip().endswith(':') or opened[0] in ('def', 'given'):
                self.stack.append(opened)  # a braceless body, closed by the indentation
            elif opened[0] in CLASSLIKE or opened[0] == 'package':
                self.pending, self.waited = opened, 0
        if self.pending:
            self.cont = code.endswith((',', '(', 'extends', 'with')) or self.parens > 0


def scan_text(data, script=False):
    text = strip(data.decode('utf-8-sig', 'replace'))
    return Scan(script).run([x[:MAX_LINE] for x in text.split('\n')])


READERS['Scala'] = lambda data: scan_text(data)
READERS['Scala worksheet'] = READERS['sbt'] = lambda data: scan_text(data, True)
