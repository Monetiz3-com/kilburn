"""A stand-in model tool for the run-folder tests: writes what it can see (its environment and every file under the
folders it was pointed at) to the file named by DUMP, and answers ok."""

import json
import os
import sys

seen = {}
for var in ('HOME', 'CLAUDE_CONFIG_DIR', 'CODEX_HOME'):
    base = os.environ.get(var)
    if base:
        seen[var] = sorted(
            os.path.relpath(os.path.join(d, f), base) for d, _s, fs in os.walk(base, followlinks=True) for f in fs
        )
json.dump({'env': dict(os.environ), 'files': seen}, open(sys.argv[1], 'w'))
sys.stdin.read()
print('ok')
