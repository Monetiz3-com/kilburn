"""The configuration file of a new home, read as a file before anything is pushed from it. The project's own commands
run in the new folder before the push and can write there: a setting that steers git (a proxy, a command to run, a
credential helper, an address to resolve) must not be in it. Only what `git init`, a clone and the kit's own `remote
add` write is allowed. What refuses is `sfk/setupstops.py`; this is the list."""

import re
from pathlib import Path

from sfk.common import git

ALLOWED = re.compile(
    r'core\.(repositoryformatversion|filemode|bare|logallrefupdates|ignorecase|precomposeunicode|symlinks)'
    r'|remote\.origin\.(url|fetch)|branch\.[^.=\s]+\.(remote|merge)'
)


def odd(home):
    """The first key of the new home's own configuration file that is not on the list ('' when all are)."""
    path = Path(home) / '.git' / 'config'
    lines = git(home, 'config', '-f', str(path), '--list', check=False).stdout.splitlines()
    return next((k for k in (x.partition('=')[0] for x in lines) if not ALLOWED.fullmatch(k)), '')
