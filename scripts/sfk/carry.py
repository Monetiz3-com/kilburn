"""Which earlier heads' reviews still hold for a PR's current head (backlog P5).

A review is of one head. Merging main into a reviewed branch makes a new head although the PR's own change is
untouched, and asking for the same approvals again costs a review round each time main moves. So a review of an
earlier head carries to the current one only when every step between them is a clean merge of main:

- the step is a merge commit with exactly two parents: the first is the earlier head, the second is on main;
- git resolves that merge by itself (`git merge-tree`, no conflict) and the commit's tree is exactly what it
  resolves to, so nobody resolved a conflict or edited anything by hand in the merge;
- the PR's own diff against its merge base with main is byte-identical before and after, so the merge brought in
  nothing that touches the PR's change (main changing one of the PR's files changes that diff).

Anything else (a new commit, a rebase, a conflict resolution, a merge that touches the PR's files, a git that cannot
check the merge, a GitHub answer that is missing) needs a fresh review. The callers add the last condition: CI is
green on the new head. When in doubt, nothing carries.

The object store is shared with agents, so nothing here trusts what it says about history: the parents of a step,
whether a commit is on main and the merge base with main come from GitHub (`gh.git_commit`, `gh.compare`), never
from a ref or a graph walk in the checkout. Locally, git runs with replacement refs off, and every commit, tree and
blob the diff reads is read raw and hashed again against the id that names it, so an object planted under a trusted
id is refused rather than read.
"""

import re
import subprocess

from .common import FactoryError, safe_git

MAX_STEPS = 20  # main merges in a row to walk back through; older reviews are reviewed again
SHA = re.compile(r'^[0-9a-f]{40}(?:[0-9a-f]{24})?$')
# git as the kit starts it (no replace refs, no hooks) and no commit-graph file (a local file an agent could plant)
GIT = ('git', '-c', 'core.commitGraph=false')


def _git(root, *args, data=None):
    try:
        argv, env = safe_git(list(GIT) + ['-C', str(root)] + list(args))
        return subprocess.run(argv, input=data, capture_output=True, timeout=120, check=False, env=env)
    except (OSError, subprocess.SubprocessError):
        return None


def verified_object(root, oid, kind):
    """The raw content of object `oid` of type `kind`, or None unless it is there AND hashes to `oid` again. Git
    does not re-hash what it reads, so a planted object under a trusted id is refused here rather than read."""
    if not SHA.match(oid or ''):
        return None
    r = _git(root, 'cat-file', kind, oid)
    if r is None or r.returncode != 0:
        return None
    h = _git(root, 'hash-object', '--no-filters', '-t', kind, '--stdin', data=r.stdout)
    return r.stdout if h is not None and h.returncode == 0 and h.stdout.decode().strip() == oid else None


def commit_tree(root, sha):
    """(tree, [parents]) of commit `sha` read from its verified raw object, or None."""
    raw = verified_object(root, sha, 'commit')
    if raw is None:
        return None
    head = raw.split(b'\n\n', 1)[0].decode(errors='replace').splitlines()
    tree = [ln[5:] for ln in head if ln.startswith('tree ')]
    parents = [ln[7:] for ln in head if ln.startswith('parent ')]
    return (tree[0], parents) if len(tree) == 1 else None


def _verified_diff_objects(root, old_tree, new_tree):
    """True when every tree and blob `git diff-tree` reads between the two trees is genuine: the two roots, and
    each differing subtree and blob (a verified tree names its children truly, so this covers every level)."""
    if verified_object(root, old_tree, 'tree') is None or verified_object(root, new_tree, 'tree') is None:
        return False
    r = _git(root, 'diff-tree', '-r', '-t', '-z', '--raw', '--full-index', '--no-renames', old_tree, new_tree)
    if r is None or r.returncode != 0:
        return False
    fields = r.stdout.split(b'\0')
    for meta in fields[0::2]:  # ':<mode> <mode> <oid> <oid> <status>' then the path
        if not meta:
            continue
        parts = meta.decode(errors='replace').lstrip(':').split()
        if len(parts) != 5:
            return False
        for mode, oid in ((parts[0], parts[2]), (parts[1], parts[3])):
            if set(oid) == {'0'} or mode == '160000':  # absent on this side, or a submodule pointer (never read)
                continue
            if verified_object(root, oid, 'tree' if mode == '040000' else 'blob') is None:
                return False
    return True


def pr_diff(root, gh, main, sha):
    """The PR's own change at `sha`: its diff against its merge base with `main` as GitHub computes that base,
    from verified objects, as plumbing output that no user config (external diff, colour, rename detection)
    changes. None when GitHub or git cannot say."""
    cmp = gh.compare(main, sha)
    base = (cmp or {}).get('merge_base') or ''
    old, new = commit_tree(root, base), commit_tree(root, sha)
    if not old or not new or not _verified_diff_objects(root, old[0], new[0]):
        return None
    r = _git(root, 'diff-tree', '-r', '-p', '--binary', '--full-index', '--no-renames', '--no-color', old[0], new[0])
    return r.stdout if r is not None and r.returncode == 0 else None


def main_merge_parent(root, gh, main, sha):
    """The first parent of `sha` when `sha` is a merge of main that git resolves by itself with exactly `sha`'s
    tree; None for any other commit. The parents and main's history are GitHub's."""
    got = gh.git_commit(sha)
    parents = (got or {}).get('parents') or []
    if len(parents) != 2:  # not a merge, or an octopus
        return None
    local = commit_tree(root, sha)
    if not local or local[1] != parents or local[0] != got.get('tree'):
        return None  # the local object is not the commit GitHub has
    first, second = parents
    if ((gh.compare(second, main) or {}).get('status')) not in ('ahead', 'identical'):
        return None  # the merged-in side is not on main's history
    redo = _git(root, 'merge-tree', '--write-tree', '--no-messages', first, second)
    if redo is None or redo.returncode != 0:  # 1 is a conflict; anything else is a git that cannot check the merge
        return None
    lines = redo.stdout.decode(errors='replace').split()
    if not lines or lines[0] != local[0]:
        return None  # resolved or edited by hand
    return first


def carried_from(root, gh, head, main, wanted=None, steps=MAX_STEPS):
    """The earlier heads whose reviews carry to `head`: each one reached from `head` by clean merges of `main`
    (the branch name, resolved by GitHub) that leave the PR's own diff byte-identical. `wanted`, when given, is the
    set of earlier heads that reviews name: nothing is asked of GitHub when it is empty, and the walk stops once all
    are found. Empty when there are none or GitHub or git cannot tell."""
    if wanted is not None and not set(wanted) - {head}:
        return set()
    try:
        want = pr_diff(root, gh, main, head)
        if not want:
            return set()
        out, cur = set(), head
        for _ in range(steps):
            prev = main_merge_parent(root, gh, main, cur)
            if not prev or pr_diff(root, gh, main, prev) != want:
                break
            out.add(prev)
            cur = prev
            if wanted is not None and set(wanted) <= out:
                break
        return out
    except FactoryError:  # a failed GitHub read carries nothing
        return set()


def reviewed_heads(reviews, head):
    """The earlier heads that accounts' latest reviews name (the ones a carry could matter for)."""
    latest = {}
    for r in reviews:
        if r.get('state') in ('APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'):
            latest[(r.get('user') or {}).get('login', '').lower()] = r
    return {r.get('commit_id') for r in latest.values() if r['state'] != 'DISMISSED' and r.get('commit_id') != head}
