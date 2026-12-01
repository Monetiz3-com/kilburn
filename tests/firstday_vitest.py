"""A stand-in for `vitest run`, for the first-day walk: no node is needed. It finds each `*.test.ts` file, follows the
relative imports of each (and theirs), and fails when a file it reaches is missing or begins with the fault that
set-up plants ("planted fault"), as a real run of a test that imports the file would. It runs no test body."""

import re
import sys
from pathlib import Path

IMPORT = re.compile(r"""(?:import|export)[^'"]*from\s+['"](\.[^'"]+)['"]""")


def reach(path, seen):
    if path in seen:
        return
    seen.add(path)
    for rel in IMPORT.findall(path.read_text()):
        for suffix in ('', '.ts', '.tsx', '/index.ts'):
            target = Path(str(path.parent / rel) + suffix)
            if target.is_file():
                yield from reach(target, seen)
                break
        else:
            raise SystemExit('Error: Failed to resolve import "%s" from "%s"' % (rel, path))
    yield path


def main():
    tests = sorted(p for p in Path('.').rglob('*.test.ts') if 'node_modules' not in p.parts)
    if not tests:
        print('No test files found')
        return 1
    for test in tests:
        for path in reach(test, set()):
            if 'planted fault' in path.read_text()[:200]:
                print('FAIL %s\nError: planted fault' % test)
                return 1
    print('Test Files  %d passed (%d)' % (len(tests), len(tests)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
