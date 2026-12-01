"""Staging after every landing, production on the owner's promote record, and rollback only when it is safe.

Staging: after a landing the machine runs `staging_cmd`, then `verify_cmd`, for that exact main version, with only the
staging services' secrets in the environment, and records the result as a commit status on that version
(`factory/staging`: verified or failed). A failed staging pauses further landings until a later version verifies. A
version is released at most once: a version that already has a status is not run again.

Production: `prod` moves only forward, only to a version verified in staging, and only on the owner's `promote` record
(`approvals.py`) for that exact version. The machine moves the branch, runs `production_cmd` and `verify_cmd` with only
the production secrets, and if verify fails rolls back by itself (the branch and `rollback_cmd`) only when the release
is recent (`rollback_minutes`) and no task in the released range is marked `data_change`; otherwise it stops and the
page offers the owner a plain choice (drop: roll back now, hold: leave it). A version that was rolled back needs a new
record: its item name carries the number of rollbacks. `prod` is never moved backwards except by that rollback.
The commands are the project's own; they run in a clean checkout of the version, never in the working tree.
"""

import hashlib
import re
import shutil
import tempfile
import time
from pathlib import Path

from management import choicewords, pagewords

from . import approvals, common, fullrun, gates, halts, selfreport, services, tasks, words
from .common import (
    NO_MACHINE,
    FactoryError,
    HaltedBefore,
    git,
    git_watch,
    landing_stop,
    made_by,
    maker,
    now,
    push_to,
    run,
    shell_argv,
    status_held,
)
from .leaks import safe

STAGING = 'factory/staging'
PRODUCTION = 'factory/production'
PROD = 'prod'
RECENT = 20  # how many main versions back the page and the pause look; nothing the owner needs is kept in a file here
READBACK_EVERY = (
    15  # seconds between two reads of `running_cmd` while the version just released is not yet the one it shows
)
pause = time.sleep  # a test puts its own clock here


class Refused(FactoryError):
    """A promote record the machine will not act on, with the reason."""


def status_of(gh, sha, context, cfg):
    """The machine's own status `context` on `sha`: nobody else's is believed, and nobody's when none is named."""
    return next(made_by(gh, sha, context, {maker(cfg)} - {''}), None)


def post(gh, sha, context, state, text):
    """Write a status. An event (a failure, a choice, a rollback) is always written, so each is counted; the others are
    not written again while they hold."""
    if text.startswith(EVENTS) or not status_held(gh, sha, context, state, text):
        gh.post_status(sha, context, state, text[:140])


EVENTS = ('failed', 'needs a choice', 'rolled back')


def tries(gh, cfg, sha, context, prefix):
    """How many times this machine wrote an event of this kind on this version: the count goes into the item's name, so
    a press is for one occurrence and a later one needs a new press. Read as the machine's account (the maker), whoever
    computes the page, so every view names the same item."""
    return sum(
        1 for st in made_by(gh, sha, context, {maker(cfg)} - {''}) if (st.get('description') or '').startswith(prefix)
    )


def rollbacks(gh, sha, cfg):
    """How many times this version was rolled back, counted from the machine's own production statuses on it: the
    count goes into the item's name, so an old record cannot be reused, and a replaced machine still knows."""
    return sum(
        1
        for st in made_by(gh, sha, PRODUCTION, {maker(cfg)} - {''})
        if (st.get('description') or '').startswith('rolled back')
    )


WAS = re.compile(r'; was ([0-9a-f]{40})$')
LAGGED = re.compile(
    r'failed \(try \d+\): (?:staging is running |the command that reads back)'
)  # only the read-back failed


def was(description):
    """The version production was at before a release that stopped: kept in the status's own description."""
    m = WAS.search(description or '')
    return m.group(1) if m else ''


def ready(cfg):
    """Production is set up only when its command and its check are both set."""
    return bool(cfg.get('production_cmd') and cfg.get('verify_cmd'))


def none_key(cfg):
    """(item, version) of the owner's typed "none: nothing goes live from here": one name for writer and reader."""
    return 'settings/release-none', hashlib.sha256(('release-none:%s' % cfg.get('repo')).encode()).hexdigest()


def release_unset(cfg, root=None):
    """'release_unset' in a new home with no release command and no recorded "none: nothing goes live from here": the
    setting counts only with the owner's record for it (without a project folder it is not believed)."""
    from . import setupstops

    said = root and cfg.get('release_none') and setupstops.recorded(cfg, root, *none_key(cfg))
    return 'release_unset' if cfg.get('new_home') and not ready(cfg) and not said else ''


