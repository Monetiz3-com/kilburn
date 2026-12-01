"""Which tests exercise which files, two ways and each entry says which: `import` (a test file imports it, or imports
a file that only passes names on) and `name` (`test_x.py`, `x_test.go`, `x.spec.ts`, `XTest.java` beside or mirroring
`x`). A test file is one the kit already calls one (`evidence.TEST_FILE`: one name for one thing)."""

import os
import re

from readers.langs import classify

STRIP = re.compile(r'^test_|^Test(?=[A-Z])|_tests?$|_spec$|(?<=[a-z])(?:Tests?|Specs?|Suite|IT)$')
TEST_DIRS = {'test', 'tests', 'spec', '__tests__'}


def stem(path):
    base = (
        os.path.basename(path).split('.')[0]
        if re.search(r'\.(?:test|spec)\.', path)
        else os.path.splitext(os.path.basename(path))[0]
    )
    while True:
        new = STRIP.sub('', base)
        if new == base or not new:
            return base.lower()
        base = new


FAMILY = {
    'TypeScript': 'JavaScript',
    'Vue': 'JavaScript',
    'Svelte': 'JavaScript',
    'C++': 'C',
}  # one language, many names


def language(path):
    lang = classify(path)[0]
    return FAMILY.get(lang, lang)


def placed(test, other):
    """The test is beside the file, or its own folders (test folders left out) are the whole of the file's folders from
    the root down (`core/tests` for `core/pkg`) or the whole of its last ones (`tests/shop/api` for `src/shop/api`): one
    folder in common is no mirror (`dashboards/importers` is not `annotation_layer/importers`)."""
    a = [x for x in os.path.dirname(test).split('/') if x and x not in TEST_DIRS]
    b = os.path.dirname(other).split('/')
    return os.path.dirname(test) == os.path.dirname(other) or bool(a) and (b[: len(a)] == a or b[-len(a) :] == a)


def cover(files, edges, passes, tests):
    """({file: [(test, by)]}, {files that only a name could pair}) for `files` (every code file path, tests included);
    `edges` is {file: [imported files]}. A name pairs a test with a file of the same language that is beside it or
    sits where its folders say; a name alone (the same base name elsewhere) is not a pairing: the file is returned as
    one the map cannot tell about."""
    code = [p for p in files if p not in tests]
    by_stem = {}
    for p in code:
        by_stem.setdefault(stem(p), []).append(p)
    out, maybe = {}, set()
    for t in sorted(tests & set(files)):
        hit = set()
        for dst in edges.get(t, ()):
            for target in [dst] + (list(edges.get(dst, ())) if dst in passes else []):
                if target not in tests and target != t:
                    hit.add(target)
        for p in sorted(hit):
            out.setdefault(p, []).append((t, 'import'))
        named = [p for p in by_stem.get(stem(t), []) if language(p) == language(t)]
        for p in named:
            if p in hit:
                continue
            if placed(t, p):
                out.setdefault(p, []).append((t, 'name'))
            else:
                maybe.add(p)
    return out, maybe - set(out)
