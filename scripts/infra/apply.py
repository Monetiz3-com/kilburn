"""The apply of an approved infrastructure plan: a step of the release, before staging's own, and only there.

The plan the machine made on a pull request's head is kept where the machine keeps it, `.factory/infra/<hash>/plan.bin`,
and only that file is applied, and only when an owner's record for exactly that hash exists in the approval store (a
comment is never the approval). The project's `infra_apply_cmd` runs through `release.run_at` in the `infra-apply`
environment (that environment's secrets only) with FACTORY_INFRA_PLAN naming the kept file. It runs once, against
the one account the command names; production starts none. Its exit code 3 says "the account changed since the
plan". The release pass's own `git_watch` is the watch over the command, as for every step of the release."""

import hashlib
import math
import re
import time
from pathlib import Path

from hostos import textio
from management import controls

from sfk import approvals, release, services
from sfk.common import FactoryError, git, maker

from . import words
from .page import MARK, plans

CONTEXT = 'factory/infra-apply'
ENVIRONMENT = 'infra-apply'
SAVED = 'plan.bin'
SHOWN = 'plan.json'  # the machine's own show of it
STALE = 3  # the exit code of infra_apply_cmd for "the account changed since the plan"


def number(text):
    """A finite number that is not negative, from what a command printed or a file holds; None for anything else."""
    try:
        x = float(str(text).strip())
    except ValueError:
        return None
    return x if math.isfinite(x) and x >= 0 else None


def kept(root):
    """The `spent` files the applied plans left, one for each, in the machine's own folder on this computer."""
    return sorted((Path(root) / '.factory' / 'infra').glob('*/spent'))


APPLIED_TEXT = re.compile(r'applied ([0-9a-f]{12})(?: cost (\S+))?$')
SEEN = {}  # (project, main's newest version that changes infrastructure) -> (when, the files held, record())
KEEP_SECONDS = 60


def bigger(a, b):
    """The larger of two costs, a cost nobody gave (None) never beating one that was given."""
    return b if a is None else a if b is None else max(a, b)


def held(root):
    """The plans this computer holds a cost file for: what a read of GitHub's record was made beside."""
    return frozenset(p.parent.name for p in kept(root))


def record(gh, cfg, root):
    """{the first 12 of a plan's hash: its cost as the machine's own status says it (None when it says none)} for each
    plan GitHub's own status says was applied, a status whose text is not that of an apply under a name of its own;
    where two statuses name one plan with different costs, the larger. None when that cannot be read: main cannot be
    read, or no account of the machine is named (no status is then believed). Read again when a minute old."""
    if not maker(cfg):
        return None
    path = cfg['infra_dir'].strip('/') + '/'
    log = git(
        root, 'log', '--first-parent', '--format=%H', 'refs/remotes/origin/' + cfg['main'], '--', path, check=False
    )
    if log.returncode:
        return None
    versions = log.stdout.split()
    key, now, files = (str(root), versions[0] if versions else ''), time.monotonic(), held(root)
    if key not in SEEN or SEEN[key][1] != files or now - SEEN[key][0] > KEEP_SECONDS:
        found = {}
        for v in versions:
            if (st := release.status_of(gh, v, CONTEXT, cfg)) and st['state'] == 'success':
                m = APPLIED_TEXT.match(st['description'] or '')
                name, cost = (m[1], number(m[2]) if m[2] else None) if m else ('?' + v[:11], None)
                found[name] = bigger(found.get(name), cost)
        SEEN[key] = (now, files, found)  # the one entry of this version: an older read of other files is replaced
    return SEEN[key][2]


def missing(gh, cfg, root):
    """{12-hash: cost} of the applied plans GitHub names that have no `spent` file here: None when GitHub's record
    cannot be read."""
    seen = record(gh, cfg, root)
    have = {p.parent.name for p in kept(root)}
    return None if seen is None else {k: c for k, c in seen.items() if not any(h.startswith(k) for h in have)}


def lost(gh, cfg, root):
    """True when the record on this computer of what an applied plan cost is lost: GitHub's own status names a plan that
    has no `spent` file here and gives no cost of its own, or GitHub's record cannot be read. What it held is not
    zero. A plan named by hash, not counted: one file under another name hides none."""
    gone = missing(gh, cfg, root)
    return gone is None or any(c is None for c in gone.values())