def step_env(cfg, environment, sha):
    env = services.release_env(cfg, environment)
    env.update(FACTORY_RELEASE_SHA=sha, FACTORY_RELEASE_ENV=environment)
    return env


def run_at(root, cfg, sha, cmd, env, setup='', rolling=False):
    """The command in a clean checkout of `sha`, with exactly `env`, after `setup` (the project's own set-up command,
    which installs its packages) when there is one: a setup that fails is the answer. The checkout is removed after.
    Nothing runs while a halt stands (HaltedBefore), but a rollback: it undoes what was released."""
    if not rolling and (why := landing_stop(root)):
        raise HaltedBefore(why)
    common.room_for(root, tempfile.gettempdir(), 'a step of the release', sha)
    base = Path(tempfile.mkdtemp(prefix='release-'))
    work = base / 'w'
    git(root, 'worktree', 'add', '--detach', '-q', str(work), sha)
    try:
        limit = cfg.get('release_timeout_minutes', 30) * 60
        done = run(shell_argv(setup), cwd=str(work), env=env, timeout=limit) if setup else None
        if done is not None and done.returncode != 0:
            done.step = 'setup'  # which step ended it: the caller says "the install step", not "the tests"
            return done
        return run(shell_argv(cmd), cwd=str(work), env=env, timeout=limit)
    finally:
        git(root, 'worktree', 'remove', '--force', str(work), check=False)
        shutil.rmtree(base, ignore_errors=True)


def over_spend(cost, known, limit):
    """True when a set limit is passed by the plan's cost plus the cost already known; an unknown cost is not 'over'."""
    numbers = all(isinstance(x, (int, float)) for x in (cost, known))
    return bool(limit and numbers and cost + known > limit)


def main_versions(root, cfg, n=RECENT):
    r = git(
        root, 'log', 'refs/remotes/origin/' + cfg['main'], '--first-parent', '--format=%H', '-n', str(n), check=False
    )
    return r.stdout.split()


def main_failing(gh, cfg, sha):
    """True when main fails its own tests at this version, or its test did not run: not staged, not offered. No status
    at all is the version just landed (graded as a change before it merged): the next pass tests it."""
    return bool(gates.main_failing_since(gh, cfg, sha)) or gates.main_untested(gh, cfg, sha)


