"""The canary of a tool whose hook the kit wires into its own folder: the decisions the guard recorded in a run against
the tool calls the run's output shows (docs/CODEX.md). A run with fewer decisions than calls, or none, is one whose hook
did not run for every call; a run whose output shows activity the canary cannot count is one it cannot tell about. Both
are parked and not counted as guarded. It reads and writes the run's records and decides nothing: the park is the core's
to act on."""

import json
import os
import re
from pathlib import Path

from hostos import textio

COLOUR = re.compile(r'\x1b\[[0-9;]*[A-Za-z]')  # a terminal's colour codes
CALL_ID = re.compile(r'\b(?:call_id|tool_use_id)\W+([\w.-]+)')


def lines_of(said):
    """The tool's output as plain lines: no colour codes, no leading space."""
    return [x.lstrip() for x in COLOUR.sub('', said or '').splitlines()]


def calls_seen(said):
    """How many tool calls the tool's own output says it made. ASSUMED, not run: `codex exec` prints a line that starts
    with `exec` for each command it runs; a real run corrects this one line (docs/CODEX.md)."""
    return sum(x.startswith('exec') and not x[4:5].isalnum() for x in lines_of(said))


def announced(said):
    """The ids of the calls the output names (`call_id=...`). ASSUMED, not run: the tool's output may carry none."""
    return set(CALL_ID.findall(COLOUR.sub('', said or '')))


def recorded(run_dir):
    """The run's own record of the calls the guard was asked about, as `(how many lines, the set of ids)`. Lines that
    are not valid JSON with a number do not count; a record that is missing or unreadable holds none."""
    from sfk import hook  # at the call: the hook does not load the canary

    lines = hook.plain_lines(run_dir, 'hook_calls.jsonl')  # the agent can write it: read with the care it is given
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get('n'), int):
            rows.append(row)
    return len(rows), {r['id'] for r in rows if isinstance(r.get('id'), str)}


def canary(run_dir, said, rec=None):
    """The park reason, written and returned, when the hook cannot be said to have run for every call, else ''. Where
    the output names the ids of its calls, the set named is set against the set recorded; else the lines counted are
    set against the lines recorded. Output with activity and no line to count by is "could not tell", whatever was
    recorded: padding the record does not pass a run. `rec` is the folder the record is read from when it is not the
    run's own (a run in a container writes it in a folder of its own)."""
    seen, ids, (wrote, got) = calls_seen(said), announced(said), recorded(rec or run_dir)
    quiet = not lines_of(said) or not any(lines_of(said))
    if ids and ids - got:
        why = (
            'the hook did not run for every call: the tool named %d calls and the guard has no record of %d of them'
            % (
                len(ids),
                len(ids - got),
            )
        )
    elif not (seen or ids):
        if quiet:
            return ''
        why = (
            "could not tell whether the hook ran: the tool's output shows none of the lines the kit counts calls by, "
            'so this agent is not counted as guarded'
        )
    elif not ids and wrote < seen:
        why = 'the hook did not run%s: the tool made %d tool calls and the guard recorded %d, so it was not guarded' % (
            '' if wrote == 0 else ' for every call',
            seen,
            wrote,
        )
    else:
        return ''
    textio.write_text((Path(run_dir) / 'park.json'), json.dumps({'reason': why}))
    textio.write_text((Path(run_dir) / 'hook_silent.json'), json.dumps({'calls': seen, 'recorded': wrote}))
    return why


BOTH = ('APPROVED', 'CHANGES_REQUESTED')  # a review of an account the guard does not know, whichever way it points
WITHDRAWN = 'not counted: the guard on this run could not be seen to run'
KEPT = 'its review could not be withdrawn on GitHub (%s): the merge job does not count it, but do not merge by hand'
OWNERS = " by the owner's record"  # ends a line whose run's hook was not seen, while the owner's typed record stands
LINE = (
    'Factory: guarded review %d by %s on %s'  # the runner's line the merge job reads (`sfk.mergejob.guarded_reviews`)
)
FAMILY = ' family=%s'  # after the head: the family the relay stamped on the run that made the review (none: unknown)


