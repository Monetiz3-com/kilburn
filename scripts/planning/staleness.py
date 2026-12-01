"""What changed on main since a task's spec was written, computed from git and never stored (it decides nothing: the
note goes to the builder and the reviewer, and the lines say which spec file or path a later change touched).

The commit a spec landed at is in git (the `Task: <id>.s` trailer, `tasks.landed`). `since` lists the commits after it
that touched the files the spec's manifest may change, leaving out the task's own pull requests (a spec's re-cut, the
spec itself, the build). Which commit took a path away (`codemap.removed`), where a task landed (`codemap.landing`)
and its manifest (`codemap.manifest`) decide the card that is sent back when a path its landed spec names is gone, and
so live in the core."""

from sfk import tasks
from sfk.codemap import landing, manifest, plain
from sfk.common import git

OWN = ('', '.s', '.r', '.0')  # the task's own landings: the build, its spec, a re-cut, an interface


def pathspecs(paths):
    """Git pathspecs for manifest paths: `**` globs need the `glob` magic, anything else is a literal or a folder."""
    return [':(glob)' + p if '**' in p else p for p in paths or [] if isinstance(p, str) and p]


def since(root, ref, tid, paths, most=5):
    """(spec commit, [(short sha, subject)], how many more) of the commits on `ref`'s first-parent history after the
    task's spec landed that touched `paths` and are not the task's own. (None, [], 0) when the spec is not on `ref`."""
    specs = pathspecs(paths)
    spec = (
        (landing(root, ref, tid + '.r', True) or landing(root, ref, tid + '.s')) if specs else ''
    )  # a re-cut renews it
    if not spec:
        return None, [], 0
    done = tasks.landed(root, ref)
    own = {done[tid + x] for x in OWN if tid + x in done}
    out = git(
        root, 'log', '--first-parent', '--format=%H%x1f%s%x1e', '%s..%s' % (spec, ref), '--', *specs, check=False
    ).stdout
    found = [x.strip('\n').split('\x1f', 1) for x in out.split('\x1e') if '\x1f' in x]
    mine = [(sha[:12], plain(subject, 100)) for sha, subject in found if sha not in own]
    return spec, mine[:most], max(len(mine) - most, 0)


def note(root, ref, tid, paths):
    """The sentence for the builder and the reviewer ('' when nothing changed since): which commits touched the files
    of the task after its spec was written, with their subjects."""
    spec, commits, more = since(root, ref, tid, paths)
    if not commits:
        return ''
    rows = '; '.join('%s %s' % c for c in commits) + ('; and %d more' % more) * bool(more)
    return (
        "Changed on main since this task's spec was written (it landed at %s), in files the task may change, by "
        'something other than the task: %s. Read them before you change those files.' % (spec[:12], rows)
    )


def note_for(root, cfg, tid):
    """`note` for task `tid` and the files its manifest on main names (a builder's prompt, a reviewer's evidence)."""
    ref = 'refs/remotes/origin/' + cfg['main']
    return note(root, ref, tid, manifest(root, ref, tid).get('paths'))
