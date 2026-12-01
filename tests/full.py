"""The full set, what a landing runs: `python3 tests/full.py`.

Two parts. First every test of every file, slow ones included, one fresh process per file on all the computer's cores,
with the closing checks of the fast set (`python3 tests/fast.py --all`: the same runner, with the same `--python` and
`-v`, `-f`), then the fast set three times more: with every temporary folder reached through a link (`--linked-tmp`,
as a Mac's /tmp and /var are), as a user that is not root (`--non-root`: what only root can do hides a fault, and the
kit's users are not root) and with every socket refused (`--no-sockets`: what a reviewer's sandbox does; a test that
needs a socket must say so with `needs_sockets`, and none may fail). A test that passes only in a process of its own
cannot be seen there, so the next part is the LEAK pass: all the files in ONE process, in three orders (by name, the
reverse, and a shuffle whose SEED is printed: `--seed N` runs the same one again). A test that passes alone (in the
first part) and fails in company is a leak: something an earlier test set and did not put back. It is named with the
file that ran just before it and the command that runs that pair again (`python3 tests/full.py --pair <file>,<file>`,
any number of files, in that order, every test of them, slow ones included). The slow tests are left out of the leak
pass unless `--leak-slow` is given (an order then takes as long as the whole set on one core); a leak that ends in a
slow test is looked for with `--pair`, or with `--leak-slow` once. An order is run whole, so each file meets every
other (a pair is seen in at least one of the two orders that put it the right way round); only when one order would
take more than `LIMIT` seconds is it split into halves, which is said, because two files in different halves never
meet.



Standard library only, and nothing newer than Python 3.9."""

import io
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fast

TESTS = fast.TESTS
OPTIONS = {
    '--all', '--only', '--serial', '--linked-tmp', '--non-root', '--no-sockets', '--python', '--module', '-v', '-f',
    '--seed', '--leak-slow', '--pair', '--company', '--with-slow', '--help', '-h',
}  # fmt: skip
LIMIT = 1500  # seconds one order may take in one process before it is split into halves


_CODE = Path(__file__).resolve().parent.parent / 'scripts'
KITS = tuple(sorted(p.name for p in _CODE.iterdir() if (p / '__init__.py').is_file()))  # the core and every package


def token(value):
    """What of a module's attribute says whether it was changed, or None when nothing does: a plain value as it is, a
    regular expression by its text, a function or class by its identity (a patch that was not put back is another
    object). A cache, a register or a handle (a lock, an open file) holds none of these and changes without anyone
    having left anything behind."""
    import re

    if isinstance(value, (str, int, float, bool, bytes, type(None))):
        return repr(value)[:200]
    if isinstance(value, re.Pattern):
        return 'regex:%s:%s' % (value.pattern, value.flags)
    if callable(value) and hasattr(value, '__qualname__'):
        return 'object:%d' % id(value)
    return None


def state(env=False):
    """{'module.attribute': token} for the attributes of every loaded module of the kit that have one, and for the
    regular expressions and functions held in a list, tuple or dict of such a module ('module.attribute[key]'): a
    setting kept in a one-item list, or a table of functions, is seen; what a cache or a register holds (strings,
    results, what a pass wrote) is not, and an entry that came or went is not a leak of a setting."""
    out = {}
    for name, mod in list(sys.modules.items()):
        if mod is not None and name.split('.')[0] in KITS and not name.startswith('_'):
            for attr, value in list(vars(mod).items()):
                if attr.startswith('__'):
                    continue
                if isinstance(value, (list, tuple, dict)):
                    for key, item in list(value.items() if isinstance(value, dict) else enumerate(value))[:200]:
                        if (t := token(item)) is not None and not isinstance(item, (str, int, float, bool, bytes)):
                            out['%s.%s[%r]' % (name, attr, key)] = t
                elif (t := token(value)) is not None:
                    out['%s.%s' % (name, attr)] = t
    if env:  # the process environment is a setting too (for a whole file: each test's is put back by tests/_paths.py)
        out.update(('env.' + k, v) for k, v in os.environ.items())
    return out


def moved(before, after):
    """The names of the settings that are not as they were: an attribute changed, an environment variable changed, set
    or removed (an attribute that came or went is no leak of a setting)."""
    came = {k for k in before.keys() ^ after.keys() if k.startswith('env.')}
    return sorted({k for k in before.keys() & after.keys() if before[k] != after[k]} | came)


def error_line(report):
    """The line that says what went wrong in a failure's report: its last non-empty line (`OSError: ...`), cut to a
    length that fits a line of the run's end."""
    lines = [x.strip() for x in str(report).splitlines() if x.strip()]
    return (lines[-1] if lines else 'no error text')[:300]