def reads_back(root, cfg, sha, environment, rolling=False):
    """'' when what runs is the version just released, else why not: `running_cmd` prints the running version and
    staging or production counts as released only when it prints this one. With none set nothing is read back. A deploy
    may come up slowly, so a read that shows an older version (or fails) is asked again every `READBACK_EVERY` seconds
    for `release_readback_minutes`, and only then is it the answer: a slow deploy is not called failed, and not run
    again."""
    if not cfg.get('running_cmd'):
        return ''
    asks = int(cfg.get('release_readback_minutes', 10) * 60 // READBACK_EVERY) + 1
    for n in range(asks):
        why = read_once(root, cfg, sha, environment, rolling)
        if not why:
            return ''
        if n + 1 < asks:
            pause(READBACK_EVERY)
    waited = cfg.get('release_readback_minutes', 10)
    return '%s even after %s minutes' % (why, waited) if asks > 1 else why


def read_once(root, cfg, sha, environment, rolling=False):
    """One read of `running_cmd`: '' when it prints this version, else why not."""
    try:
        r = run_at(root, cfg, sha, cfg['running_cmd'], step_env(cfg, environment, sha), rolling=rolling)
    except FactoryError as e:
        return str(e)
    said = (r.stdout or '').split()[:1]
    said = said[0].lower() if said else ''
    if r.returncode != 0:
        return 'the command that reads back the running version failed'
    if len(said) >= 7 and sha.lower().startswith(said):
        return ''
    return '%s is running %s, not %s' % (environment, said[:12] or 'nothing that can be read', sha[:12])


def failed_steps(root, cfg, sha, env, environment, gh=None):
    """'' when the environment's command and the verify command both ran and the read-back shows this version
    running, else why not (also when the steps could not run at all: a full disk, a checkout that failed)."""
    try:
        from infra import apply as infra_apply

        if gh and (why := infra_apply.once(gh, cfg, root, sha, environment)):  # the account first, then the deploy
            return why
        for step in (environment + '_cmd', 'verify_cmd'):
            if not cfg.get(step):
                return '%s is not set' % step
            checking = (
                step == 'verify_cmd' and environment == 'production'
            )  # read-only, after production moved: no halt
            if run_at(root, cfg, sha, cfg[step], env, rolling=checking).returncode != 0:  # stops it unchecked
                return '%s failed' % step.replace('_cmd', '')
        return reads_back(root, cfg, sha, environment, rolling=environment == 'production')
    except (FactoryError, OSError) as e:
        return 'the steps could not run (%s)' % e


def staging(gh, cfg, root, sha, out=print, force=False):
    """'verified', 'failed', or None when no staging is configured. A version already decided is not run again; a
    first failure is tried once more by itself (a blip), and after that only the owner's press tries again (`force`).
    A first failure that was only the read-back (the deploy and the check passed, `running_cmd` still showed an older
    version after `release_readback_minutes`) is tried again by reading back alone: the deploy is not run twice."""
    if not cfg.get('staging_cmd'):
        return None
    prev, n = status_of(gh, sha, STAGING, cfg), tries(gh, cfg, sha, STAGING, 'failed')
    if prev and not force and (prev['state'] == 'success' or n >= 2):
        return 'verified' if prev['state'] == 'success' else 'failed'
    halts.checked(gh, cfg, root)  # staging runs the project's deploy: not under a halt
    lagged = bool(prev and LAGGED.match(prev.get('description') or ''))  # it was deployed: only the read-back is asked
    try:
        failed = (
            reads_back(root, cfg, sha, 'staging')
            if lagged
            else failed_steps(root, cfg, sha, step_env(cfg, 'staging', sha), 'staging', gh)
        )
    except FactoryError as e:
        failed = str(e)
    post(
        gh,
        sha,
        STAGING,
        'failure' if failed else 'success',
        'failed (try %d): %s' % (n + 1, failed) if failed else 'verified',
    )
    out('release: staging %s on %s' % ('failed (%s)' % failed if failed else 'verified', sha[:12]))
    if failed and n + 1 >= 2:  # failed twice: landings wait, so the machine opens the card that ends the wait
        selfreport.staging_failed(gh, cfg, root, since(gh, cfg, root, sha), sha, failed)
    return 'failed' if failed else 'verified'


def named(root, sha, old=''):
    """What a version holds, in the owner's words: the cards whose changes landed in it since `old` (or its latest
    landings), never its commit hash."""
    rng = ('%s..%s' % (old, sha)) if old else sha
    log = git(root, 'log', rng, '--first-parent', '-n', '30', '--format=%B%x01', check=False).stdout
    ids = list(dict.fromkeys(i for body in log.split('\x01') for i in tasks.TASK_LINE.findall(body)))
    if not ids:
        return 'the latest version of main'
    more = ' and %d more' % (len(ids) - 4) if len(ids) > 4 else ''
    return 'the change%s for card%s %s%s' % (
        's' if len(ids) > 1 else '',
        's' if len(ids) > 1 else '',
        ', '.join(ids[:4]),
        more,
    )


def why(st):
    """The reason a failed status gives: what follows the first colon of its text."""
    return (st.get('description') or '').split(': ', 1)[-1]


def since(gh, cfg, root, sha):
    """The first version of the run that has not passed staging, up to `sha`: the one name of that failure."""
    return selfreport.streak(root, sha, lambda v: (status_of(gh, v, STAGING, cfg) or {}).get('state'))


def last_verified(gh, cfg, root, sha):
    """The newest version before `sha` that verified in staging ('' when none did): a failed staging names the cards
    landed since it, for every version in between was never tried alone."""
    for v in git(root, 'rev-list', '--first-parent', '-n', '50', sha, check=False).stdout.split()[1:]:
        if (status_of(gh, v, STAGING, cfg) or {}).get('state') == 'success':
            return v
    return ''


def existing_staging_card(gh, cfg, root, sha):
    """The machine's own open card for the staging that failed twice on `sha` (None when there is none)."""
    return selfreport.existing(gh, cfg, 'staging-%s' % since(gh, cfg, root, sha)[:12])


def fix_on_its_way(gh, cfg, root, sha):
    """The page's words about who ends the pause: the machine's own card once staging failed twice, else its retry."""
    card = existing_staging_card(gh, cfg, root, sha)
    if card:
        return '; the machine opened card %d to fix it, and only that change lands meanwhile' % card['number']
    return '; it is tried once more by itself'


def paused(gh, cfg, root):
    """Why landings are paused ('' when they are not): the newest decided version failed in staging."""
    if not cfg.get('staging_cmd'):
        return ''
    for sha in main_versions(root, cfg):
        st = status_of(gh, sha, STAGING, cfg)
        if st and (st.get('description') or '').endswith(' is not set'):
            return (
                ''  # a setting that is missing is the owner's to fill in: it is said on the page, it stops no landing
            )
        if st:
            return (
                ''
                if st['state'] == 'success'
                else (
                    'staging failed on %s (%s); landings are paused until a later version verifies%s'
                    % (
                        named(root, sha, last_verified(gh, cfg, root, sha)),
                        why(st),
                        fix_on_its_way(gh, cfg, root, sha),
                    )
                )
            )
    return ''


def production_status(gh, cfg, root):
    """(sha, status) of the newest version with a production status: among the recent landings, else the version
    production is at, however many landings ago it was released."""
    at = fetch_prod(root)
    for sha in main_versions(root, cfg) + ([at] if at else []):
        st = status_of(gh, sha, PRODUCTION, cfg)
        if st:
            return sha, st
    return None, None


def last(gh, cfg, root):
    if not cfg.get('staging_cmd'):
        return None
    sha, st = production_status(gh, cfg, root)
    return {'main': sha, 'state': st['description'].split(':')[0]} if st else None


def unnamed_note(gh, cfg, root):
    """The page line when marks of the machine exist on main or on a change and no machine account is named."""
    heads = main_versions(root, cfg, 1) + [(p.get('head') or {}).get('sha') for p in gh.open_prs()]
    marks = [s for h in heads if h for s in gh.statuses(h) or [] if str(s.get('context')).startswith('factory/')]
    return [] if maker(cfg) or not marks else [words.say(*NO_MACHINE)]


def page_notes(gh, cfg, root):
    """Lines for the top of the page: a failed staging first, then a production release that needs a person."""
    if not cfg.get('staging_cmd'):
        return []
    out = [x for x in [paused(gh, cfg, root)] if x]
    for key in ('verify_cmd',):
        if not cfg.get(key):
            out.append('%s is not set, so staging can never show a landed change working' % key)
    if not ready(cfg):
        out.append('production is not set up yet')
    else:
        v, s = newest(gh, cfg, root)
        old = fetch_prod(root)
        if s and s['state'] == 'success' and old and not (is_ancestor(root, old, v) or is_ancestor(root, v, old)):
            out.append(
                words.say(
                    'Production has moved on without the factory: it holds a change that main does not',
                    'No release is offered until production and main agree, and nothing is forced',
                    'Merge what is on the prod branch into main, or decide with the owner what production should hold',
                )
            )
    sha, st = production_status(gh, cfg, root)
    if st and st['state'] != 'success':
        said = st['description']
        out.append(
            'production release of %s: %s%s'
            % (
                named(root, sha, was(said)),
                WAS.sub('', said),
                (refusal_advice(said) if said.startswith('refused') else '') + readback_advice(said),
            )
        )
    return out


def fetch_prod(root):
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (PROD, PROD), check=False)
    r = git(root, 'rev-parse', '-q', '--verify', 'refs/remotes/origin/' + PROD, check=False)
    return r.stdout.strip() if r.returncode == 0 else ''