def spent(gh, cfg, root):
    """The cost of the plans applied since the account started: for each plan the larger of its `spent` file and the
    cost its status gave on GitHub (a file that says 0 never beats a status that says 900), and for a plan whose file is
    lost the status's. None when any is unknown, or, with a limit set, when the record is lost and the status gives none
    (a lost record is not zero): then the sum is not known."""
    limit, seen = cfg['infra_spend_limit'], {}
    if limit and (lost(gh, cfg, root) or (seen := record(gh, cfg, root)) is None):
        return None
    costs = [bigger(number(p.read_text(encoding='utf-8')), seen.get(p.parent.name[:12])) for p in kept(root)]
    return None if None in costs else sum(costs) + rebuilt(gh, cfg, root)


def rebuilt(gh, cfg, root):
    """How much of the total came from GitHub's record because the file here was lost (0 when none)."""
    return sum(c for c in (missing(gh, cfg, root) or {}).values() if c) if cfg['infra_spend_limit'] else 0


def unchecked(gh, cfg, root):
    """[the sentence] when a spend limit is set and the record of what was spent is lost: the limit cannot be checked,
    and the owner's second yes stands in for it; [] otherwise."""
    return [words.UNCHECKED] * bool(cfg['infra_spend_limit'] and lost(gh, cfg, root))


def keep_dir(root, h):
    if not re.fullmatch(r'[0-9a-f]{8,64}', h or ''):
        raise FactoryError(words.GONE_FILE % str(h)[:12])
    return Path(root) / '.factory' / 'infra' / h


def save(root, keep, h):
    """Keep the binary plan and the tool's reading of it, under the hash of the binary, with the cost beside them."""
    where = keep_dir(root, h)
    where.mkdir(parents=True, exist_ok=True)
    for name in (SAVED, SHOWN, SHOWN + '.cost'):  # the folder is the machine's own: made by it, never by the change
        if (Path(keep) / name).is_file():
            (where / name).write_bytes((Path(keep) / name).read_bytes())


def saved(root, h):
    """The kept binary plan is read again: its hash must still be `h`, or it is not the plan approved. The words and
    the reasons come from the kept show of it, read by the plan reader."""
    from . import plan

    where = keep_dir(root, h)
    try:
        now = hashlib.sha256((where / SAVED).read_bytes()).hexdigest()
        got = plan.read(SHOWN, where)
    except (OSError, ValueError, FactoryError):
        raise FactoryError(words.GONE_FILE % h[:12]) from None
    if now != h:
        raise FactoryError(words.CHANGED_FILE % h[:12])
    return dict(got, hash=h)


def reasons(got):
    """What in the plan needs a second, separate yes (plain words, [] for none)."""
    try:
        from sfk import infrarules as refused
    except ImportError:
        raise FactoryError(words.NO_REFUSED) from None
    return refused.needs_second_yes(got)


def newest(root, cfg, n, h):
    """The value of the owner's newest honoured record on the plan item (`approve` or `hold`), '' for none: a later
    approve lifts a hold, a later hold stops an approved plan."""
    store, _ = approvals.open_store(cfg, root)
    recs = approvals.records_of(store, cfg, approvals.item('infra', n, h)) if store else []
    mine = sorted((r for r in recs if r['version'] == h and r['value'] in ('approve', 'hold')), key=lambda r: r['at'])
    return mine[-1]['value'] if mine else ''


def yes(root, cfg, n, h, *more):
    """True when the approval store holds an owner's honoured record for exactly this plan hash (and, with `more`, the
    separate record of the second yes), and no later hold of the owner's on it. Read as the release reads records:
    through the reader's own checks."""
    store, _ = approvals.open_store(cfg, root)
    name = approvals.item('infra', n, h, *more)
    return (
        bool(store)
        and newest(root, cfg, n, h) != 'hold'
        and any(r['value'] == 'approve' and r['version'] == h for r in approvals.records_of(store, cfg, name))
    )


def changes(root, cfg, sha):
    return any(
        f.startswith(cfg['infra_dir'].strip('/') + '/')
        for f in git(root, 'diff', '--name-only', sha + '^1', sha, check=False).stdout.split()
    )