def run_in_company(names, slow=False):
    """In a fresh process: the tests that are not slow of the files `names` (all of them when `slow`), one file after
    the other in this one process. Prints one JSON line: the tests run, [test id, file, the file that ran before it] of
    each failure, and [test id, attribute] of each module-level setting a test left changed (`left`: the second way
    to see a leak, which needs no neighbour to fail)."""
    sys.path.insert(0, os.getcwd())  # the folder the files are in (the tests' own, or a planted one)
    failed, left, ran, before = [], [], 0, ''

    class Watch(unittest.TextTestResult):
        def startTest(self, test):
            self.was = state()
            super().startTest(test)

        def stopTest(self, test):
            super().stopTest(test)
            left.extend([test.id(), k] for k in moved(self.was, state()))

    for name in names:
        tests = [
            t for t in fast.flatten(unittest.defaultTestLoader.loadTestsFromName(name)) if slow or not fast.is_slow(t)
        ]
        was = state(True)
        result = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Watch).run(unittest.TestSuite(tests))
        left.extend(['%s (the file)' % name, k] for k in moved(was, state(True)))
        ran += result.testsRun
        failed += [[t.id(), name, before, error_line(why)] for t, why in result.failures + result.errors]
        before = name if tests else before
    print(json.dumps({'ran': ran, 'failed': failed, 'left': left}))
    return 0


def in_company(names, folder, scratch, label, slow=False):
    """`run_in_company` in a process of its own, with a temporary folder of its own; (label, the answer)."""
    r = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), '--company', ','.join(names)] + ['--with-slow'] * slow,
        capture_output=True,
        text=True,
        cwd=str(folder),
        env=dict(os.environ, TMPDIR=fast.own_tmp(scratch, label)),
    )
    lines = [x for x in r.stdout.splitlines() if x.startswith('{')]
    try:
        return label, json.loads(lines[-1])
    except (IndexError, ValueError):
        return label, {
            'ran': 0,
            'failed': [['%s did not run: %s' % (label, (r.stdout + r.stderr)[-300:]), label, '', 'it did not run']],
        }


def halves(names, took, cores):
    """`names` as one list, or as halves when the time they took in the first part, spread over `cores` cores for the
    two orders, would pass `LIMIT`."""
    if len(names) < 2 or sum(took.get(n, 1) for n in names) * 2 / max(cores, 1) <= LIMIT:
        return [names]
    middle = len(names) // 2
    return [names[:middle], names[middle:]]


def orders(names, seed):
    """[(label, ordered names)] of the three orders the leak pass runs: by name, the reverse, and the shuffle of `seed`
    (the same seed, the same order: it is printed so a failure in it can be run again)."""
    mixed = list(names)
    random.Random(seed).shuffle(mixed)
    return [('forward', list(names)), ('reverse', list(names)[::-1]), ('shuffle-%s' % seed, mixed)]


def leak_pass(names, alone_failed, took, folder=TESTS, cores=None, seed=0, slow=False):
    """([sentence] for each test that failed in company and did not fail alone, how many tests ran in all). A sentence
    names the order, the file that ran just before the test and the command that runs that pair again. `alone_failed`
    is the set of test ids that failed in a process of their own; `took` the seconds each file took (it decides
    whether an order is split, which is said: files in different halves never meet); `slow` keeps the slow tests in."""
    cores = cores or os.cpu_count() or 1
    scratch = tempfile.mkdtemp(prefix='leak-tmp-')
    os.chmod(scratch, 0o755)  # as the fast set's: a test that runs a command as another user walks through it
    jobs, notes = [], []
    for order, ordered in orders(names, seed):
        parts = halves(ordered, took, cores)
        notes += ['note: %s order split into %d halves: files in different halves never meet' % (order, len(parts))] * (
            len(parts) > 1
        )
        for i, part in enumerate(parts):
            jobs.append((part, '%s/%d' % (order, i)))
    try:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            got = list(pool.map(lambda j: in_company(j[0], folder, scratch, j[1], slow), jobs))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    out, ran = list(notes), 0
    for label, answer in got:
        ran += answer['ran']
        out += [
            '%s leaves %s changed after it ran (a test that sets a module'
            "'s setting puts it back; run it again: python3 tests/full.py --pair %s)"
            % (t, attr, t.split('.')[0].split(' ')[0])
            for t, attr in answer.get('left', [])
        ]
        for test, name, before, error in answer['failed']:
            if test not in alone_failed:
                after = 'after %s' % before if before else 'first in its process'
                again = ' (run it again: python3 tests/full.py --pair %s,%s)' % (before, name) if before else ''
                out.append(
                    '%s fails in company (%s order, %s) and passes alone%s: %s'
                    % (test, label.split('/')[0], after, again, error)
                )
    return sorted(set(out)), ran