def differs(gh, name, fetched):
    """'' when GitHub says branch `name` is the commit fetched as it, else the words for refusing (a git setting of this
    project may send the fetch elsewhere). GitHub not answering is an error, never a guess."""
    said = gh.branch_sha(name)
    ours, theirs = ((x or 'nothing')[:12] for x in (fetched, said))
    why = 'what was fetched as %s (%s) is not what GitHub says %s is (%s): a git setting may send the fetch elsewhere'
    return '' if said == fetched else why % (name, ours, name, theirs)


def is_ancestor(root, a, b):
    return git(root, 'merge-base', '--is-ancestor', a, b, check=False).returncode == 0


def shown_working(gh, cfg, root, landed):
    """The landed task ids held by a version staging verified (the newest such version and before), or None."""
    if not cfg.get('staging_cmd'):
        return None
    newest = ''
    for sha in main_versions(root, cfg):  # newest first
        st = status_of(gh, sha, STAGING, cfg)
        if st and st.get('state') == 'success':
            newest = sha
            break
    if not newest:
        return set()
    held = set(git(root, 'rev-list', '--first-parent', newest, check=False).stdout.split())
    return {tid for tid, sha in landed.items() if sha in held}


def staging_item(gh, cfg, root):
    """The owner's press when the newest decided version failed staging twice: try it again ([] otherwise)."""
    for sha in main_versions(root, cfg):
        st = status_of(gh, sha, STAGING, cfg)
        if st:
            n = tries(gh, cfg, sha, STAGING, 'failed')
            if st['state'] == 'success' or n < 2 or (st.get('description') or '').endswith(' is not set'):
                return []
            return [
                {
                    'item': approvals.item('release', sha[:12], 'staging', n),
                    'title': 'Staging failed twice on %s, so landings wait' % named(root, sha),
                    'version': sha,
                    'values': ['retry'],
                    'sentence': 'It was tried twice and failed (%s), so nothing lands. %s'
                    % (why(st), choicewords.repair_words(existing_staging_card(gh, cfg, root, sha))),
                }
            ]
    return []