def stamped(cfg, root, pr, head, login):
    """{review id: family} of the reviews the relay made on this pull request at this head as this account: read from
    the runner's own records of what the relay did, never from the review's text or the agent."""
    from sfk.records import Records, records_dir

    out = {}
    for e in Records(records_dir(cfg, root)).entries():
        d = e.get('data') if isinstance(e.get('data'), dict) else {}
        fam = str(d.get('family') or '')
        if e.get('kind') == 'review' and (d.get('pr'), d.get('head')) == (pr, head) and d.get('review'):
            if str(d.get('account') or '').lower() == login.lower() and re.fullmatch(r'[\w.-]+', fam):
                out[d['review']] = fam.lower()
    return out


def silent(run_dir):
    """True when the canary parked this run (it holds `hook_silent.json`)."""
    return (Path(run_dir) / 'hook_silent.json').exists()


def guarded(cfg, run_dir):
    """True when the run ended guarded, as far as the runner can see: in a container (the arrangement is the guard), or
    the guard recorded at least one decision or call in the run's own folder (a review is a tool call) and the canary
    did not park it. No run folder (a test's stand-in launch) is no tool run. A run with no record is not guarded."""
    from sfk import hook

    if run_dir is None or in_box(cfg):
        return True
    rows = len(hook.plain_lines(run_dir, 'events.jsonl')) or recorded(run_dir)[0]
    return rows > 0 and not silent(run_dir)


def stands(cfg, root):
    """True when the owner's typed answer 'no cloud or server is reached from here' stands for the files as they are
    now (a `no` in a settings file is no record). A run whose hook was not seen is then no new reach."""

    from sfk import answers, setupstops

    return cfg.get('destructive_reach') == 'no' and setupstops.stands(cfg, root, answers.REACH_ITEM)[0]


def hookless(cfg, role):
    """True when the role's tool has no wired pre-tool hook and no container (the condition of `hookless_start`): the
    only arrangement in which the owner's record may stand in for a guard that is not there. A tool whose hook is
    wired and left no record, or that the canary parked, has a guard that failed, which a record does not cover."""
    from sfk import adapters, agents, sandbox

    rt = adapters.for_model(cfg['models'][agents.side_of(cfg, role)])
    return not rt.pretool_hook and sandbox.runtime(cfg) == 'none'


PATHISH = re.compile(r'[\w.$*?{}\[\]-]+(?:/[\w.$*?{}\[\]-]+)*/?')
BUILT = re.compile(r'[$*?{\[]')


def names_it(f, text):
    """True when `text` names the file `f` (its path or its name, in any case), a folder above it (`kubectl apply -f
    manifests/`, `charts/app`), a folder a glob or a variable points into (`lib/*.sh`, `. lib/$h.sh`), or a package a
    module path names (`python3 -m tools.release`): a file there may be one the text runs or sources."""
    low, base, text = f.lower(), os.path.basename(f).lower(), text.lower()
    for w in PATHISH.findall(text):
        if '/' in w:
            m = BUILT.search(w)
            folder = w[: w.rfind('/', 0, m.start()) + 1] if m else w.rstrip('/') + '/'
            if not m and low == w.rstrip('/'):
                return True
            if folder.strip('./') and low.startswith(folder):
                return True
        elif '.' in w.strip('.') and not BUILT.search(w):  # `tools.release`: tools/release.py, and what is in tools/
            if low.startswith(w.replace('.', '/')) or low.startswith(w.split('.')[0] + '/'):
                return True
    return any(re.search(r'(?<![\w.-])%s(?![\w.-])' % re.escape(x), text) for x in {low, base})


COVERED = {}  # (the folder, main's tip as it is here, the head) -> the sentence: the scan is made once for each


def not_covered(gh, cfg, root, head):
    """'' while the owner's record covers this head, else why not, as the end of a sentence. It covers a pull request
    only when the record still stands for the files as they are (main is fetched first, so the reading is the origin's
    now), no changed file is named like a deploy file, none is a workflow or a file that calls scripts (a Makefile, a
    package file), none is named in the text of a file main's own scan holds as a sign (a script a deploy script
    sources), and the content of the changed files holds no sign of a deploy that main's own scan did not already
    hold. A set of changed files that cannot be listed or read is not covered. Made once for each (main's tip, head)."""
    from sfk import common

    tip = common.git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    key = (str(root), tip, head)
    if tip and key in COVERED:
        return COVERED[key]
    why = _not_covered(gh, cfg, root, head)
    if tip and not why.startswith('the files this pull request changes cannot be listed'):
        COVERED[key] = why
    return why


