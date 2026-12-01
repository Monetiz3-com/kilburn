"""One table of task-path cases for every glob matcher the kit has (the reader's `glob_match`, the core's):
(pattern, path, matches). A path with no wildcard names that file or everything under that folder; `*` and `?` stay
inside one name; `**` is any number of folders, and at the end of a pattern it needs at least one name under it."""

CASES = [
    ('src/a.py', 'src/a.py', True),
    ('src/a.py', 'src/a.pyx', False),
    ('src', 'src/a.py', True),
    ('src/', 'src/a.py', True),
    ('src', 'srcx/a.py', False),
    ('src', 'src', True),
    ('./src/a.py', 'src/a.py', True),
    ('src/*.py', 'src/a.py', True),
    ('src/*.py', 'src/a.pyc', False),
    ('src/*', 'src/a/b.py', False),
    ('src/*', 'src/a.py', True),
    ('src/?.py', 'src/a.py', True),
    ('src/?.py', 'src/ab.py', False),
    ('src/**', 'src/a.py', True),
    ('src/**', 'src/a/b/c.py', True),
    ('src/**', 'src', False),
    ('src/**', 'srcx/a.py', False),
    ('**/a.py', 'a.py', True),
    ('**/a.py', 'x/y/a.py', True),
    ('**/a.py', 'x/ba.py', False),
    ('a/**/b.py', 'a/b.py', True),
    ('a/**/b.py', 'a/x/y/b.py', True),
    ('a/**/b.py', 'ab/b.py', False),
    ('**/*.py', 'c.py', True),
    ('**/*.py', 'a/b/c.py', True),
    ('**/*.py', 'a/b/c.js', False),
    ('**', 'a/b', True),
    ('*', 'a/b', False),
    ('*', 'a', True),
    ('a/**/**/b', 'a/b', True),
    ('**/a' * 12 + '**/b', 'a/' * 38 + 'x.py', False),  # must answer at once: no backtracking
    ('**/a' * 30 + '*a*a*a*a*a*a*b', 'a/' * 38 + 'x.py', False),
]
