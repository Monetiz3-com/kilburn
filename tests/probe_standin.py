"""A stand-in for an operator's grade wrapper, for the tests of the mount probe: a shell script that prints a canned
report (its `report` file, beside it) with the probe's token and the probe's own work folder put in, and counts its
calls in `calls`. It is keyed on files only the test writes, never on the probe's text."""

import json
import os
import stat
import tempfile
from pathlib import Path

SCRIPT = """#!/bin/sh
d=$(dirname "$0")
echo call >> "$d/calls"
for last; do :; done
tok=$(printf '%s' "$last" | sed -n 's/.*echo "nonce \\([0-9a-f]*\\)".*/\\1/p')
work=$(basename "$2")
sed -e "s/@TOKEN@/$tok/" -e "s/@WORK@/$work/" "$d/report"
"""

NARROW = """status Uid:\t1000\t1000\t1000\t1000
status NoNewPrivs:\t1
status Seccomp:\t2
status CapEff:\t0000000000000000
mountinfo 1 0 0:1 / / rw - overlay overlay rw
mountinfo 2 1 0:2 / /proc rw - proc proc rw
mountinfo 3 1 0:3 / /dev rw - tmpfs tmpfs rw
mountinfo 4 1 8:1 /var/lib/containers/hosts /etc/hosts rw - ext4 /dev/sda1 rw
mountinfo 5 1 8:1 /tmp/@WORK@ /work rw - ext4 /dev/sda1 rw
attr
nonce @TOKEN@
"""


def make(report=NARROW, extra=''):
    """(the wrapper's JSON text, the folder that holds it): `extra` words go after the work folder in its argv."""
    folder = Path(tempfile.mkdtemp(prefix='standin-'))
    script = folder / 'wrap.sh'
    script.write_text(SCRIPT)
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    (folder / 'report').write_text(report)
    wrapper = [str(script), '--work', '{work}'] + ([extra] if extra else [])
    return json.dumps(wrapper), folder


def calls(folder):
    path = Path(folder) / 'calls'
    return len(path.read_text().split()) if path.exists() else 0


def with_lines(base, **changes):
    """`base` with each line starting `key` replaced by `value` (or taken out when it is None)."""
    out = []
    for line in base.splitlines():
        head = next((k for k in changes if line.startswith(k)), None)
        if head is None:
            out.append(line)
        elif changes[head] is not None:
            out.append(changes[head])
    return '\n'.join(out) + '\n'


__all__ = ['NARROW', 'calls', 'make', 'os', 'with_lines']
