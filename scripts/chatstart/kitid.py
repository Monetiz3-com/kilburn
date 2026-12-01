"""Which kit this is: doctor's one line with the kit's version, its commit and a checksum of every `.py` file under
`scripts/` (names and bytes, line endings made LF first). A reader compares the checksum with the value recorded for the
release (docs/PUBLISHING.md). It does not cover skills, pages, templates, tests or anything outside `scripts/`, and
compiled files are not read. It shows a difference to an honest reader; it does not stop a forger, who can change the
line that prints it as well. It reads and words, and decides nothing."""

import hashlib
import re
from pathlib import Path

from sfk import __version__
from sfk.common import git

KIT = Path(__file__).resolve().parents[2]


def kit_files(kit=KIT):
    """Every `.py` file under scripts/, at any depth, in a fixed order (a file that shadows a module is one of them)."""
    return sorted(p for p in (kit / 'scripts').rglob('*.py') if p.is_file())


def checksum(kit=KIT):
    """(the first 16 hex digits of a sha256 over each file's name and bytes, how many files)."""
    h, files = hashlib.sha256(), kit_files(kit)
    for f in files:
        h.update(f.relative_to(kit).as_posix().encode() + b'\0' + f.read_bytes().replace(b'\r\n', b'\n') + b'\0')
    return h.hexdigest()[:16], len(files)


def commit(kit=KIT):
    """12 hex digits of the commit, plus "with local changes" when a file under scripts/ differs from it; or that the
    commit is not known (not a git folder, or no commit yet)."""
    if not (kit / '.git').exists():
        return 'not known (this copy is not a git folder)'
    got = git(kit, 'rev-parse', 'HEAD', check=False)
    sha = got.stdout.strip()
    if got.returncode or not re.fullmatch(r'[0-9a-f]{40}', sha):
        return 'not known (git has no commit here)'
    dirty = git(kit, 'status', '--porcelain', '--', 'scripts', check=False).stdout.strip()
    return sha[:12] + (' with local changes' if dirty else '')


def line(kit=KIT):
    digest, n = checksum(kit)
    return 'info    kit: Kilburn version %s, commit %s, checksum of the %d kit files under scripts/ %s' % (
        __version__,
        commit(kit),
        n,
        digest,
    )


def say(cfg, out):
    out(line())