def _not_covered(gh, cfg, root, head):
    from freshstart import deploysigns, signscan

    from sfk import common

    with signscan.fetching():
        if not stands(cfg, root):
            return 'the answer no longer stands for the files as they are'
        files = gh.changed_files(cfg['main'], head)
        if files is None:
            return 'the files this pull request changes cannot be listed'
        if common.git(root, 'cat-file', '-e', head + '^{commit}', check=False).returncode:
            return 'the files this pull request changes cannot be read here'
        said_ = lambda names: ', '.join(names[:3])  # noqa: E731
        if named := [f for f in files if deploysigns.NAMED.search(f)]:
            return 'this pull request changes %s, named like a deploy file' % said_(named)
        if calls := [f for f in files if f.startswith(('.github/workflows/', '.github/actions/'))]:
            return 'this pull request changes %s, a workflow, which can run a deploy' % said_(calls)
        if calls := [f for f in files if deploysigns.CALLERS.search(f)]:
            return 'this pull request changes %s, which names the scripts a build runs' % said_(calls)
        texts = signscan._texts(root, head, files)
        if cut := [f for f, (_, state) in texts.items() if state in ('cut', 'binary', 'left')]:
            return 'a file this pull request changes cannot be read as text (%s)' % said_(cut)
        names, shown = signscan._scan(root, cfg)
        held = set(names)
        said = [t for p, t in shown.items() if not p.startswith(('not read', 'settings:', './'))]
        used = [f for f in files if f not in held and any(names_it(f, t) for t in said)]
        if used:
            return 'this pull request changes %s, which a file that can deploy names (a script it runs)' % said_(used)
        new = [
            f
            for f, (text, _) in texts.items()
            if text and f not in held and any(x.search(text) for x in (deploysigns.VERB, deploysigns.KUBE))
        ]
        return 'this pull request changes %s, which now holds a sign of a deploy' % said_(new) if new else ''


def record_holds(gh, cfg, root, head):
    """True while a review counted on the owner's record may count (`not_covered`)."""
    return not not_covered(gh, cfg, root, head)


RECORD_WHY = (
    "this review rests on the owner's record that nothing here reaches a cloud or a server, and %s: run the review "
    'where the guard can be seen to run (in a container, or with a tool whose hook is wired), or review it yourself'
)


def record_gone(gh, cfg, root, head):
    """Why the owner's record, where one stands, does not cover this head, as a sentence ('' when none stands or it
    covers it). No record standing is the ordinary unguarded case, with its own words."""
    if not stands(cfg, root):
        return ''
    why = not_covered(gh, cfg, root, head)
    return RECORD_WHY % why if why else ''


def on_record(gh, n, head):
    """How many reviews on the pull request the runner's lines count on the owner's record alone."""
    return sum(
        1
        for c in gh.comments(n)
        for m in re.finditer(
            r'^Factory: guarded review .* on %s(?: family=[\w.-]+)?%s$' % (head, OWNERS), c.get('body') or '', re.M
        )
    )


def on_record_said(gh, n, head):
    """The words that end the review status when some reviews counted on the owner's record alone ('' when none)."""
    k = on_record(gh, n, head)
    return "; %d on the owner's record alone" % k if k else ''


def judge(gh, cfg, act, d, state, why, run_dir, floor=0, root='.'):
    """The runner's judgment of a reviewing run, made before the merge job may count what it posted. A guarded run's
    reviews on the pull request `act` (this account's, on this head) are named in one line on it, under the runner's
    own account: the merge job counts an agent's review only when such a line names it. A run that is not guarded
    names none, its account's standing reviews are dismissed (the runner's own call, no new permission) and the card
    parks with one choice, run the review again. Returns the park's reason (`why` when there is none)."""
    from sfk import flow
    from sfk.agents import REVIEW_ROLES
    from sfk.common import ROLES, FactoryError

    role = d['run']
    if role not in REVIEW_ROLES:
        return why
    login = cfg['accounts'][ROLES[role][1]]
    seen = guarded(cfg, run_dir)
    failed = run_dir is not None and silent(run_dir)  # the canary parked it: the hook failed, it was not missing
    recorded = not seen and not failed and hookless(cfg, role) and record_holds(gh, cfg, root, act['head'])
    if seen or recorded:
        by = '' if seen else OWNERS
        ids = [
            r['id']
            for r in gh.reviews(act['number'])
            if _by(r, login) and r.get('commit_id') == act['head'] and r['id'] > floor
        ]
        if ids:
            fam = stamped(cfg, root, act['number'], act['head'], login)
            said = [LINE % (i, login, act['head']) + (FAMILY % fam[i] if i in fam else '') + by for i in ids]
            gh.comment(act['number'], '\n'.join(said))
        return why
    try:
        gh.dismiss_reviews(act['number'], WITHDRAWN, login, states=BOTH)
        said = 'its review on #%d is withdrawn on GitHub (%s)' % (act['number'], WITHDRAWN)
    except FactoryError as e:
        said = KEPT % str(e)[:80]
    state.update(parked=flow.task_side(role), parked_from=d['stage'], parked_why='unguarded')
    state.update(
        unguarded_pr=act['number'], unguarded_who=login
    )  # `again` withdraws it once more at the owner's choice
    rests = hookless(cfg, role) and not failed and record_gone(gh, cfg, root, act['head'])  # the record, not the hook
    return '%s; %s' % (why or rests or 'the guard on this run could not be seen to run', said)


