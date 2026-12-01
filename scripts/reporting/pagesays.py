"""The page's display sentences: what the owner reads on the page, in plain words, from facts the page already has.
Nothing here decides what lands, waits or is approved; the page as computed (`sfk.page`) calls these by name."""

import json
import re
import shlex

from sfk import words
from sfk.common import made_by, makers, run

PROTECTION_LOOKS = 20  # open pull requests whose merge status the protection roadblock reads, newest first
FIRST_ORDER = ('secret', 'main', 'release', 'cutover', 'quiet', 'held')  # what the owner reads first, in this order


def wrapper_note(cfg):
    """The page line for a real project that has no container wrapper for the tests: every card waits on it."""
    from sfk import mergejob

    return mergejob.wrapper_missing(dict(cfg, _wrapper=mergejob.wrapper_from_env()))


def plan_check_note(cfg):
    """The page line when the runner refuses to start the plan's check (the family that wrote the plan would judge it):
    it is the same refusal the runner gives, so no card shows it. [] when the check may run."""
    from sfk import setupstops
    from sfk.common import side_of

    try:
        said = setupstops.plan_check_stop(cfg, (cfg['models'].get(side_of(cfg, 'plan_checker')) or {}).get('family'))
    except (KeyError, AttributeError, TypeError):
        return []
    return (
        [
            words.say(
                "The plan's check is held: %s" % said,
                'No plan is checked, so none can be approved',
                'Take one of the ways out set-up names, or run doctor',
            )
        ]
        if said
        else []
    )


def partly_read(cfg, root):
    """The page line for a \"no\" that stands only as the owner's own check over a scan that was cut."""
    from freshstart import repo

    return repo.partly_read(cfg, root)


def owners_note(gh, cfg):
    """The page line when a typed owner is a name GitHub does not vouch for as having write access: who is left out of
    the owners file, and what to do ([] when every owner is vouched for, or GitHub does not say)."""
    from projectasks import personal

    from sfk.common import FactoryError

    if not cfg.get('owners'):
        return []
    try:
        return [x for x in [personal.codeowners_owners(gh, cfg)[1]] if x]
    except (FactoryError, AttributeError, OSError):
        return []


def progress(root, cfg, rows):
    """(done, total, how). `progress_cmd` on main may count something else, printing "<done> <total>"."""
    cmd = cfg.get('progress_cmd')
    if cmd:
        r = run(shlex.split(cmd) if isinstance(cmd, str) else list(cmd), cwd=str(root))
        parts = r.stdout.split()
        if r.returncode != 0 or len(parts) < 2 or not all(p.isdigit() for p in parts[:2]):
            return None, None, 'progress_cmd failed (exit %d)' % r.returncode
        return int(parts[0]), int(parts[1]), cfg.get('progress_label') or 'progress_cmd'
    real = [x for x in rows if x['stage'] != 'closed']
    return sum(x['stage'] == 'done' for x in real), len(real), 'cards done'


def protection_notes(gh, cfg):
    """The roadblock when changes that are ready cannot land because main's protection on GitHub is incomplete: the
    merge job says so only in a status on each pull request, and the owner would see them waiting for an approval that
    was given. The newest PROTECTION_LOOKS open pull requests are read, and the page says when the list was cut."""
    why, prs = {}, sorted(gh.open_prs() if cfg.get('merge_mode') == 'job' else (), key=lambda p: -p['number'])
    for pr in prs[:PROTECTION_LOOKS]:
        st = next(made_by(gh, (pr.get('head') or {}).get('sha'), 'factory/merge', makers(cfg)), None)
        said = (st or {}).get('description') or ''
        if said.startswith('main protection: '):
            why[said[len('main protection: ') :]] = 1
    return [
        words.say(
            "Changes that are ready to land are held back: main's protection on GitHub is incomplete (%s)%s"
            % (
                '; '.join(why),
                ' (the newest %d of %d open changes were looked at)'
                % (PROTECTION_LOOKS, len(prs))
                * (len(prs) > PROTECTION_LOOKS),
            ),
            'The merge job does not merge until it is as the factory needs it, so an approval that was given waits',
            'Ask whoever administers GitHub to run protect --apply, and the changes land by themselves',
        )
    ] * bool(why)


def approval_mark(cfg):
    """How the owner's approvals are protected here, for the page: signed by the approval function (the machine path) or
    local, not signed (the owner's own computer)."""
    from sfk import approvals

    return approvals.mark(cfg)


def machine_time(gh, sha):
    """When the machine last tested main, from the time GitHub gives its `factory/main` status ('' when none)."""
    for st in gh.statuses(sha) or []:
        if st.get('context') == 'factory/main':
            return st.get('updated_at') or st.get('created_at') or ''
    return ''


def main_failing(text):
    return words.say(
        text, 'No change can be trusted to land until it passes', 'Fix main first; the next pass tests it again'
    )