def marked(gh, cfg, root, sha):
    """(pull request number, hash of its newest plan) of a landed version, or None."""
    m = re.search(r'\(#(\d+)\)$', git(root, 'log', '-1', '--format=%s', sha).stdout.strip())
    marks = [p for p in plans(gh, cfg, int(m[1])) if p[0] == 'plan'] if m else []
    return (int(m[1]), marks[-1][2]) if marks else None


def waits(gh, cfg, root, sha):
    """Why the owner's own control holds the apply of this version, in words ('' when none does): the owner paused the
    whole team (the kit has no control that names this role), or holds this plan. The release pass is not run then."""
    if not cfg.get('infra_apply_cmd') or not changes(root, cfg, sha):
        return ''
    if (d := release.status_of(gh, sha, CONTEXT, cfg)) and d['state'] == 'success':
        return ''
    if controls.in_force(cfg, root).get('team') == controls.PAUSE:
        return words.PAUSED
    got = marked(gh, cfg, root, sha)
    return words.HELD % got[1][:12] if got and newest(root, cfg, *got) == 'hold' else ''


def previous(gh, cfg, root, sha, context):
    for v in release.main_versions(root, cfg):
        st = release.status_of(gh, v, context, cfg) if v != sha else None
        if st and st['state'] == 'success' and st['description'].startswith('applied '):
            return st['description'].split()[1]
    return 'nothing'


UNPLANNED = set()  # (project, version) pairs this process found without a plan of the factory's: that cannot change


def verdict(gh, cfg, root, v):
    """'applied' (GitHub's own status on it says so, asked every time: nothing about it is kept in a file), 'unplanned'
    (no plan of the factory's is on it: remembered in memory only) or '' (it still waits)."""
    if (key := (str(root), v)) in UNPLANNED:
        return 'unplanned'
    if (st := release.status_of(gh, v, CONTEXT, cfg)) and st['state'] == 'success':
        return 'applied'
    if not marked(gh, cfg, root, v):
        UNPLANNED.add(key)
        return 'unplanned'
    return ''


def in_tree(gh, cfg, root, v, w):
    """Whether version v was already in the tree that the plan of version w was made on: only then does w's plan
    decide what v changed. Where that cannot be told, no."""
    n, plan = marked(gh, cfg, root, w) or (0, '')
    head = next((p[1] for p in reversed(plans(gh, cfg, n)) if p[0] == 'plan' and p[2] == plan), '') if n else ''
    return bool(head) and git(root, 'merge-base', '--is-ancestor', v, head, check=False).returncode == 0


def walk(gh, cfg, root, sha):
    """([versions of main up to `sha`, oldest first, that change infrastructure, went through the factory's plan and
    are not applied], {a version dropped: the newer one that supersedes it}). Walked back to the last applied one,
    however far. A version whose files are those of the last applied one (a revert) ends the walk: what is older was
    undone. A version is superseded when a newer one changes every infrastructure file it changed: the newer plan
    decides."""
    path, vs, base = cfg['infra_dir'].strip('/') + '/', [], ''
    for v in git(root, 'log', '--first-parent', '--format=%H', sha, '--', path, check=False).stdout.split():
        if (said := verdict(gh, cfg, root, v)) == 'applied':
            base = v
            break
        vs.append((v, said))
    for i, (v, _) in enumerate(vs if base else []):
        if git(root, 'diff', '--quiet', base, v, '--', path, check=False).returncode == 0:
            vs = vs[:i]
            break
    owner, gone = {}, {}
    for v in [v for v, said in vs if v == sha or not said]:
        mine = set(git(root, 'diff', '--name-only', v + '^1', v, '--', path, check=False).stdout.split())
        if mine and mine <= set(owner) and all(in_tree(gh, cfg, root, v, owner[f]) for f in mine):
            gone[v] = owner[min(mine)]
        else:
            owner.update({f: owner.get(f, v) for f in mine})
    return [v for v, said in reversed(vs) if (v == sha or not said) and v not in gone], gone


def pending(gh, cfg, root, sha):
    """The versions of main whose infrastructure waits to be applied, oldest first (`walk`)."""
    return walk(gh, cfg, root, sha)[0]