def orphaned(gh, cfg, d, f, state, root='.'):
    """A card waits for the merge job on a head that an agent account approved with no line of the runner's naming that
    review: the run that made it did not finish its guard check (the runner stopped, or it was never judged) and none
    is running now. The merge job does not count the review; the wait is said, the review is dismissed (the runner's own
    call) and the card parks with one choice, run the review again. Returns the park's reason, or ''."""
    from sfk.common import FactoryError
    from sfk.mergejob import guarded_reviews

    pr, head = d['landing']
    seen = [r for r in gh.reviews(pr) if r.get('commit_id') == head and r.get('state') == 'APPROVED']
    counted = {r['id'] for r in guarded_reviews(gh, cfg, pr, seen, root, head) if r['state'] == 'APPROVED'}
    stray = [r for r in seen if r['id'] not in counted]
    if not stray:
        return ''
    login = stray[0]['user']['login']
    try:
        gh.dismiss_reviews(pr, WITHDRAWN, login, states=BOTH)
        said = 'it is withdrawn on GitHub'
    except FactoryError as e:
        said = KEPT % str(e)[:80]
    side = 'build' if f.get('spec_landed') else 'spec'
    state.update(parked=side, parked_from=d['stage'], parked_why='unguarded', unguarded_pr=pr, unguarded_who=login)
    if on_record(gh, pr, head):  # its line was written on the owner's record, which no longer covers this head
        gone = record_gone(gh, cfg, root, head) or RECORD_WHY % 'the answer no longer stands for the files as they are'
        return 'waiting: %s (%s)' % (gone, said)
    return 'waiting: a review was made by a run that did not finish its guard check (%s): run this review again' % said


def again(gh, state):
    """The owner chose to run the review again: a review that still stands is not run again (the runner counts it), so
    the withdrawal is tried once more, and the choice is refused while GitHub refuses it."""
    from sfk.common import FactoryError

    if not state.get('unguarded_pr'):
        return
    try:
        gh.dismiss_reviews(state['unguarded_pr'], WITHDRAWN, state['unguarded_who'], states=BOTH)
    except FactoryError as e:
        say = 'its review is still standing and GitHub refuses to withdraw it (%s): choose this when it can' % e
        raise FactoryError(say) from e


def _by(review, login):
    return ((review.get('user') or {}).get('login') or '').lower() == login.lower()


def silent_runs(root):
    """How many runs under `root` the canary parked."""
    return len(list(Path(root).glob('.factory/runs/*/*/hook_silent.json')))


def in_box(cfg):
    """True when the project's agents run in a container (real mode, or the sandbox setting)."""
    from sfk import sandbox

    return cfg.get('mode') == 'real' or sandbox.settings(cfg)['runtime'] in ('docker', 'podman')


def silent_words(n):
    """The doctor's words for a tool whose hook the canary found not run, or not to be told about, in `n` runs."""
    return 'did not run, or could not be told to have run, in %d run%s: the agent was not guarded' % (
        n,
        '' if n == 1 else 's',
    )


def standin_words(boxed):
    """The doctor's words for a tool whose hook is wired, shown with a stand-in only, and for what closes its files."""
    return 'wired and tested with a stand-in, not yet run against the real tool (treated as not guarded); ' + (
        "the hook's two files are mounted read-only in the container, and after each run the kit reads back "
        'whether the hook ran'
        if boxed
        else 'outside a container, a command is caught for the patterns, braces and search programs the guard knows; '
        "other search programs and any program that builds a path are not, and the tool's sign-in file can be read "
        'that way'
    )