def plan_waits(blank, rows):
    """`blank` (the note that the plan is still the blank form), or, when the plan's own pull request is open, the
    sentence that the plan is written and waits there."""
    written = [x['plan_pr_n'] for x in rows if x.get('plan_pr_n')]
    if not (blank and written):
        return blank
    return words.say(
        'The plan is written and waits in pull request #%d, not yet on main' % written[0],
        'Nothing can be built until it lands: it waits for its checks and then for your yes',
        'The pull request says where it stands',
    )


def reviewer_rule(cfg):
    """The line `doctor` says of who looks at a risky card, as a sentence for the page (the same three readings)."""
    from sfk import flow

    if (cfg['accounts'].get('reviewer2') or '').strip():
        return "Risky cards get two looks: two reviewer accounts (the second is the planning side's review)."
    if flow.two_families(cfg):
        return (
            'Risky cards get two looks: one reviewer account, a check and a review from two different model families.'
        )
    return 'Risky cards are refused: ' + flow.ONE_ACCOUNT_REFUSED.rstrip('.') + '.'


def risky_note(cfg, rows):
    """The sentence for a project whose arrangement refuses every risky card (one reviewer account, one model family)
    while a risky card is there: what it means, and the way out. '' when they are allowed or none is there."""
    from sfk import flow

    if not any(x.get('risky') for x in rows) or cfg['accounts'].get('reviewer2') or flow.two_families(cfg):
        return ''
    return words.say(
        'A risky card needs two reviewer accounts, or one account and two different model families',
        'Under the one-tool arrangement every risky card is refused and waits for you',
        'Run set-up again and name a second reviewer',
    )


def first_items(gh, cfg, root, since, stopped='', refusals=(), unstable=(), risky=''):
    """[(kind, text)] for the top of the page, in the one order: (1) a secret found, (2) main failing its own tests,
    (3) production or staging broken or rolled back, (4) a cut-over that went backwards (a step done that is not true
    any more), (5) nothing checked since a time (a quiet runner or machine), (6) changes held (the cut-over, services
    that do not start). Every later task adds its item here, under its kind, and never in front of this list."""
    from adoption import adopt, cutover
    from management import controls

    from reporting import heartbeat, pagenotes, placement
    from sfk import gateprofile, gates, release

    quiet = heartbeat.stale_note(gh, cfg, root)
    seen = adopt.observed_findings(gh, cfg, root)
    parts = {
        'cutover': cutover.regressions(gh, cfg, root),
        'secret': seen + gates.scan_blocks(gh, cfg, {int(m[1]) for x in seen for m in [re.match(r'#(\d+):', x)] if m}),
        'main': ['Main is failing its own tests, and has been since %s' % words.ago(since)] if since else [],
        'release': pagenotes.full_run_notes(gh, cfg, root)
        + release.unnamed_note(gh, cfg, root)
        + release.page_notes(gh, cfg, root),
        'quiet': [quiet] if quiet else [],
        'held': cutover.held_notes(gh, cfg, root)
        + adopt.gate_notes(gh, cfg, root)
        + adopt.stranger_notes(gh, cfg, root)
        + gateprofile.main_untested(gh, cfg, root)
        + pagenotes.stuck_notes(gh, cfg)
        + [x for x in [wrapper_note(cfg)] if x]
        + owners_note(gh, cfg)
        + partly_read(cfg, root)
        + plan_check_note(cfg)
        + placement.sentences(cfg)
        + controls.page_lines(cfg, root)
        + pagenotes.side_wait_notes(gh, cfg)
        + ([stopped] if stopped else [])
        + ([risky] if risky else [])
        + list(unstable)
        + list(refusals),
    }
    return [(kind, text) for kind in FIRST_ORDER for text in parts[kind]]


UNREADABLE = 'the as-is file could not be read'
WEAK = {
    'none': 'has no command',
    'pinned-open': 'passes while the gap is open',
    'scripted': 'only looks for a file',
    'asserts nothing': 'prints or lists and tests nothing',
}
KNOWN = ('none', 'pinned-open', 'asserts nothing', 'scripted', 'runs something')  # the labels the kit writes now


def _as_is(root, sha):
    """The as-is file on `sha`: a dict, None when there is none, or UNREADABLE (not JSON, or not an object)."""
    from adoption import adopt

    from sfk import tasks

    text = tasks.show(root, sha, adopt.AS_IS) or ''
    if not text.strip():
        return None
    try:
        found = json.loads(text)
    except ValueError:
        return UNREADABLE
    return found if isinstance(found, dict) else UNREADABLE


def _rows(found, key):
    """(the entries of `found[key]` that are objects, how many records could not be read)."""
    rows = found.get(key) or []
    if not isinstance(rows, list):
        return [], 1
    good = [r for r in rows if isinstance(r, dict)]
    return good, len(rows) - len(good)


def gate_of(found):
    """(the `gate` of an as-is file as a dict whose `runs` are objects, how many records could not be read): a `gate`
    that is not an object, or runs that are not a list of objects, are left out and counted."""
    gate = found.get('gate')
    if gate is None:
        return {}, 0
    if not isinstance(gate, dict):
        return {}, 1
    runs = gate.get('runs') or []
    if isinstance(runs, list) and all(isinstance(r, dict) and 'ok' in r for r in runs):
        return dict(gate, note=str(gate.get('note') or '')), 0
    return dict(gate, runs=[], note=str(gate.get('note') or '')), 1


