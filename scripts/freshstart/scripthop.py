"""freshstart.scripthop: one step from a workflow or a package file to the scripts it runs by name, wherever they sit
(bounded), so a check that runs a script under `tools/` is seen to read what the script reads."""

import re
from pathlib import Path

from sfk.common import run as run_command

STEP = re.compile(r'(?<![\w/.-])(\.?/?[\w][\w./-]*\.(?:sh|bash|py|js|mjs|cjs|ts|rb))\b')
CALLERS, SCRIPTS, BYTES = 200, 40, 200_000  # callers read, scripts followed, bytes read of one caller


def followed(root):
    """The tracked scripts that the workflows and package files name in their text: at most `SCRIPTS`."""
    names = set(run_command(['git', '-C', str(root), 'ls-files', '-z']).stdout.split('\0'))
    callers = sorted(n for n in names if n.startswith('.github/workflows/') or n.endswith('package.json'))
    out = []
    for c in callers[:CALLERS]:
        try:
            with Path(root, c).open(errors='replace') as f:
                text = f.read(BYTES)
        except OSError:
            continue
        for m in STEP.finditer(text):
            rel = m.group(1).removeprefix('./')
            out += [x for x in (rel, str(Path(c).parent / rel)) if x in names and x not in out]
    return out[:SCRIPTS]
