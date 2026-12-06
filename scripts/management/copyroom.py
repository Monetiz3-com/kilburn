"""freshstart.copyroom: every step that makes a full copy of the project says how big it is first, and refuses in one
plain sentence when the disk does not hold it. One function, used by the making of a new home, the proof of the gate
and the grade's work tree; it reads sizes and words a refusal, and changes nothing."""

import shutil
import sys
import tempfile
from pathlib import Path

from freshstart import hiding, sparse

from sfk.common import NoRoom, git, run

CACHE = {}  # (the project, its ref, what is hidden) -> the bytes of one work area, measured once in a process


def nearest(where):
    """The folder `where` or, when it is not made yet, the first folder above it that is: the disk it is written on."""
    p = Path(where).resolve()
    while not p.exists() and p != p.parent:
        p = p.parent
    return p


def where_copies(root):
    """The folder the kit's copies are made in (the git folder, else `.factory`): every figure reads the disk of it."""
    from setupguard import guard

    return guard._dir(root)  # noqa: SLF001


def free_mb(where):  # the megabytes free on the disk `where` is (or would be) on
    return shutil.disk_usage(str(nearest(where))).free // 2**20


def mb(size, copies=1):
    """What `copies` copies of `size` bytes take, in megabytes: the one rounding of every figure here."""
    return copies * size // 2**20 + 1


def main_ref(root, cfg):
    """The commit every figure is measured at: origin's main when it is there, else `HEAD`."""
    ref = 'refs/remotes/origin/%s' % ((cfg or {}).get('main') or 'main')
    return 'HEAD' if run(['git', '-C', str(root), 'rev-parse', '-q', '--verify', ref]).returncode else ref


def block_of(where):
    """The bytes of one block of the file system `where` is on (4 KB when it says none): a file takes at least one."""
    try:
        return nearest(where).stat().st_blksize or 4096
    except OSError:
        return 4096


