"""The Windows run: the test files named in `tests/windows_files.txt`, each in a process of its own, with what each
printed and a count of what was skipped (a skip for a Windows reason carries a `posix only:` mark, so it is seen here).
`python tests/windows.py` (what the `windows` job of `.github/workflows/ci.yml` runs), or name modules to run only them.
It also prints where Git for Windows keeps its `sh.exe`, which the kit's shell lookup depends on. Standard library
only, nothing newer than Python 3.9. A file is added to the list when it is portable; the list is not a promise that
every test of the kit runs on Windows."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent
LIST = TESTS / 'windows_files.txt'


def names(text):
    """The modules a list names: one on each line, a `#` begins a comment."""
    return [x.split('#')[0].strip() for x in text.splitlines() if x.split('#')[0].strip()]


def tally(out):
    """(tests run, failures plus errors, skipped) from what `unittest` printed last."""

    def number(key):
        found = re.search(key + r'=(\d+)', out)
        return int(found.group(1)) if found else 0

    ran = re.search(r'Ran (\d+) test', out)
    return int(ran.group(1)) if ran else 0, number('failures') + number('errors'), number('skipped')


def main(argv):
    git = shutil.which('git')
    print(
        'git: %s; exec path: %s'
        % (git, subprocess.run(['git', '--exec-path'], capture_output=True, text=True).stdout.strip())
    )
    sys.path.insert(0, str(TESTS.parent / 'scripts'))
    from hostos import shell

    print('shell the kit would use: %s' % shell.program())
    modules = argv or names(LIST.read_text(encoding='utf-8'))
    failed, total, skipped = [], 0, 0
    for name in modules:
        done = subprocess.run([sys.executable, '-m', 'unittest', name], cwd=TESTS, capture_output=True, text=True)
        ran, bad, skip = tally(done.stderr + done.stdout)
        total, skipped = total + ran, skipped + skip
        print('%-60s %s (%d tests, %d skipped)' % (name, 'ok' if done.returncode == 0 else 'FAILED', ran, skip))
        if done.returncode != 0:
            failed.append(name)
            print(done.stderr[-3000:] + done.stdout[-1000:])
    print(
        '%d file(s), %d test(s), %d skipped by a mark, %d file(s) failed' % (len(modules), total, skipped, len(failed))
    )
    for name in failed:
        print('FAILED: ' + name)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