def release_items(gh, cfg, root):
    """`offers`, each with how to press it: the buttons, or on a page with none the one command to copy."""

    return [dict(i, sentence=i['sentence'] + ' ' + pagewords.press_sentence(cfg, i)) for i in offers(gh, cfg, root)]


def offers(gh, cfg, root):
    """What the page offers the owner: promote the newest verified version that is ahead of prod, or the choice on a
    production release that stopped. Each is {item, title, version, values, sentence}."""
    if not cfg.get('staging_cmd'):
        return []
    stuck = staging_item(gh, cfg, root)  # staging failed twice: landings wait for the owner's press
    if stuck or not ready(cfg):
        return stuck  # nothing can be promoted until production is set up
    from inbox import pagelines as inbox_lines

    items, old = [], fetch_prod(root)
    sha, st = production_status(gh, cfg, root)
    if st and st['description'].startswith('needs a choice'):
        can_go_back = bool(was(st['description'])) and bool(cfg.get('rollback_cmd'))
        if MOVED in st['description']:  # a roll back would be refused again: only what can work is offered
            item = approvals.item('release', sha[:12], 'choice', tries(gh, cfg, sha, PRODUCTION, 'needs a choice'))
            return [moved_item(sha, st, root, item)]
        return [
            {
                'item': approvals.item(
                    'release', sha[:12], 'choice', tries(gh, cfg, sha, PRODUCTION, 'needs a choice')
                ),
                'title': 'The production release of %s failed its check' % named(root, sha, was(st['description'])),
                'version': sha,
                'values': ['drop', 'hold'] if can_go_back else ['retry', 'hold'],  # there is always a way out
                'sentence': (
                    'It stopped (%s). Drop rolls back now; hold leaves it.%s'
                    % (WAS.sub('', why(st)), readback_advice(st['description']))
                    if can_go_back
                    else '%s. Try again runs the release steps once more; hold leaves it as it is.'
                    % (
                        'No way to roll back is set up (rollback_cmd is empty)'
                        if was(st['description'])
                        else 'There is nothing earlier to go back to'
                    )
                ),
            }
        ]
    v, s = newest(gh, cfg, root)  # only the newest decided version is offered
    waits = s and fullrun.needed(cfg) and not fullrun.passed_on(gh, cfg, root, v)  # the full run comes before a release
    if s and s['state'] == 'success' and v != old and (not old or is_ancestor(root, old, v)) and not waits:
        items.append(
            {
                'item': approvals.item('release', v[:12], rollbacks(gh, v, cfg)),
                'title': 'Release %s to production' % named(root, v, old),
                'version': v,
                'values': ['promote'],
                'sentence': 'Promoting moves production to this version, which passed its check in staging.'
                + inbox_lines.release_note(gh, cfg, root, old),  # what came into the inbox since the last release
            }
        )
    return items


def newest(gh, cfg, root):
    """(version, its staging status) of the newest main version that staging decided and that main does not fail."""
    for v in main_versions(root, cfg):
        s = status_of(gh, v, STAGING, cfg)
        if s and not main_failing(gh, cfg, v):
            return v, s
    return '', None


def data_change_between(root, old, sha, cfg=None):
    """True when a task in old..sha is marked `data_change`, when any file in it is on a risky data path of the risk
    table (the `database` paths), whatever its manifest says, or when that cannot be told (it fails closed)."""
    try:
        log = git(root, 'log', '%s..%s' % (old, sha), '--first-parent', '--format=%B%x01').stdout
        manifests = tasks.manifests_at(root, sha)
        files = git(root, 'diff', '--name-only', old, sha).stdout.split()
    except FactoryError:
        return True
    ids = {t for body in log.split('\x01') for t in tasks.TASK_LINE.findall(body)}
    if any((manifests.get(t) or {}).get('data_change') for t in ids):
        return True
    from .mergejob import matches

    paths = [g for g, label in ((cfg or {}).get('risk_paths') or {}).items() if label == 'database']
    return bool(paths) and any(matches(f, paths) for f in files)


MOVED = "production moved on; rolling back would remove someone else's change"


NO_LIVE_CHECK = (
    'the live version cannot be checked (production_version_cmd is not set), so the rollback waits for your yes: it '
    'could overwrite a version someone deployed by hand'
)