def blocks(size, block):
    """The bytes a file of `size` bytes takes on disk: whole blocks, and at least one."""
    return -(-size // block) * block or block


def sizes_of(root, ref, block):
    """{path: bytes on disk} of the files the commit `ref` holds, from git's own listing (no file is opened)."""
    r = run(['git', '-C', str(root), 'ls-tree', '-r', '-l', '-z', ref])
    rows = [x.split('\t', 1) for x in r.stdout.split('\0') if '\t' in x] if r.returncode == 0 else []
    return {p: blocks(int(m.split()[3]), block) for m, p in rows if m.split()[3:] and m.split()[3].isdigit()}


def tracked_size(root, ref='HEAD', block=4096):
    """The bytes the files of the commit `ref` take on disk (each file at least one block); 0 when git cannot say."""
    return sum(sizes_of(root, ref, block).values())


def clone_size(root, ref='HEAD', block=4096):
    """The bytes a clone of `root` takes on disk: the files of the commit `ref`, and a copy of all the history (git's
    own count of its loose objects and packs). 0 for what git cannot say."""
    r = run(['git', '-C', str(root), 'count-objects', '-v'])
    kb = sum(int(v) for k, _, v in (x.partition(': ') for x in r.stdout.splitlines()) if k in ('size', 'size-pack'))
    return tracked_size(root, ref, block) + kb * 1024


SHORT = (  # not a change's fault
    'the checks machine has too little disk: it needs about %d MB and %d MB are free: free at least %d MB'
)


SAID = set()  # (where, line) already said by this process
TOO_BIG = 'This copy needs about %d MB of free disk (the files are %d MB) and %d MB are free; nothing was made.'


def numbers(root, where, copies, what, ref='HEAD', say=None, clone=False):
    """(the MB a copy of the commit `ref` needs, the MB free where `where` is, the MB of its files), said before
    anything is written: the size of the files, what `copies` of them take and what is free. The core compares the two
    and refuses with `TOO_BIG`."""
    size = (clone_size if clone else tracked_size)(root, ref, block_of(where))  # a clone holds all the history too
    return room(size, where, copies, what, say, refuse=False)


def room(size, where, copies, what, say=None, refuse=True):
    """The same for a copy of `size` bytes: says it, and with `refuse` raises `TOO_BIG` when it does not fit."""
    need, free = mb(size, copies), shutil.disk_usage(str(where)).free // 2**20
    line = 'The copy needs about %d MB of free disk (the files are %d MB); %d MB are free. It is for %s.' % (
        need,
        size // 2**20,
        free,
        what,
    )
    if (str(where), line) not in SAID:  # once in a pass: the same place, the same numbers, the same use
        SAID.add((str(where), line))
        (say or (lambda x: print(x, file=sys.stderr)))(line)
    if refuse and need > free:
        raise NoRoom(TOO_BIG % (need, size // 2**20, free))
    return need, free, size // 2**20


def measure(root, ref, cfg, block=4096):
    """(the bytes of the commit's tracked files, the bytes of one agent's work area: those not hidden), as they take
    space on disk, from git's own listing. (0, 0) when git cannot say."""
    size = sizes_of(root, ref, block)
    left = set(hiding.files(root, cfg, ref, git)) if size else set()
    return sum(size.values()), sum(v for k, v in size.items() if k not in left)


def too_big(root, cfg, ref, block, where):
    """True when one whole work area would not fit its budget or the disk (`agent_area` "auto")."""
    one, where = measure(root, ref, cfg, block)[1], nearest(where)  # (the folder may not exist yet)
    budget = int((cfg.get('agent_budget') or {}).get('disk_mb') or 4096) * 2**20
    return one > budget or one > shutil.disk_usage(str(where)).free // 2


def bytes_of(root, ref, cfg, lines, block):
    """The bytes on disk of the files the include `lines` hold, the hidden files left out."""
    sizes, left = sizes_of(root, ref, block), set(hiding.files(root, cfg, ref, git))
    return sum(sizes[n] for n in sparse.covered(lines, sizes) if n not in left)


def estimate(root, cfg, ref, block, where):
    """(bytes of one agent's work area, bytes of the plan checker's, whether the areas are sparse) as they would be made
    now: the whole area, or the largest of the tasks' on main (the root's own files and the plan alone with none)."""
    from sfk import queue, tasks

    whole = measure(root, ref, cfg, block)[1]
    names = list(sizes_of(root, ref, block))
    plan = bytes_of(root, ref, cfg, queue.plan_files(cfg), block)
    mode = cfg.get('agent_area') or 'auto'
    if mode == 'full' or (mode == 'auto' and not too_big(root, cfg, ref, block, where)):
        return whole, plan, False
    try:
        manifests = [m.get('paths') or [] for m in tasks.manifests_at(root, ref).values() if not m.get('full_area')]
    except Exception:  # noqa: BLE001  (an unreadable plan on main: the estimate is the root's files and the plan)
        manifests = []
    lines = [sparse.lines_for(names, p) for p in manifests or [[]]]
    mine = max([bytes_of(root, ref, cfg, x, block) for x in lines if x is not None] or [whole])
    return mine, plan, True


def area_mb(root, cfg):
    """The megabytes one agent's work area of the project takes (its tracked files that are not hidden), as of main;
    measured once for a process."""
    ref = main_ref(root, cfg)
    key = (str(root), ref, tuple(cfg.get('agent_surfaces') or ()), cfg.get('surface_choice'), cfg.get('agent_area'))
    if key not in CACHE:
        CACHE[key] = mb(estimate(root, cfg, ref, block_of(root), root)[0])  # as the area is made
    return CACHE[key]


def needs(cfg, root, area=None):
    """(one area in MB, one card in MB, the agents at once in MB): the builder's area, the review's and the grading
    copy (the whole commit: hidden files too) for a card; every agent's area, and one grading copy, for the team."""
    ref = main_ref(root, cfg)
    whole, one = (mb(x) for x in measure(root, ref, cfg, block_of(root)))
    mine = area or mb(estimate(root, cfg, ref, block_of(root), root)[0])  # as the area is made
    return mine, 2 * mine + whole, max(1, int(cfg.get('parallel') or 1)) * mine + whole


def advise(root, cfg, out):
    """Says (through `out`) what one work area of this project takes and what the chosen number of agents at once
    needs; returns the settings to add: `agent_budget.disk_mb` raised to fit one area when it is below it."""
    lines, more = advice(root, cfg)
    list(map(out, lines))
    return more


def first_lines(root):
    """What the proof of the gate needs, said before the first question when the disk is short (nothing when it fits):
    the project's files are measured from git at once. The owner may free the disk, or go on: the proof is then not
    made, and set-up asks at its end, with a typed yes, whether the tests may be accepted as not shown to catch a
    fault."""
    where = where_copies(root)
    files = sizes_of(root, main_ref(root, None), block_of(where))
    size, free = mb(sum(files.values())), free_mb(where)
    if 2 * size <= free:
        return []
    return [
        'This project holds %d tracked files, about %d MB. The proof of the gate copies them twice and needs about '
        '%d MB of free disk; %d MB are free.' % (len(files), size, 2 * size, free),
        'Free about %d MB and run set-up again, or go on: the proof is then not made, and at its end I ask whether you '
        'accept that the tests are not shown to catch a fault (the page and doctor then say it until a proof passes).'
        % (2 * size - free),
    ]


def advice(root, cfg):
    """(the sentences, the settings to add) as `advise` says them."""
    one, card, team = needs(cfg, root)
    ref = main_ref(root, cfg)
    _, plan, is_sparse = estimate(root, cfg, ref, block_of(root), root)
    plan = mb(plan)
    n = max(1, int(cfg.get('parallel') or 1))
    have = int((cfg.get('agent_budget') or {}).get('disk_mb') or 4096)
    out = [
        'One work area of this project (its tracked files that are not hidden) takes about %d MB.' % one,
        "One card needs about %d MB in all (the builder's area %d MB, the review's %d MB, and the grading copy of the "
        "whole project %d MB), the plan checker's area is about %d MB, and %d agent%s at once need about %d MB "
        '(%d area%s and one grading copy).'
        % (card, one, one, card - 2 * one, plan, n, '' if n == 1 else 's', team, n, '' if n == 1 else 's'),
        "On a project this large an agent works in a part of it: the task's own paths, the root's files and the plan "
        '(`agent_area` "full" in the settings, or `full_area` in a task, gives the whole project).'
        if is_sparse
        else 'The kit gives each agent a full work area of the project: for many gigabytes, that is the cost.',
    ]
    if one <= have:
        return out, {}
    want = -(-one * 5 // 4 // 100) * 100  # a quarter more than one area, to the next hundred
    out.append('The setting agent_budget.disk_mb is %d MB, below one area: I propose %d MB.' % (have, want))
    return out, {'agent_budget': dict(cfg.get('agent_budget') or {}, disk_mb=want)}


def doctor_lines(cfg, root):
    """Doctor's lines when the disk does not fit this project: one area above `agent_budget.disk_mb` (a box is stopped
    at once in a container), or the chosen number of agents needing more than is free."""
    one, _, team = needs(cfg, root)
    have = int((cfg.get('agent_budget') or {}).get('disk_mb') or 4096)
    free = free_mb(where_copies(root))
    out = []
    if one > have:
        out.append(
            'warn    one work area of this project takes about %d MB and agent_budget.disk_mb is %d MB: in a container '
            'the watch stops each box at once. Raise agent_budget.disk_mb, or run fewer agents at once.' % (one, have)
        )
    if team > free:
        out.append(
            'warn    %s agent(s) at once need about %d MB of disk and %d MB are free: lower `parallel`.'
            % (cfg.get('parallel') or 1, team, free)
        )
    return out


def held(root, start, hidden, git):
    """The `hidden` files a work area made as an agent's is would still hold: git is asked, with nothing checked out.
    The work tree is made as `add` makes it, but its files are never written: the index is read and the list applied
    to it (`git sparse-checkout reapply`), and a file git does not mark as skipped would be there."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / 'w'
        hiding.prepare(root, work, start, hidden, git)
        try:
            git(work, 'read-tree', 'HEAD')
            git(work, 'sparse-checkout', 'reapply')
            kept = git(work, 'ls-files', '-t', '-z').stdout.split('\0')
        finally:
            git(root, 'worktree', 'remove', '--force', str(work), check=False)
    out = {x[2:] for x in kept if x[:2] != 'S '}
    return [f for f in hidden if f in out]
