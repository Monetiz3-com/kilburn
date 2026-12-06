#!/usr/bin/env python3
"""The guard's launcher, the command a model tool's hook runs (`python -I guarded.py PRETOOL`): it runs the guard (the
file of its argument, else `pretool` beside it) with the same interpreter and the call on its stdin, and passes on only
the guard's own answer: exit 0 with the decision printed. An empty answer, a crash, a missing file or any other exit is
a refusal (exit 2), never a call nobody objected to. No shell is in the way, so it is the same on every system."""

import subprocess
import sys
from pathlib import Path

SAID = 'factory: the guard did not answer, so the call is refused\n'


def main(argv):
    guard = argv[1] if len(argv) > 1 else str(Path(__file__).resolve().with_name('pretool'))
    done = subprocess.run([sys.executable, '-I', guard], stdout=subprocess.PIPE, stdin=None)
    answer = done.stdout.decode('utf-8', 'replace').strip()
    if done.returncode == 0 and answer:
        sys.stdout.write(answer + '\n')
        sys.stdout.flush()
        return 0
    if done.returncode != 2:
        sys.stderr.write(SAID)
    return 2


if __name__ == '__main__':
    try:  # whatever goes wrong here, the call is refused: an exit that is not 2 would be taken as no objection
        code = main(sys.argv)
    except BaseException as e:  # noqa: BLE001
        sys.stderr.write('factory: the guard failed (%s): the call is refused\n' % type(e).__name__)
        code = 2
    sys.exit(code)
