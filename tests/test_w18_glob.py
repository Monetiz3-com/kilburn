"""A path glob can never hang the hook, the merge job, the risk check or the code reader, and the core's matcher
and the code reader's own answer every case of one table the same."""

import contextlib
import signal
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap.query import glob_match
from test_hook import Ctx, edit

from sfk import flow, hook, mergejob
from sfk.common import glob_re

EVIL = '**/a' * 8 + '**/b'  # a regex made of this backtracks for seconds on a path like the one below
PATH = '/'.join(['a'] * 40)  # 79 characters, and no b at the end


@contextlib.contextmanager
def within(seconds=3):
    def late(*_):
        raise AssertionError('took longer than %d s: the matcher backtracks' % seconds)

    old = signal.signal(signal.SIGALRM, late)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


class NoGlobHangsAnEntryPoint(unittest.TestCase):
    def test_the_write_hook(self):
        c = Ctx(FACTORY_TASK_PATHS=EVIL)
        with within():
            self.assertEqual(hook.check(edit(PATH), c.ctx)['rule'], 'task-paths')

    def test_the_merge_jobs_scope(self):
        rules = {'forbidden': [EVIL], 'allowed': [EVIL], 'kind': 'behaviour', 'id': 'T1'}
        with within():
            self.assertEqual(len(mergejob.scope_problems([PATH], rules)), 1)

    def test_the_risk_paths_of_a_small_card(self):
        with within():
            self.assertTrue(
                flow.short_manifest(
                    'small',
                    [PATH],
                    [PATH],
                    [],
                    {'risk_paths': {EVIL: 'security'}},
                    ['docs/tasks/T/contract.md', 'docs/tasks/T/task.json'],
                    'T',
                )
            )

    def test_the_code_readers_own_matcher(self):
        with within():
            self.assertFalse(glob_match(EVIL, PATH.split('/')))


CASES = [  # (glob, path, matches)
    ('src/**', 'src/a.py', True),
    ('src/**', 'src/a/b/c.py', True),
    ('src/**', 'src', False),  # a file named exactly src is not under src
    ('src/**', 'other/src/a.py', False),
    ('src/*.py', 'src/a.py', True),
    ('src/*.py', 'src/a/b.py', False),
    ('**/test_*.py', 'test_a.py', True),
    ('**/test_*.py', 'a/b/test_a.py', True),
    ('a/**/b', 'a/b', True),
    ('a/**/b', 'a/x/y/b', True),
    ('a?c', 'abc', True),
    ('a?c', 'a/c', False),
    ('docs/', 'docs/x.md', True),
    ('./docs/', 'docs/x.md', True),
    ('Makefile', 'Makefile', True),
    ('Makefile', 'src/Makefile', False),
    ('*', 'a.txt', True),
    ('*', 'a/b.txt', False),
    ('**', 'a/b.txt', True),
    ('.github/**', '.github/workflows/ci.yml', True),
    ('**.sql', 'db/migrations/1.sql', True),  # a ** inside a name crosses folders, as it always did
    ('**auth**', 'src/auth/login.py', True),
    ('src**', 'src/a/b.py', True),
    ('a**b', 'ax/yb', True),
]


def reference(pattern):
    """The first meaning of a glob, as a regular expression: the matcher must never differ from it."""
    import re

    p = pattern.strip()
    p = p[2:] if p.startswith('./') else p
    p += '**' if p.endswith('/') else ''
    out, i = '', 0
    while i < len(p):
        if p.startswith('**/', i):
            out, i = out + '(?:.*/)?', i + 3
        elif p.startswith('**', i):
            out, i = out + '.*', i + 2
        else:
            out, i = out + {'*': '[^/]*', '?': '[^/]'}.get(p[i], re.escape(p[i])), i + 1
    return re.compile(out + r'\Z')


class OneMeaning(unittest.TestCase):
    def test_the_matcher_never_differs_from_the_regular_expression_it_replaced(self):
        import itertools

        pieces = ['a', 'b', '/', '*', '**', '**/', '?', '.sql']
        patterns = {''.join(c) for n in range(1, 5) for c in itertools.product(pieces, repeat=n)}
        paths = ['', 'a', 'b', 'a/b', 'a/a/b', 'ab', 'a.sql', 'a/b.sql', 'b/a/', 'aa/bb', 'a/b/a/b']
        for pat in sorted(patterns):
            for path in paths:
                self.assertEqual(bool(glob_re(pat).match(path)), bool(reference(pat).match(path)), (pat, path))

    def test_the_core_and_the_code_reader_answer_every_case_the_same(self):
        for glob, path, want in CASES:
            with self.subTest(glob=glob, path=path):
                self.assertEqual(bool(glob_re(glob).match(path)), want, 'core')
                self.assertEqual(glob_match(glob, path.split('/')), want, 'code reader')


if __name__ == '__main__':
    unittest.main()