def live_moved(root, cfg, sha):
    """'' when the version live in production is the one the kit last released (`production_version_cmd` prints it),
    else why not: a deploy command for an older version must not run over one someone else put there. A read that
    fails or prints nothing is not 'the same'."""
    try:
        r = run_at(root, cfg, sha, cfg['production_version_cmd'], step_env(cfg, 'production', sha), rolling=True)
    except FactoryError as e:
        return str(e)
    said = ((r.stdout or '').split() or [''])[0].lower()
    if r.returncode == 0 and len(said) >= 7 and sha.lower().startswith(said):
        return ''
    return 'the live service shows %s, not %s' % (said[:12] or 'nothing that can be read', sha[:12])


def roll_back(gh, cfg, root, sha, old, out, why, typed=False):
    """The one backward move of `prod`: the rollback command first, then the branch. If either step fails the page
    gets a choice, never silence. The project's own deploy command for an older version runs only after the live
    version is read and is the one released (`production_version_cmd`); with none set it runs only on the owner's typed
    yes (`typed`), said before it runs."""
    if cfg.get('production_version_cmd'):
        if moved := live_moved(root, cfg, sha):
            out('release: %s; rolling back would overwrite it' % moved)
            return needs_choice(gh, sha, MOVED, old)  # the status holds 140 characters: the live version is in the line
    elif not typed:
        out('release: ' + NO_LIVE_CHECK)
        return needs_choice(gh, sha, NO_LIVE_CHECK, old)
    else:
        out('release: the live version cannot be checked (production_version_cmd is not set): rolling back on your yes')
    if (now_at := fetch_prod(root)) != sha:  # production is read first: the command never runs over someone's change
        out("release: production moved since this release; rolling back would remove someone else's change")
        return needs_choice(gh, sha, MOVED if now_at else 'production could not be read, so nothing was undone', old)
    post(gh, sha, PRODUCTION, 'pending', 'rolling back; was %s' % old)  # written first, like the release's own
    if landing_stop(root):
        out('release: the halt stands; the rollback runs, since it undoes what was released')
    r = run_at(root, cfg, sha, cfg['rollback_cmd'], step_env(cfg, 'production', sha), rolling=True)
    if r.returncode != 0:
        return needs_choice(gh, sha, 'the rollback command failed', old)
    pushed = push_to(root, cfg, old, PROD, expect=sha)  # only off the version this release put there
    if pushed.returncode != 0 and fetch_prod(root) not in ('', sha):  # (read again: git's own words vary by language)
        out("release: production moved since this release; rolling back would remove someone else's change")
        return needs_choice(gh, sha, MOVED, old)
    if pushed.returncode != 0:
        out('release: the rollback of %s ran but prod could not be moved back' % sha[:12])
        return needs_choice(gh, sha, 'the rollback ran but prod could not be moved back', old)
    env = step_env(cfg, 'production', old)  # the old version must be seen to be healthy again, or the owner is asked
    unhealthy = ''
    if cfg.get('verify_cmd') and run_at(root, cfg, old, cfg['verify_cmd'], env, rolling=True).returncode != 0:
        unhealthy = 'its check fails'
    unhealthy = unhealthy or reads_back(root, cfg, old, 'production', rolling=True)
    if unhealthy:
        out('release: the rollback of %s landed on %s, which is not healthy (%s)' % (sha[:12], old[:12], unhealthy))
        return needs_choice(gh, sha, 'rolled back to %s but %s' % (old[:12], unhealthy), old)
    post(gh, sha, PRODUCTION, 'failure', with_was('rolled back: ' + why, old))  # so the page names this release's cards
    selfreport.rolled_back(gh, cfg, root, sha, old, why)  # the machine opens its own urgent card, once
    out('release: production %s rolled back to %s (%s)' % (sha[:12], old[:12], why))
    return 'rolled back'


def readback_advice(said):
    """What the owner does about a release whose read-back never showed the new version, in words ('' otherwise)."""
    return (
        ' The machine waited that long for the running version to show it; `release_readback_minutes` sets how long.'
        if re.search(r'even after \d+ minutes', said)
        else ''
    )


def refusal_advice(said):
    """What the owner does about a production push git refused, in words, for the cases that can be told apart."""
    if 'non-fast-forward' in said or 'fetch first' in said:
        return '. Production has moved on without the factory: a person decides; nothing is forced.'
    if any(w in said for w in ('protected', 'declined', 'GH006')):
        return ". Let the machine's account push to the prod branch; the next pass tries again."
    return ". Check that the machine's account may push to the prod branch and is signed in; the next pass tries again."