def once(gh, cfg, root, sha, environment):
    """'' when the infrastructure of main up to this version is applied or has no change, else why the release waits:
    each earlier version that changes it and is not applied is applied first, oldest first, or stops the release with
    its own words. Only the step before staging applies it: at production nothing runs."""
    if environment != 'staging' or not cfg.get('infra_apply_cmd'):
        return ''
    return next((why for v in pending(gh, cfg, root, sha) if (why := one(gh, cfg, root, v))), '')


def replanned(gh, cfg, root, sha, n, old):
    """The words that say a new plan was made and is put to the owner ('' when none was): the plan of the landed version
    is made again against the account as it is now, kept for its apply and put on the change's pull request, where the
    owner reads it and presses its own yes (a yes is for one plan's hash: the old one does not cover it). A plan that
    is the same as the stale one, or cannot be made (no wrapper, a spend limit), is not put: the old words stand."""
    from sfk import halts, queue

    from . import run

    if halts.agents_held(cfg, root):  # a pause or a halt runs no plan, as the pass of plans holds it
        return ''
    try:
        if bad := run.reasons(root, cfg, sha):  # the refusals a plan is held to before it is made
            return words.REFUSED % '; '.join(bad)
        got, said = run.made(gh, root, cfg, sha)
    except FactoryError:
        return ''
    if got['hash'] == old:  # nothing differs: pressing it would only try the same apply again
        (keep_dir(root, old) / SAVED).unlink(missing_ok=True)
        return ''
    gh.comment(n, '%s\n\n%s' % (queue.neutralised(said.replace('<', '&lt;')), MARK % ('plan', sha, got['hash'])))
    return words.REPLANNED % got['hash'][:12]


def one(gh, cfg, root, sha):
    """'' when the infrastructure of this one version is applied, else why the release waits."""
    context = CONTEXT
    done = release.status_of(gh, sha, context, cfg)
    if done and done['state'] == 'success':
        return ''
    if controls.in_force(cfg, root).get('team') == controls.PAUSE:  # the pass holds the release too: this is the belt
        return words.PAUSED
    if not (got := marked(gh, cfg, root, sha)):
        return words.NO_PLAN
    n, h = got
    if done and done['state'] == 'pending':  # the machine is the only writer: an apply still marked so was cut off
        release.post(gh, sha, context, 'failure', 'failed: ' + words.CUT % h[:12])
        return words.CUT % h[:12]
    if newest(root, cfg, n, h) == 'hold':
        return words.HELD % h[:12]
    if not yes(root, cfg, n, h):
        return words.NOT_APPROVED % h[:12]
    got = saved(root, h)  # the hash is read again from the file itself
    more, unsure = reasons(got), unchecked(gh, cfg, root)
    if (more or unsure) and not yes(root, cfg, n, h, 'data'):
        return words.NEEDS_SECOND % (h[:12], '; '.join(more)) if more else words.NEEDS_UNCHECKED % h[:12]
    release.post(gh, sha, context, 'pending', words.APPLYING % (h[:12], previous(gh, cfg, root, sha, context)))
    env = release.step_env(cfg, ENVIRONMENT, sha)
    env.update(FACTORY_INFRA_PLAN=str(keep_dir(root, h) / SAVED))
    r = release.run_at(root, cfg, sha, cfg['infra_apply_cmd'], env)
    if r.returncode == STALE:
        (keep_dir(root, h) / SAVED).unlink(missing_ok=True)  # this plan is dropped
        said = replanned(gh, cfg, root, sha, n, h) or words.MOVED  # the new plan is made here, or the owner is told to
        release.post(gh, sha, context, 'failure', 'failed: ' + said)
        return said
    if r.returncode:
        said = services.scrub(
            r.stderr or r.stdout or 'it stopped', [env[k] for k in services.secret_names(cfg) if k in env]
        )
        release.post(gh, sha, context, 'failure', ('failed: ' + said)[:140])
        return words.FAILED % said
    cost = number(got.get('cost'))
    textio.write_text((keep_dir(root, h) / 'spent'), 'unknown' if cost is None else repr(cost))
    release.post(gh, sha, context, 'success', words.APPLIED % h[:12] + ('' if cost is None else words.COSTED % cost))
    SEEN.clear()  # what GitHub says was applied has changed
    return ''
