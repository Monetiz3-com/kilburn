"""The old agent-instruction files, gated. Main's `agent_surfaces` lists the paths set-up found and `surface_choice` is
the owner's answer about them. The default names (`freshstart/surfacenames.py`) hold wherever a project has them, and
each start looks at the names in main's tree: no agent starts on a file that list does not cover, or on files nobody
has chosen about, and no change an agent makes to one lands."""

from freshstart import surfacenames as say

from .common import git
from .words import say as three

LIMIT = 200_000  # the names read from main's tree
BIG = 200_000  # the bytes read of one of the few files that may be the kit's own map


def kept(cfg):
    """The entries a file is held to: the usual names and the project's own, in lower case (`.CLAUDE.md` on a Mac)."""
    return [e.lower() for e in say.NAMES + tuple(cfg.get('agent_surfaces') or ())]


def holds(path, cfg):
    """True when `path` is one of those files, or lies in one of those folders (at any depth)."""
    p = '/' + '/'.join(c.rstrip(' .') for c in path.lower().split('/'))  # a trailing space or dot is dropped on a Mac
    return any(say.matches(p, e) for e in kept(cfg))


def uncovered(cfg, root, ref):
    """(the files those names hold in the tree of `ref` that main's `agent_surfaces` does not list, whether every name
    was looked at): one listing of names, bounded, no contents read. The list covers the exact files the owner chose
    over and, where the choice is hidden, a folder entry (ending in `/`) with all it holds, hidden with it; where it is
    visible a later file still asks."""
    from onboarding import install  # at the call: install loads this module's neighbours

    got = git(root, 'ls-tree', '-r', '--name-only', '-z', ref, check=False)
    names, own, out = got.stdout.split('\0'), set(cfg.get('agent_surfaces') or ()), []
    dirs = tuple(e for e in own if e.endswith('/') and cfg.get('surface_choice') == 'hidden')
    for f in (x for x in names[:LIMIT] if x and holds(x, {}) and x not in own and not x.startswith(dirs)):
        read = lambda f=f: git(root, 'show', '%s:%s' % (ref, f), check=False).stdout[:BIG]  # noqa: E731
        kind = install.map_state(root, cfg, f, read)  # the kit's own map is not an old file; the map beside others is
        out += [] if kind == 'own' else [f + dict(mixed=say.BESIDE, older=say.OLDER).get(kind, '')]
    return out, got.returncode == 0 and len(names) <= LIMIT  # a folder git cannot open is not looked at: it stops


def stop(cfg, root=None, ref=None):
    """The sentence that stops every agent when main's tree holds old instruction files that the owner's list does not
    cover, when it could not all be looked at, or when main lists some and none is chosen; '' else."""
    new, whole = uncovered(cfg, root, ref) if root else ([], True)
    if new or not whole:
        return three(*say.found(new, LIMIT))
    if cfg.get('agent_surfaces') and not cfg.get('surface_choice'):
        return three(say.CHOOSE % ', '.join(cfg['agent_surfaces'][:3]), say.CHOOSE_MEANS, say.CHOOSE_TODO)
    return ''


def scope_problems(files, cfg):
    """One sentence for each changed file that is one of those files."""
    return [say.SCOPE % f for f in files if holds(f, cfg)]