def promote(gh, cfg, root, rec, out=print):
    """Act on one valid promote record. Returns 'released', 'rolled back' or 'needs a choice'; refuses with a reason."""
    sha = rec['version']
    if rec['value'] != 'promote' or not rec['item'].startswith('release/'):
        raise Refused('%s is not a promote record' % rec['item'])
    if not ready(cfg):
        raise Refused('production is not set up yet: production_cmd and verify_cmd are both needed')
    if rec['item'] != approvals.item('release', sha[:12], rollbacks(gh, sha, cfg)):
        raise Refused('this record is for an earlier release of %s; a new record is needed' % sha[:12])
    staged, shown = status_of(gh, sha, STAGING, cfg), status_of(gh, sha, PRODUCTION, cfg)
    if not staged or staged['state'] != 'success':
        raise Refused('%s is not verified in staging' % sha[:12])
    if shown and (shown.get('description') or '').startswith(
        'needs a choice'
    ):  # a cut-off release waits for the owner's choice
        raise Refused('%s has a choice waiting: it is not released again by this record' % sha[:12])
    if main_failing(gh, cfg, sha):
        raise Refused("%s fails main's own tests, so it is not released" % sha[:12])
    if fullrun.needed(cfg) and not fullrun.passed_on(gh, cfg, root, sha):
        raise Refused('%s has not passed the full run, so it is not released' % sha[:12])
    old = fetch_prod(root)
    if old and (why := differs(gh, PROD, old)):
        raise Refused(why)
    if old and (old == sha or is_ancestor(root, sha, old)):
        raise Refused('%s would move prod backwards or not at all' % sha[:12])
    if old and not is_ancestor(root, old, sha):
        raise Refused('%s is not ahead of prod, so prod would not move forward' % sha[:12])
    try:
        env = step_env(cfg, 'production', sha)
    except FactoryError as e:
        raise Refused(str(e)) from None
    halts.checked(gh, cfg, root)  # the push moves production: read the halts (as GitHub has them) just before it
    started = now()
    intent = 'releasing' + ('; was %s' % old if old else '')  # written before the push: a kill leaves it readable
    shown = status_of(gh, sha, PRODUCTION, cfg)
    refused = bool(shown and shown['description'].startswith('refused'))  # said once: the intent comes after a push
    if not refused:
        post(gh, sha, PRODUCTION, 'pending', intent)
    pushed = push_to(root, cfg, sha, PROD)  # never forced
    if pushed.returncode != 0:
        lines = [x.strip() for x in pushed.stderr.splitlines() if x.strip()]
        line = next((x for x in lines if x.startswith('! [')), lines[0] if lines else 'git gave no reason')
        reason = safe(re.sub(r'\s*\S+\s*->\s*\S+', '', line.replace('remote: ', '')).lstrip('! '), 70)  # no hash
        post(gh, sha, PRODUCTION, 'failure', with_was('refused: %s; nothing was released' % reason, old))
        raise Refused('git would not move prod forward to %s' % sha[:12])
    if refused:
        post(gh, sha, PRODUCTION, 'pending', intent)  # the push went through this time: a kill from here is readable
    try:
        failed = failed_steps(root, cfg, sha, env, 'production', gh)
    except HaltedBefore as e:  # production has moved and its deploy did not run: it is not left unchecked
        failed = 'a halt stopped the release after production moved (%s)' % e
    if not failed:
        return released(gh, sha, out)
    minutes, cause = cfg.get('rollback_minutes', 30), ''
    if old and cfg.get('rollback_cmd'):
        if (now() - started).total_seconds() / 60 > minutes:
            cause = ': it took over %s minutes' % minutes
        elif data_change_between(root, old, sha, cfg):
            cause = ': it may have changed data'
        else:
            return roll_back(gh, cfg, root, sha, old, out, failed)
    out('release: production %s needs a choice (%s)' % (sha[:12], failed))
    return needs_choice(gh, sha, '%s, not rolled back%s' % (failed, cause), old)


def choose(gh, cfg, root, rec, out=print):
    """The owner's answer on a release that stopped: drop (roll back now) or hold (leave it)."""
    sha = rec['version']
    if rec['item'] in {i['item'] for i in staging_item(gh, cfg, root)}:  # staging failed twice: the owner's retry
        return staging(gh, cfg, root, sha, out, force=True)
    sha_now, st = production_status(gh, cfg, root)
    if (
        rec['item'] != approvals.item('release', sha[:12], 'choice', tries(gh, cfg, sha, PRODUCTION, 'needs a choice'))
        or sha_now != sha
        or not st
        or not st['description'].startswith('needs a choice')
    ):
        raise Refused('%s has no choice waiting' % rec['item'])
    if MOVED in st['description'] and rec['value'] != 'hold':
        raise Refused('%s: production moved after the release; only hold can be chosen' % sha[:12])
    if rec['value'] == 'hold':
        post(gh, sha, PRODUCTION, 'success', 'kept: the owner chose to leave production as it is')
        return 'kept'
    if rec['value'] == 'retry':  # the release steps run once more on the same version (no earlier one to go back to)
        return retry_release(gh, cfg, root, sha, st, out)
    old = was(st['description'])
    if rec['value'] != 'drop' or not old or not cfg.get('rollback_cmd'):
        raise Refused('%s cannot be rolled back: no earlier version or no rollback_cmd' % sha[:12])
    return roll_back(gh, cfg, root, sha, old, out, 'dropped by the owner', typed=True)