def _name(c):
    n = c.get('check')
    return n if isinstance(n, str) and n.strip() else 'a check with no name'


def check_lines(found, cfg=None):
    """What the checks of an as-is file say, one rule for the page and for doctor: a check that proves little, an older
    record (a label the kit no longer writes: its label claims more than the kit ever checked, so it is no proof of a
    run), and how many records could not be read."""
    rows, bad = _rows(found, 'checks')
    out = []
    for c in rows:
        label = c.get('class')
        if c.get('check') == 'must_keep' and label == 'none' and (cfg or {}).get('must_keep_cmd'):
            continue  # the record was written before the command was given
        if isinstance(label, str) and label in WEAK:
            out.append('%s %s' % (_name(c), WEAK[label]))
        elif not (isinstance(label, str) and label in KNOWN):
            out.append('%s is an older record: its label is not checked' % _name(c))
    return out, bad


def _unreadable(n):
    return ['%d record%s in the as-is file could not be read' % (n, '' if n == 1 else 's')] * bool(n)


def _matters(found, cfg=None):
    """(the lines about the checks, the lines about the documents, how many records could not be read): one reading for
    the page and for doctor."""
    lines, bad = check_lines(found, cfg)
    docs, more = _rows(found, 'disagreements')
    said = []
    for d in docs:
        try:
            if not (d.get('doc') and d.get('names')):  # a record that names nothing is not a finding
                raise KeyError('doc')
            said.append(_out_of_step(d))
        except (KeyError, TypeError, AttributeError):
            more += 1
    return lines, said, bad + more + gate_of(found)[1]


def adopt_matters(root, sha, cfg=None):
    """The things in the as-is file on main that matter, as short sentences: a check that proves little first, then a
    document that names a file that is not there. The page shows the first ten. An odd shape never fails the page."""
    found = _as_is(root, sha)
    if found is None:
        return []
    if found == UNREADABLE:
        return [UNREADABLE]
    lines, said, bad = _matters(found, cfg)
    return lines + said + _unreadable(bad)


def older_records(root, cfg):
    """The lines for doctor about the as-is file on main: its older records, the records that could not be read, or that
    the file itself cannot be read ([] where there is none)."""
    try:
        found = _as_is(root, 'refs/remotes/origin/' + cfg['main'])
    except (KeyError, TypeError):
        return []
    if found is None:
        return []
    if found == UNREADABLE:
        return [UNREADABLE + ' (it is not a JSON object)']
    lines, _, bad = _matters(found)
    return [x for x in lines if 'older record' in x] + _unreadable(bad)


def _out_of_step(d):
    """One area's documents that are out of step, said as one line with its count (the first one named when alone)."""
    if d.get('count', 1) > 1:
        what = 'disagree about a task' if d.get('kind') == 'conflict' else 'name files that are not there'
        return '%d documents in %s %s, for example %s: %s' % (
            d['count'],
            d.get('area') or '.',
            what,
            d['doc'],
            d['names'],
        )
    return ('documents %s disagree: %s' if ' vs ' in d.get('doc', '') else '%s names %s, which is not there') % (
        d.get('doc'),
        d.get('names'),
    )


def adopt_findings(root, sha, landed=()):
    """What adoption found that the owner must know, from the as-is file on main: a gate that disagrees with itself
    (`unstable_gate`, first on the page and in the summary), and a project nothing has landed through yet (what
    `landed` says now, not only the list adoption froze)."""

    found = _as_is(root, sha)
    if not isinstance(found, dict):
        return []
    return (
        []
        if found.get('landed') or landed
        else [
            words.say(
                'Nothing has landed through the factory yet',
                "So the history shown is the project's own work, not the factory's",
                'This is expected right after adoption; it changes when the first card lands',
            )
        ]
    )


def unstable_gate(root, sha):
    """The warning when adoption ran the gate twice on main and it passed once and failed once (else [])."""

    found = _as_is(root, sha)
    if not isinstance(found, dict):
        return []
    return [
        words.say(
            'The gate passed once and failed once on main when adoption ran it twice',
            'A check that disagrees with itself cannot tell a good change from a bad one',
            'Find out why it is unstable and fix it before you trust the factory with real work',
        )
    ] * bool(gate_of(found)[0].get('unstable'))


def _short(v):
    if isinstance(v, list):
        return '%d' % len(v)
    return 'unread' if v is None else str(v)


def waited(stamp):
    """How long something has waited in a few words: "3 days", "2 hours" ('' when the stamp is unknown)."""
    from datetime import datetime, timezone

    from sfk.common import now

    try:
        then = datetime.strptime(str(stamp), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        return ''
    seconds = max(0, int((now() - then).total_seconds()))
    for size, unit in ((86400, 'day'), (3600, 'hour'), (60, 'minute')):
        if seconds >= size:
            n = seconds // size
            return '%d %s%s' % (n, unit, '' if n == 1 else 's')
    return 'less than a minute'
