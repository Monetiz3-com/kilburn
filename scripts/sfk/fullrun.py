"""The full run: when a grade runs only what a change reaches (`accept_scope: affected`, or several gates), everything
runs on a schedule on main's tip: every gate and every landed acceptance command. Its result is a status `factory/full`
on that commit and a mark on the page issue (when it last passed; what failed and the change most likely to have
broken it). It is due every `full_run_hours`, again when main moved after a failure, and before a release. It is kept
by the pass the machine already makes, never by a timer of its own, and a release waits for it: it cannot be switched
off. A failing full run is the page's first item.
"""

import re
from datetime import datetime, timezone

from . import gateprofile, tasks, words
from .common import FactoryError, fmt, git, makers, now

MARK = '<!-- factory-full '
FULL = 'factory/full'
STAMP = '%Y-%m-%dT%H:%M:%SZ'


def needed(cfg):
    """True when a grade does not run everything, so the full run is what holds the promise."""
    return cfg.get('accept_scope') == 'affected' or len(gateprofile.gates_of(cfg)) > 1


def state(gh, cfg, root):
    from . import marks  # (the page imports this, and marks imports the page)

    try:
        return marks.find(gh, cfg, root, MARK, makers(cfg))[2]
    except FactoryError:
        return {}  # no page issue: nowhere to keep it


def age_hours(stamp):
    try:
        return (now() - datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def passed_on(gh, cfg, root, sha):
    """True when the full run passed on exactly this commit (the machine's own status: nobody else's is believed)."""
    from . import release

    return ((release.status_of(gh, sha, FULL, cfg) or {}).get('state')) == 'success'


def due(gh, cfg, root, st, sha):
    """Why a full run is due on `sha` now ('' when it is not): never run, the hours passed, a verified version waits."""
    from . import release

    if (st.get('failed') or {}).get('sha') == sha or passed_on(gh, cfg, root, sha):
        return ''  # this commit was run: a failure is run again only when main moves
    last = age_hours(st.get('passed_at'))
    if last is None or last >= float(cfg.get('full_run_hours', 24)):
        return 'the hours passed' if last is not None else 'it has not run yet'
    staged = (release.status_of(gh, sha, release.STAGING, cfg) or {}).get('state') == 'success'
    return 'a release waits for it' if staged else ''


def suspect(root, cfg, sha, since, why):
    """The landed change since the last pass that most likely broke it: the newest whose files, or what imports them,
    are under the failing task's paths; else only how many there were. {'change', 'title'} or {'count'}."""
    from .mergejob import changed_files, matches

    log = git(root, 'log', '--first-parent', '--format=%H %s', '-n', '200', '%s..%s' % (since, sha) if since else sha)
    commits = [x.split(' ', 1) for x in log.stdout.splitlines()]
    m = re.search(r'landed task (\S+) failed', why or '')
    paths = (tasks.manifests_at(root, sha).get(m.group(1)) or {}).get('paths') if m else None
    for c, title in commits if paths else ():
        try:
            files, sure = gateprofile.affected_files(cfg, root, changed_files(root, c + '^', c), sha)
        except (AttributeError, FactoryError):
            break
        if sure and any(matches(f, paths) for f in files):
            return {'change': c[:12], 'title': title[:80]}
    return {'count': len(commits)}


def keep(gh, cfg, root, sha, w):
    """Run the full run when it is due; True when it ran. The status and the mark are written unless `w` is dry."""
    from . import marks, mergejob

    st = state(gh, cfg, root)
    if not needed(cfg) or not due(gh, cfg, root, st, sha):
        return False
    rules = {'id': 'main', 'kind': 'main', 'target': 'main', 'accept': '', 'full': True}
    try:
        with mergejob.graded_tree(root, sha, sha, cfg) as work:
            why = mergejob.grade(work, sha, rules, tasks.manifests_at(root, sha), tasks.landed(root, sha), cfg, [])
    except gateprofile.NotRun as e:
        w.status(sha, FULL, 'pending', ('not run: %s' % e)[:140])
        return False
    at = fmt(now())
    st = (
        {'passed_sha': sha, 'passed_at': at}
        if not why
        else dict(st, failed=dict(at=at, sha=sha, why=why[:200], **suspect(root, cfg, sha, st.get('passed_sha'), why)))
    )
    w.status(sha, FULL, 'failure' if why else 'success', ('full run of %s: %s' % (sha[:12], why or 'passed'))[:140])
    if not w.dry:
        marks.write(gh, cfg, root, MARK, st, 'The last full run of main (kept by the factory).', makers(cfg))
    return True


def sentence(gh, cfg, root):
    """One plain sentence, for the page and doctor: which scope is in force and when the last full run passed."""
    if not needed(cfg):
        return 'Every change runs every check.'
    st = state(gh, cfg, root)
    last = st.get('passed_at')
    return 'Each change runs the checks it reaches; the full run %s.' % (
        'last passed %s (main %s)' % (words.ago(last), st['passed_sha'][:12]) if last else 'has not passed yet'
    )