def moved_item(sha, st, root, item):
    return {
        'item': item,
        'title': 'Production moved after the release of %s' % named(root, sha, was(st['description'])),
        'version': sha,
        'values': ['hold'],
        'sentence': 'Someone else changed production after this release, so rolling back would remove their change and '
        'is not offered. Hold leaves production as it is; to undo this release, roll the service back yourself, or '
        'release a newer version.',
    }


def retry_release(gh, cfg, root, sha, st, out):
    """Run production's steps again on the version that is already there (prod already points at it): the same
    command, check and read-back as a first release. A second failure is the same choice again."""
    failed = failed_steps(root, cfg, sha, step_env(cfg, 'production', sha), 'production', gh)
    if not failed:
        return released(gh, sha, out)
    return needs_choice(gh, sha, '%s, tried again' % failed, was(st['description']))


def released(gh, sha, out):
    post(gh, sha, PRODUCTION, 'success', 'released')
    out('release: production is at %s' % sha[:12])
    return 'released'


def with_was(text, old):
    """`text` with the earlier version kept whole at its end: the reason is what is cut to fit."""
    tail = '; was %s' % old if old else ''
    return text[: 140 - len(tail)] + tail


def needs_choice(gh, sha, why, old):
    post(gh, sha, PRODUCTION, 'failure', with_was('needs a choice: %s' % why, old))
    return 'needs a choice'


def owner_records(gh, cfg, root):
    """(valid records, applied ledger) for what release offers, read from `approval_store`; ([], None) with none set."""
    from . import approvals

    store, ledger = approvals.open_store(cfg, root)
    if store is None:
        return [], None
    approvals.sync(cfg, store)
    items = {i['item']: {'version': i['version'], 'values': i['values']} for i in release_items(gh, cfg, root)}
    ok, _refused = approvals.read(store, ledger, cfg, items)
    return ok, ledger


def stopped_mid_release(gh, cfg, root, out):
    """The machine is the only writer, so a release still marked 'releasing' when a pass starts was cut off. Production
    moved: the owner chooses (the usual choice). It did not: the record is acted on again, so say what happened."""
    sha, st = production_status(gh, cfg, root)
    if not st or st['state'] != 'pending' or not st['description'].startswith(('releasing', 'rolling back')):
        return
    out('release: a release of %s was cut off in the middle' % sha[:12])
    if st['description'].startswith('rolling back') or fetch_prod(root) == sha:  # it moved, or was being moved back
        needs_choice(gh, sha, 'the machine stopped in the middle of this release', was(st['description']))
    else:
        post(gh, sha, PRODUCTION, 'failure', 'failed: the machine stopped before production moved; it is tried again')


def pass_once(gh, cfg, root, records=None, out=print):
    """The release part of a machine pass: stage the newest main version, then act on the owner's records (a record
    is marked applied only once it has been acted on). Returns what it did, so the loop can tell a quiet pass. It does
    not start while an earlier job's change to what steers git is neither undone nor accepted (`factory resume`)."""
    if not cfg.get('staging_cmd'):
        return []
    try:
        with git_watch(root):  # a push moves production: never over a changed remote or url rewrite
            return _pass(gh, cfg, root, records, out)
    except FactoryError as e:
        out('release: ' + str(e))
        return []


def _pass(gh, cfg, root, records, out):
    done = []
    stopped_mid_release(gh, cfg, root, out)
    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
    if why := differs(gh, cfg['main'], main):
        out('release: ' + why)
        return done
    before = status_of(gh, main, STAGING, cfg)
    if before is None and main_failing(gh, cfg, main):
        out('release: main %s fails its own tests, so it is not staged' % main[:12])
    else:
        staging(gh, cfg, root, main, out)
    if before is None and status_of(gh, main, STAGING, cfg):
        done.append('staged %s' % main[:12])
    ledger = None
    if records is None:
        records, ledger = owner_records(gh, cfg, root)
    for rec in records:
        try:
            done.append((promote if rec['value'] == 'promote' else choose)(gh, cfg, root, rec, out))
        except Refused as e:
            out('release: refused %s: %s' % (rec['item'], e))
        else:
            if ledger is not None:
                ledger.mark(rec)
    return done
