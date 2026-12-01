"""A stand-in for `pytest`, for the tests: the fixtures' judging commands call `pytest ...` and `python3 -m pytest ...`,
and a verdict never depends on whether pytest happens to be installed for the machine's python3. It runs the unittest-
style test files the fixtures write, and prints the lines the real tool prints (recorded in runner_outputs.py): `FAILED
<file>::<Class>::<test> - <why>` and `N failed, M passed in 0.01s`, `ERROR <file>` for a file that does not import,
`no tests ran in 0.00s`, `ERROR: file or directory not found: <path>`. Standard library only; run by the `pytest` and
`python3` stand-ins that tests/_paths.py puts first on the path."""

import os
import sys
import unittest
from pathlib import Path


def tests_of(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from tests_of(t)
        else:
            yield t


def collect(paths, root):
    """(tests, files that did not import), from the named files and folders."""
    loader, found = unittest.TestLoader(), []
    for p in paths:
        path = Path(p).resolve()
        files = sorted(path.rglob('test_*.py')) if path.is_dir() else [path]
        for f in files:
            name = '.'.join(f.relative_to(root).with_suffix('').parts)
            try:
                ts = list(tests_of(loader.loadTestsFromName(name)))
            except Exception:  # a file that does not even parse
                ts = [unittest.loader._FailedTest(name, ImportError(name))]
            found.append((f, ts))
    return found


def main(argv):
    root, args, i = Path.cwd(), [], 0
    while i < len(
        argv
    ):  # the options that take a value (the isolated judge's: -c, --rootdir, --confcutdir, -p) and what they say
        if argv[i] in ('-c', '--rootdir', '--confcutdir', '-p', '-o'):
            root = Path(argv[i + 1]).resolve() if argv[i] == '--rootdir' else root
            i += 2
        else:
            args.append(argv[i])
            i += 1
    argv = args
    sys.path.insert(0, str(root))
    options = [a for a in argv if a.startswith('-')]
    paths = [a for a in argv if not a.startswith('-')]
    if [o for o in options if o not in ('-q', '-x', '--collect-only', '--version')]:
        print('ERROR: usage: pytest [options] [file_or_dir] [file_or_dir] [...]')
        return 4
    if '--version' in options:
        print("pytest (the tests' stand-in)")
        return 0
    for p in paths or ['.']:
        if not os.path.exists(p):
            print('ERROR: file or directory not found: %s\n\nno tests ran in 0.00s' % p)
            return 4
    found = collect(paths or ['.'], root)
    bad = [f for f, ts in found if any(type(t).__name__ == '_FailedTest' for t in ts)]
    tests = [t for _, ts in found for t in ts if type(t).__name__ != '_FailedTest']

    def label(t):
        f = Path(sys.modules[type(t).__module__].__file__).resolve().relative_to(root)
        return '%s::%s::%s' % (f, type(t).__name__, t._testMethodName)

    if '--collect-only' in options:
        print(
            '\n'.join(label(t) for t in tests)
            + ('\n' if tests else '')
            + '%s collected in 0.00s'
            % ('%d test%s' % (len(tests), '' if len(tests) == 1 else 's') if tests else 'no tests')
        )
        return 0 if tests else 5
    if bad:
        print('\n'.join('ERROR %s' % f.relative_to(root) for f in bad))
        print('%d error%s in 0.09s' % (len(bad), '' if len(bad) == 1 else 's'))
        return 2
    if not tests:
        print('no tests ran in 0.00s')
        return 5
    result = unittest.TestResult()
    unittest.TestSuite(tests).run(result)
    failed = [t for t, _ in result.failures + result.errors]
    for t, why in result.failures + result.errors:
        print('FAILED %s - %s' % (label(t), why.strip().splitlines()[-1][:60]))
    passed = len(tests) - len(failed)
    print(
        '%s in 0.01s'
        % ', '.join(
            x for x in ('%d failed' % len(failed) if failed else '', '%d passed' % passed if passed else '') if x
        )
    )
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
