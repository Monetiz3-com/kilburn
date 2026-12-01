"""The mount probe: what the operator's grade wrapper (FACTORY_GRADE_WRAPPER) gives a graded command, found by running
one small program through it and reading what the container says of itself. It shows what the wrapper did AT THE PROBE:
a wrapper script whose content changes after it, or one that behaves differently when it recognises a probe, passes;
the program is built per probe (a random folder as {work} and a random token it must echo) and runs exactly like a
graded command, so the wrapper cannot tell it by its first words, but it can still guess by its content, and the kit
says so. It sees the container's own mounts, user and confinement; it cannot see what a virtual machine under the
container tool (Docker Desktop on a Mac) shares with it, which stays the owner's to keep narrow.

Nothing here decides a grade: this module holds the program, the tables of what a container tool makes itself, the
reading of the probe's output and the words. The core runs the program and decides (`mergejob.wrapper_probe`, read by
`wrapper_refusal`, `wrapper_missing` and `wrapped`), keeps the answer in memory per wrapper text and per the bytes of
every file the wrapper names, and asks again after `WRAPPER_FRESH` seconds: never in a file a command could write."""

import hashlib
import re
from pathlib import Path

from sfk.words import say

KIT = str(Path(__file__).resolve().parent.parent.parent)  # the kit's own folder

PROGRAM = (
    'while IFS= read -r l; do case $l in Uid:*|CapEff:*|NoNewPrivs:*|Seccomp:*) echo "status $l";; esac; '
    'done < /proc/self/status\n'
    'while IFS= read -r l; do echo "mountinfo $l"; done < /proc/self/mountinfo\n'
    'a=; { read -r a < /proc/self/attr/current; } 2>/dev/null; echo "attr $a"\n'
    'echo "nonce %s"\n'
)
RUNTIME_FS = {  # file systems a container tool makes itself (mounted at /proc, /sys, /dev, the root and its own files)
    'proc', 'sysfs', 'tmpfs', 'devpts', 'mqueue', 'cgroup', 'cgroup2', 'overlay', 'shm', 'devtmpfs', 'fuse.lxcfs',
}  # fmt: skip
OWN_FILES = ('/etc/hosts', '/etc/hostname', '/etc/resolv.conf')  # the runtime binds these from its own folder
OWN_POINTS = (
    '/',
    '/proc',
    '/sys',
    '/dev',
    '/dev/pts',
    '/dev/shm',
    '/dev/mqueue',
)  # a runtime file system the tool itself puts here
RUNTIME_STORE = re.compile(r'/(?:overlay-containers|containers)/[0-9a-f]{12,64}/(?:userdata/)?[^/]+$')  # rootless
OWN_FOLDERS = ('/proc/', '/sys/')  # and masks or fills what is under these (at a folder boundary, never a prefix)
SECONDS = 60  # a wrapper that does not answer in this long is refused


def key(wrapper):
    """What the answer depends on: the wrapper's text and the bytes of every regular file its words name."""
    files = []
    for word in wrapper:
        p = Path(word)
        if p.is_file() and p.stat().st_size <= 1 << 20:
            files.append((word, hashlib.sha256(p.read_bytes()).hexdigest()))
    return (tuple(wrapper), tuple(files))


def facts(report):
    """{'Uid', 'CapEff', 'NoNewPrivs', 'Seccomp', 'attr', 'mounts': [(root, point, fs)]}: the container's own words read
    from the probe's output, whatever of them is there; whether it is the probe's own answer is decided in the core."""
    out, mounts = {}, []
    for line in report.splitlines():
        kind, _, rest = line.partition(' ')
        if kind == 'status' and ':' in rest:
            name, _, value = rest.partition(':')
            out[name] = value.split()[0] if value.split() else ''
        elif kind == 'attr':
            out['attr'] = rest.strip()
        elif kind == 'mountinfo':
            f = rest.split()
            if ' - ' in rest and len(f) > 6:
                after = rest.split(' - ', 1)[1].split()
                mounts.append((f[3], f[4], after[0] if after else ''))
    return dict(out, mounts=mounts)


def tmpfs_named(wrapper):
    """The places the operator's own words ask for a tmpfs: `--tmpfs X`, `--tmpfs=X[:options]` and `--mount` words with
    `type=tmpfs` and `dst=`, `destination=` or `target=`. Any other word that merely equals a place names nothing."""
    out = set()
    for i, a in enumerate(wrapper):
        if a == '--tmpfs' and i + 1 < len(wrapper):
            out.add(wrapper[i + 1].split(':')[0])
        elif a.startswith('--tmpfs='):
            out.add(a[8:].split(':')[0])
        elif a == '--mount' and i + 1 < len(wrapper) or a.startswith('--mount='):
            parts = (wrapper[i + 1] if a == '--mount' else a[8:]).split(',')
            if 'type=tmpfs' in parts:
                out |= {p.split('=', 1)[1] for p in parts if p.split('=', 1)[0] in ('dst', 'destination', 'target')}
    return out


def words(found):
    return say(
        'The container the tests of a change run in is wider than it should be: %s' % '; '.join(found[:4]),
        'A change could reach, or leave in your computer, more than the work it is graded on, so nothing is graded',
        'Give the wrapper only {work} (and {home}), a user that is not root, no added capabilities and its '
        "container tool's own confinement (docs/MACHINE.md shows one wrapper that passes)",
    )
