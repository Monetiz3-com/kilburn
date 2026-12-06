"""The checks machine plans, once per head and with read-only credentials, each pull request of the factory that
changes the project's infrastructure files."""

import contextlib
import hashlib
import os
import shlex
import shutil
import tempfile
from pathlib import Path

from adoption import adopt
from hostos import textio

from sfk import halts, mergejob, queue, release, services
from sfk import infrarules as refused
from sfk.common import FactoryError, git, room_for, run, tree_read

from . import apply, words
from .page import CONTEXT, MARK, counts

ENVIRONMENT = 'infra-plan'
PLAN = 'plan.json'  # the tool's own reading of the binary plan: what the reader reads
BIN = 'plan.bin'  # the binary plan, written where FACTORY_INFRA_PLAN says, inside the folder the wrapper mounts
ENV_FILE = '.factory-infra-env'  # the secrets of one command, in the work folder, removed as the command starts
KEPT_ENV = ('FACTORY_RELEASE_SHA', 'FACTORY_RELEASE_ENV')


class Over(FactoryError):
    """The plan's cost is over the spend limit: refused outright, said with the numbers."""


class Unboxed(Over):
    """No wrapper, or one too wide: nothing of the change runs, and the status says why as it is."""


@contextlib.contextmanager
def checkout(root, sha):
    room_for(root, tempfile.gettempdir(), 'the infrastructure plan', sha)
    base = Path(tempfile.mkdtemp(prefix='infra-'))
    git(root, 'worktree', 'add', '--detach', '-q', str(base / 'w'), sha)
    try:
        yield base / 'w'
    finally:
        git(root, 'worktree', 'remove', '--force', str(base / 'w'), check=False)
        shutil.rmtree(base, ignore_errors=True)


def reasons(root, cfg, sha):
    try:
        from . import lint
    except ImportError:
        return []
    with checkout(root, sha) as work:
        return lint.problems(str(work), cfg)


def secret_file(work, secret):
    """The plan's secrets as `NAME='value'` lines in a file of the work folder, made 0600 before a word is written."""
    path = Path(work) / ENV_FILE
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(''.join('%s=%s\n' % (k, shlex.quote(v)) for k, v in secret.items()))
    return path


def boxed(work, cfg, cmd, inner, secret=None):
    """One command of the change behind the operator's wrapper. Its environment is built, never the parent's: a short
    list, a fresh empty home made after the checkout, `inner` (the plan's path) and `secret` (its own secrets). The
    secrets are never in an argv, where `ps` and `docker inspect` show them: they are in a 0600 file of the work
    folder that the command's shell reads and removes before the project's command starts."""
    cmd = shlex.join(cmd) if isinstance(cmd, list) else cmd
    home = tempfile.mkdtemp(
        dir=cfg.get('_home') or str(work), prefix='.infra-home-'
    )  # fresh, empty, a name no PR knows
    base = {
        'PATH': '/usr/local/bin:/usr/bin:/bin',
        'HOME': home,  # never the checkout: $HOME/.terraformrc can name a binary
        'TF_CLI_CONFIG_FILE': '/dev/null',
        'TOFU_CLI_CONFIG_FILE': '/dev/null',
        'XDG_DATA_HOME': home + '/.local/share',  # where the tools look for plugin mirrors besides HOME's own
        'XDG_CONFIG_HOME': home + '/.config',
        'LANG': 'C.UTF-8',
    }
    words = ' '.join('%s=%s' % (k, shlex.quote(v)) for k, v in dict(base, **inner).items())
    path = shlex.quote(str(Path(work) / ENV_FILE))  # absolute, as the wrapper mounts the work folder
    script = 'set -a; . %s; rm -f %s; set +a; %s' % (path, path, cmd)
    line = 'env -i %s sh -c %s' % (words, shlex.quote(script))
    argv = mergejob.wrapped(line, work, cfg)
    try:
        secret_file(work, secret or {})
        return run(
            argv, cwd=str(work), env=mergejob.graded_env(cfg), timeout=cfg.get('release_timeout_minutes', 30) * 60
        )
    finally:
        Path(work, ENV_FILE).unlink(missing_ok=True)
        shutil.rmtree(home, ignore_errors=True)


def in_repo(work, cfg):
    """The words for the first setting of the three commands whose first word is a path in the checkout, else ''. A
    tool is found on the machine's PATH, never in the repository the change brings."""
    for key in ('infra_plan_cmd', 'infra_show_cmd', 'infra_apply_cmd', 'infra_cost_cmd'):
        if first := refused.inside(cfg.get(key), work):
            return words.IN_REPO % (key, first)
    return ''


def read_back(keep, shown):
    """The plan the reader reads: the tool's own show of the binary kept in `keep`, saved there as `plan.json`. The
    hash is that of the binary, never of anything the show or the change says."""
    from . import plan

    (keep / PLAN).write_text(shown, encoding='utf-8', errors='surrogateescape')
    got = plan.read(PLAN, keep)
    got['hash'] = hashlib.sha256((keep / BIN).read_bytes()).hexdigest()
    return got


