"""Reading a test or a stub of a JVM language: text in, facts out, no verdict. Which code a task's paths hold, and, of a
file, its names as a compiler reads them (comments blanked, escapes decoded, backticks and `_root_.` gone, no blank
round a dot), its imports with their selectors, its package as the chained clauses make it, and its lines. What
the facts mean for a gate (refuse or not) is decided in `sfk.gateprofile`; the patterns are the profile's
(`profiles/*.json`)."""

import posixpath
import re


def judged(profile, paths):
    """[(dotted name, is it one class)] of the code under `paths` that the profile's source roots hold:
    `src/main/scala/a/B.scala` is ('a.B', True), `src/main/scala/a/**` ('a', False). A path under no root has none."""
    out = []
    for g in paths:
        head = re.split(r'[*?\[]', g, maxsplit=1)[0].lstrip('./')
        whole = head == g and bool(posixpath.splitext(g)[1])
        for root in profile.get('source_roots', []):
            at = ('/' + head).find('/' + root)
            if at >= 0:
                rest = ('/' + head)[at + 1 + len(root) :]
                rest = posixpath.splitext(rest)[0] if whole else rest.rsplit('/', 1)[0] if '/' in rest else ''
                out.append((rest.replace('/', '.'), whole)) if rest else None
    return out


def plain(text):
    """`text` as a compiler reads names in it: comments blanked (their line breaks kept, so the lines are the file's),
    \\uXXXX decoded, backticks and `_root_.` gone, no blank round a dot.
    Strings stay: a path or a name in one is read."""
    text = re.sub(r'\\u+([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), text)
    text = re.sub(
        r'"(?:\\.?|[^"\\\n])*(?:"|(?=\n)|\Z)|//[^\n]*|/\*.*?(?:\*/|\Z)',
        lambda m: m.group(0) if m.group(0)[0] == '"' else '\n' * m.group(0).count('\n') + ' ',
        text,
        flags=re.S,
    )
    return re.sub(r'(?<![ \t])[ \t]+(?=\.)|(?<=\.)[ \t]+', '', text.replace('`', '')).replace('_root_.', '')


def facts(text, profile):
    """{'lines': the file's lines as `plain` reads them, 'imports': [(line number, the dotted names one import names:
    each selector with its package, or the package of a wildcard)], 'package': (the package as the clauses chain it,
    the line of the first clause)}. The import and package forms are the profile's (`imports`, `package`)."""
    text = plain(text)
    at = lambda pos: text.count('\n', 0, pos) + 1  # noqa: E731  (the line of a place in the text)
    imports = []
    for m in (m for form in profile['imports'] for m in re.finditer(form, text, re.M)):
        rest = m.group('rest') or ''
        picked = [x.split('=>')[0].strip() for x in rest.strip('{}').split(',')] if rest[:1] == '{' else []
        got = [m.group('name') + '.' + x for x in picked if x not in ('_', '*')] or [m.group('name')]
        imports.append((at(m.start()), got))
    clauses = list(re.finditer(profile['package'], text, re.M))  # chained clauses (`package a` `package b`) are a.b
    here = '.'.join(m.group(1) for m in clauses)
    return {'lines': text.splitlines(), 'imports': imports, 'package': (here, at(clauses[0].start()) if clauses else 1)}
