"""Is a name a spec cites a name in the file? The code map's record answers first; the words of the file answer only
where the map has no answer, and the output says so (`BY_WORDS`)."""

import ast
import re

BY_WORDS = 'was found by the words of the file, not by the code map'
BY_BASES = 'cannot be told: its class inherits from a class that is not in this file'
SAID = {'words': BY_WORDS, 'bases': BY_BASES}  # what the page says when the map did not answer, by `how`
MOST = 2_000_000  # a file longer than this is not read: nothing is refused on what was not looked at


def spelled(sym, path):
    """`name()` is `name`; `billing.post_entry` in `billing.py` and `pkg.m.CONST` in `pkg/m.py` are `post_entry` and
    `CONST`: a leading word that is the file's own module or a folder of its path is dropped, as a reader writes it."""
    sym = re.sub(r'\(\s*\)$', '', sym.strip())
    parts = path.rsplit('.', 1)[0].split('/')
    words = [w for w in sym.split('.') if w]
    while len(words) > 1 and words[0] in parts:
        words = words[1:]
    return '.'.join(words)


def parsed(text):
    """The syntax tree of a Python text, or None when it does not parse."""
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None


def bound(tree):
    """The names a Python tree binds, file-wide: every def, class, function argument, assignment target (tuple, for,
    with, walrus, annotation-only, attribute), import alias, `except ... as` and `global`/`nonlocal`. A name in a
    comment or a string is bound by nothing."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store):
            out.add(n.attr)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, ast.alias):
            out |= {n.asname, n.name, *n.name.split('.')} - {None}
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            out |= set(n.names)
    return out


def members(tree, cls):
    """The names of class `cls`: what its body binds (defs, assignments, annotated fields, nested classes), `self.x` and
    `cls.x` stored in its methods, and `Name.x = ...` stored anywhere in the file. Not its arguments, not its bases'."""
    out, stack = set(), list(cls.body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)  # what is inside it is its own, not the class's
        else:
            stack += list(ast.iter_child_nodes(n))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                out.add(n.id)
    inside = set(ast.walk(cls))
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name):
            if n.value.id == cls.name or (n.value.id in ('self', 'cls') and n in inside):
                out.add(n.attr)
    return out


def in_class(tree, words):
    """`found`, `absent`, `bases` or None for a dotted name whose first word is a class of the file: the rest are looked
    up in that class, one class deeper for each class named on the way, and in the classes of this file it inherits
    from. `bases` is "cannot tell": a base that is not a class defined in this file (an import, an attribute, a call)
    may hold the name. None: no such class, so the whole file answers."""
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    if words[0] not in classes:
        return None

    def held(cls, seen=()):
        """(the names the class and its in-file bases hold, whether a base outside this file may hold more)"""
        names = members(tree, cls)
        open_ = any(k.arg in (None, 'metaclass') for k in cls.keywords)  # a metaclass may add members: an outside base
        for b in cls.bases:
            base = classes.get(b.id) if isinstance(b, ast.Name) else None
            if base is not None and base.name not in seen + (cls.name,):
                got, more = held(base, seen + (cls.name,))
                names, open_ = names | got, open_ or more
            elif not (isinstance(b, ast.Name) and b.id == 'object'):
                open_ = True
        return names, open_

    def inside(cls, rest):
        names, open_ = held(cls)
        if rest[0] not in names:
            return 'bases' if open_ else 'absent'
        nested = [n for n in cls.body if isinstance(n, ast.ClassDef) and n.name == rest[0]]
        return 'found' if len(rest) == 1 or not nested else max((inside(c, rest[1:]) for c in nested), key=RANK.get)

    return max(
        (inside(c, words[1:]) for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and c.name == words[0]),
        key=RANK.get,
    )


RANK = {'absent': 0, 'bases': 1, 'found': 2}  # when a class is defined twice, the best answer of the two stands


def resolve(rec, show, sym, path=''):
    """(answer, how) for `sym` in the file whose map record is `rec`: answer is `found`, `absent` or `unread` (the file
    could not be read); how is `map` or `words`. `show(path)` returns a file's text or None and is called only when the
    record does not hold the name. The record holds top-level classes and functions; a Python file's text is then parsed
    for what it binds (a method, a constant, an import, a private name); any other language, or a Python text that does
    not parse, is read for the whole word, and the answer is `words`."""
    sym = spelled(sym, path)
    words = [w for w in sym.split('.') if w]
    held = {y.get('name') for y in rec.get('symbols') or []}
    if words and all(w in held for w in words) and (len(words) == 1 or rec.get('lang') != 'Python'):
        return 'found', 'map'  # a dotted Python name is looked up in its class below: `Foo.helper` is not a function
    text = show(rec.get('copy_of') or path)
    if text is None or len(text) > MOST:
        return 'unread', 'words'
    tree = parsed(text) if rec.get('lang') == 'Python' and rec.get('how') == 'parser' else None
    if tree is not None:  # the text parses: a name that nothing binds is absent, however often a comment says it
        inner = in_class(tree, words) if len(words) > 1 else None  # `Foo.b` is looked for in `class Foo`
        if inner == 'bases':
            return 'found', 'bases'  # never absent: a base from another file may hold it
        if inner is None:
            names = bound(tree)
            inner = 'found' if all(w in names for w in words) else 'absent'
        return inner, 'map'
    return ('found' if all(re.search(r'(?<!\w)%s(?!\w)' % re.escape(w), text) for w in words) else 'absent'), 'words'