def made(gh, root, cfg, sha):
    """The plan the project's command writes (binary) where FACTORY_INFRA_PLAN says, and the show command's reading of
    that binary, read as the reader reads it. Both commands are the change's own code, so they run only behind the
    wrapper: with none, or one that is too wide, nothing runs."""
    from . import plan

    if not cfg.get('_wrapper'):  # stricter than wrapper_missing on purpose: a plan always runs boxed
        raise Unboxed(words.NO_WRAPPER)
    keep = Path(tempfile.mkdtemp(prefix='infra-plan-'))
    env = release.step_env(cfg, ENVIRONMENT, sha)
    names = [s['secret'] for s in services.listed(cfg) if s.get('environment') == ENVIRONMENT]
    try:
        with checkout(root, sha) as work:
            if bad := in_repo(work, cfg):
                raise Over(bad)
            inner = {k: env[k] for k in KEPT_ENV}
            secret = {k: env[k] for k in names}
            inner['FACTORY_INFRA_PLAN'] = str(work / BIN)
            for key in ('infra_plan_cmd', 'infra_show_cmd'):
                done = boxed(work, cfg, cfg[key], inner, secret)
                if done.returncode:
                    raise FactoryError(
                        services.scrub(done.stderr or done.stdout or 'it stopped', [env[k] for k in names])
                    )
                if key == 'infra_plan_cmd':  # the binary, read as the kit reads any file a project command wrote
                    raw = tree_read(work, BIN, encoding='latin-1', newline='')
                    (keep / BIN).write_bytes(raw.encode('latin-1'))
            cost = None
            if cfg['infra_cost_cmd']:  # what it prints is the cost; not a number is unknown, never zero
                cost = None if (c := boxed(work, cfg, cfg['infra_cost_cmd'], inner, secret)).returncode else c.stdout
                textio.write_text(
                    (keep / (PLAN + '.cost')), str(apply.number(cost) if apply.number(cost) is not None else 'unknown')
                )
            shown = done.stdout
        got = read_back(keep, shown)
        cost, known, limit = apply.number(got.get('cost')), apply.spent(gh, cfg, root), cfg['infra_spend_limit']
        if release.over_spend(cost, known, limit):
            raise Over(words.OVER % (cost, known, cost + known, limit))
        apply.save(root, keep, got['hash'])  # kept for the apply, only when the plan was made
        sums = (cost, known, (cost or 0) + (known or 0), limit)
        said = [words.COST % sums if cost is not None and known is not None and limit else '']
        said += [words.REBUILT % apply.rebuilt(gh, cfg, root)] * bool(
            known is not None and apply.rebuilt(gh, cfg, root)
        )
        said += [words.COST_UNKNOWN] * (cost is None or known is None) + [words.NO_LIMIT] * (not limit)
        return got, ' '.join([plan.words(got)] + [x for x in said if x])
    finally:
        shutil.rmtree(keep, ignore_errors=True)


def touches(root, cfg, pr):
    sha = pr['head']['sha']
    main = mergejob.fetch(root, cfg['main'], pr, strict=False)
    files = mergejob.changed_files(root, git(root, 'merge-base', main, sha).stdout.strip(), sha)
    return any(f.startswith(cfg['infra_dir'].strip('/') + '/') for f in files)


def held(gh, cfg, root, out=print):
    """True (and said) when the owner's own control holds the release of the newest version: its apply waits."""
    main = git(root, 'rev-parse', '--verify', '-q', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    if why := main and apply.waits(gh, cfg, root, main):
        out('infra: ' + why)
    return bool(why)


def pass_once(gh, cfg, root, out=print):
    """The plans of the pass (none while the team is paused); True when an owner's control holds the apply."""
    if why := halts.agents_held(cfg, root):  # a pause or a halt runs no plan, the drift check included
        out('infra: %s' % why)
    else:
        plan_pass(gh, cfg, root, out)
    return held(gh, cfg, root, out)


def plan_pass(gh, cfg, root, out=print):
    from . import drift

    if not mergejob.wrapper_missing(cfg):  # main's own code runs where grading is allowed: the one rule
        drift.pass_once(gh, cfg, root, out)
    if not cfg.get('infra_plan_cmd'):
        return
    for pr in sorted(gh.open_prs(), key=lambda p: p['number']):
        sha = pr['head']['sha']
        if not adopt.created_by_factory(pr, cfg, gh.login(), gh) or release.status_of(gh, sha, CONTEXT, cfg):
            continue
        try:
            if not touches(root, cfg, pr):
                continue
            if bad := reasons(root, cfg, sha):
                release.post(gh, sha, CONTEXT, 'failure', words.REFUSED % '; '.join(bad))
                continue
            got, said = made(gh, root, cfg, sha)
            said = said.replace('<', '&lt;')
            gh.comment(pr['number'], '%s\n\n%s' % (queue.neutralised(said), MARK % ('plan', sha, got['hash'])))
            release.post(gh, sha, CONTEXT, 'success', 'plan %s: %s' % (got['hash'][:12], words.SUMMARY % counts(got)))
        except Over as e:  # a spend limit, or no safe place to run it
            release.post(gh, sha, CONTEXT, 'failure', str(e))
            out('infra: #%d: %s' % (pr['number'], e))
        except (FactoryError, OSError, ValueError) as e:
            release.post(gh, sha, CONTEXT, 'failure', words.PLAN_FAILED % e)
            out('infra: #%d: %s' % (pr['number'], e))