def pair(names, folder=TESTS):
    """The tests of the files `names`, every one of them (slow ones too), in that order in one process: the answer to
    a leak sentence's "run it again", and a way to look for a culprit by hand (name more files before the last)."""
    names = [
        Path(n).name[:-3] if n.endswith('.py') else n for n in names
    ]  # `test_budget.py` and `tests/test_budget.py` too
    gone = [n for n in names if not (Path(folder) / (n + '.py')).is_file()]
    if gone:
        print('not a test file: %s (a file of the tests, such as test_budget or test_budget.py)' % ', '.join(gone))
        return 2
    r = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), '--company', ','.join(names), '--with-slow'],
        capture_output=True,
        text=True,
        cwd=str(folder),
    )
    lines = [x for x in r.stdout.splitlines() if x.startswith('{')]
    got = (
        json.loads(lines[-1])
        if lines
        else {'ran': 0, 'failed': [['did not run: ' + (r.stdout + r.stderr)[-300:], '', '', 'it did not run']]}
    )
    print('pair %s: %d tests run, %d fail' % (' then '.join(names), got['ran'], len(got['failed'])))
    if not got['ran'] and not got['failed']:  # a file of helpers: nothing was run, which is not a pass
        print('no test in %s' % ' or '.join(names))
        return 2
    for test, _file, before, error in got['failed']:
        print('  FAIL: %s (after %s): %s' % (test, before or 'nothing', error))
    return 1 if got['failed'] else 0


def main(argv):
    if '--help' in argv or '-h' in argv:  # the usage, and nothing is run (the whole set takes an hour)
        print(__doc__.strip())
        return 0
    odd = [a for a in argv if a.startswith('-') and a not in OPTIONS]
    if odd:  # a typo starts nothing: the whole set takes an hour
        print('unknown option %s (`python3 tests/full.py --help` says what there is)' % ' '.join(odd))
        return 2
    if '--python' in argv:
        return fast.under_python(argv, 'full.py')
    if '--company' in argv:
        return run_in_company(argv[argv.index('--company') + 1].split(','), '--with-slow' in argv)
    if '--pair' in argv:
        return pair(argv[argv.index('--pair') + 1].split(','))
    flags = ('--seed', '--leak-slow')
    seed = argv[argv.index('--seed') + 1] if '--seed' in argv else str(int(time.time()) % 100000)
    rest = [a for i, a in enumerate(argv) if a not in flags and (i == 0 or argv[i - 1] != '--seed')]
    began = time.monotonic()
    code = fast.main(['--all'] + [a for a in rest if a != '--all'])
    ran, took = fast.LAST.get('ran', 0), fast.LAST.get('took', {})
    alone = {i for i, _ in fast.LAST.get('failed', [])}
    print("the fast set again with every temporary folder reached through a link (a Mac's /tmp and /var are links):")
    code = fast.main(['--linked-tmp'] + [a for a in rest if a != '--all']) or code
    print("the fast set once more as a user that is not root (the kit's users are not root):")
    code = fast.main(['--non-root'] + [a for a in rest if a != '--all']) or code
    print(
        'the fast set once more with every socket refused (a reviewer in a sandbox that forbids them): none may fail:'
    )
    code = fast.main(['--no-sockets'] + [a for a in rest if a != '--all']) or code
    names = sorted({fast.module_of(t) for t in fast.discovered() if '--leak-slow' in argv or not fast.is_slow(t)})
    leaks, in_one = leak_pass(names, alone, took, seed=seed, slow='--leak-slow' in argv)
    real = [x for x in leaks if not x.startswith('note: ')]
    print('leak pass: %d tests in three orders in one process each (shuffle seed %s: --seed %s)' % (in_one, seed, seed))
    for line in leaks:
        print(('  ' if line.startswith('note: ') else '  LEAK: ') + line)
    print(
        'the full set: %d tests in %.0f seconds, %s; leak pass: %s (Python %s)'
        % (
            ran,
            time.monotonic() - began,
            'ok' if not code else 'FAILED',
            'no test fails in company' if not real else '%d LEAKS' % len(real),
            '.'.join(str(x) for x in sys.version_info[:3]),
        )
    )
    return 1 if code or real else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
