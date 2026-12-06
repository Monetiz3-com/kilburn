"""The delivered version of a wave: main where the last of its tasks landed, once every task has landed, been dropped or
been carried on. Read from the report's own rows and main's history."""

from sfk.common import git

DONE = ('landed', 'dropped', 'carried')  # the states of a task that nothing more is waited for


def of(root, cfg, rows, shas):
    """The sha of the last landing among `shas` (those of the wave's landed tasks, in any order) when no row of `rows`
    is still live (open, parked, reverted or not opened); '' otherwise."""
    if not shas or any(not r['state'].startswith(DONE) for r in rows):
        return ''
    order = git(root, 'rev-list', '--first-parent', '--reverse', 'refs/remotes/origin/' + cfg['main'], check=False)
    names = order.stdout.split()
    return max(shas, key=lambda s: names.index(s) if s in names else -1)


def landed_since(root, cfg, sha):
    """True when any task has landed on main after `sha` (a `Task:` trailer in a commit after it), or `sha` is not on
    it."""
    ref = 'refs/remotes/origin/' + cfg['main']
    if git(root, 'merge-base', '--is-ancestor', sha, ref, check=False).returncode != 0:
        return True
    log = git(root, 'log', '--first-parent', '--format=%B', '%s..%s' % (sha, ref), check=False).stdout
    return any(line.startswith('Task:') for line in log.splitlines())
