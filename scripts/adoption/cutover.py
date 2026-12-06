"""`factory cutover`: the landing of changes passes from the old process to the factory, one checked step at a time."""

import json
import sys
from datetime import datetime, timezone

from freshstart import duties as fresh_duties
from freshstart import words as fresh_words
from planning.idpattern import kept

from sfk import marks, release, tasks
from sfk.common import FactoryError, fmt, git, makers, now, refuse_inside_agent

from . import adopt
from .timers import timer_stopped

MARK = '<!-- factory-cutover '
WAY_BACK = fresh_words.CUTOVER_WAY_BACK


def old_prs(gh, cfg):
    """The open pull requests that are not the factory's own (its own, held until the cut-over ends, never block)."""
    me = gh.login()
    return [pr for pr in gh.open_prs() if not adopt.created_by_factory(pr, cfg, me, gh)]


def none_named(gh, cfg, root, kind, what, then):
    """A step whose setting is empty passes only when the owner has said, in typed words, that there is none."""
    try:
        said = kind in load(gh, cfg, root).get('none', [])
    except (FactoryError, KeyError):  # a record that cannot be read says nothing
        said = False
    if said:
        return True, 'no %s was named, and you said there is none: %s' % (what, then)
    return False, (
        'no %s was named, and nobody has said there is none, so this cannot be told; name it in set-up, or, if the old '
        'process has none, say so at a terminal with `factory cutover --none %s`' % (what, kind)
    )


def say_none(gh, cfg, root, kind, ask=input):
    """The owner's typed word that the old process has no `kind` (label, workflow or agents): kept in the record."""
    refuse_inside_agent('cutover --none')
    if kind not in ('label', 'workflow', 'agents'):
        raise FactoryError('say which one has none: label, workflow or agents')
    state = load(gh, cfg, root)
    if not sys.stdin.isatty():
        raise FactoryError('only you can say that the old process has no %s, at a terminal: run this there' % kind)
    if (
        ask('Type exactly "there is no old %s" to say the old process has none: ' % kind).strip()
        != 'there is no old ' + kind
    ):
        raise FactoryError('that was not the line asked for, so nothing was recorded')
    save(gh, cfg, root, dict(state, none=sorted(set(state.get('none', [])) | {kind})))
    print('recorded: the old process has no %s; run cutover again' % kind)


def frozen(gh, cfg, root):
    label = cfg.get('old_queue_label')
    if not (stopped := timer_stopped(gh, cfg, root))[0]:  # its own timed process is not frozen by taking labels off
        return stopped
    if not label:
        return none_named(gh, cfg, root, 'label', 'old queue label', 'there is nothing to freeze')
    held = [pr['number'] for pr in gh.open_prs() if label in {x.get('name') for x in pr.get('labels') or []}]
    if held:
        return False, 'the old queue still has changes labelled %s: #%s' % (label, ', #'.join(map(str, held)))
    return True, ''


def own_label_off(gh, cfg, root):
    """The factory holds its own changes while the cut-over is under way: it takes the old queue's label off them. Only
    the command and the machine pass do this; the page that reads `frozen` writes nothing."""
    label, me = cfg.get('old_queue_label'), gh.login()
    for pr in gh.open_prs() if label else []:
        if label in {x.get('name') for x in pr.get('labels') or []} and adopt.created_by_factory(pr, cfg, me, gh):
            gh.remove_label(pr['number'], label)


def finished(gh, cfg, root):
    flow = cfg.get('old_queue_workflow')
    if not (stopped := timer_stopped(gh, cfg, root))[0]:  # a timer that still runs has no last run
        return stopped
    if not flow:
        return none_named(gh, cfg, root, 'workflow', 'old queue workflow', 'there is no run to wait for')
    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
    # the old queue may run on a pull request's head, not only on main's: ask for every open head too
    heads = [main] + [(p.get('head') or {}).get('sha') for p in gh.open_prs()]
    # and every run still going, whatever its commit: the old queue may be on an earlier main or a merge-queue ref
    runs = [gh.workflow_runs(sha) for sha in [None] + [h for h in heads if h]]
    if None in runs:
        return False, 'the workflow runs could not be read, so a finished run cannot be shown'
    live = [
        r
        for rs in runs
        for r in rs
        if r.get('status') != 'completed' and flow in (r.get('name'), r.get('path', '').split('@')[0].split('/')[-1])
    ]
    return (False, 'a run of %s is still going' % flow) if live else (True, '')


def old_agents(cfg):
    """The logins of the old automation as one set: stripped, without a leading @, in lower case."""
    return {str(a).strip().lstrip('@').lower() for a in cfg.get('old_agent_accounts') or []} - {''}


def agents_stopped(gh, cfg, root):
    accounts = old_agents(cfg)
    if not accounts:
        return none_named(gh, cfg, root, 'agents', 'old agent accounts', 'there are none to stop')
    open_ = [pr['number'] for pr in old_prs(gh, cfg) if ((pr.get('user') or {}).get('login') or '').lower() in accounts]
    return (False, 'the old agents still have open changes: #%s' % ', #'.join(map(str, open_))) if open_ else (True, '')


def version_written(gh, cfg, root):
    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main']).stdout.strip()
    state = load(gh, cfg, root)
    if not state.get('version'):
        state['version'] = main  # the version is written the first time this step is checked, on GitHub
        save(gh, cfg, root, state)
    return True, 'cut-over version %s' % state['version'][:12]


def approver_rule(gh, cfg, root):
    return (True, '') if cfg.get('approval_source') == 'records' else (False, 'approval_source on main is not records')


def old_checks_off(gh, cfg, root):
    """No check the branch protection requires is one the old process added (GitHub's own list, not guessed)."""
    from sfk import flow

    try:
        prot = gh.protection(cfg['main']) or {}
    except FactoryError as e:  # cannot tell: not true, not a crash; the page says so and the next pass reads again
        return False, 'the branch protection of %s cannot be read, so it cannot be told (%s)' % (cfg['main'], e)
    checks = prot.get('required_status_checks') or {}
    required = set(checks.get('contexts') or []) | {c.get('context') for c in checks.get('checks') or []}
    own = set(flow.own_checks(dict(cfg, merge_mode='job')))  # the protection the factory sets at the hand-over
    on = {c for c in required if c and c not in own}
    return (False, 'the branch protection still requires %s' % ', '.join(sorted(on))) if on else (True, '')


def main_protected(gh, cfg, root):
    """main's branch protection is what the factory needs (the reading `doctor` takes): what is missing is named."""
    from sfk.mergejob import protection_problems

    try:
        prot = gh.protection(cfg['main'])
    except FactoryError as e:
        return False, 'the branch protection of %s cannot be read (%s)' % (cfg['main'], e)
    problems = protection_problems(prot, cfg)
    more = ' (and %d more)' % (len(problems) - 3) if len(problems) > 3 else ''
    return (False, '; '.join(problems[:3]) + more) if problems else (True, '')


def lander_set(gh, cfg, root):
    if cfg.get('lander') != 'factory':
        return False, 'lander on main is still %s' % cfg.get('lander')
    observing = cfg.get('adoption') == 'observe'
    return not observing, ('adoption on main is still observe. ' + fresh_words.observe_says()) * observing


STEPS = (
    ('the old queue is frozen: no change carries its label', frozen),
    ("the old queue's last run has finished", finished),
    ('the old agents have stopped: they have no open changes', agents_stopped),
    ('the cut-over version is written down', version_written),
    ('the approver rule is moved to records (approval_source: records)', approver_rule),
    ('the old checks are switched off in the branch protection', old_checks_off),
    ('the factory is the lander (lander: factory on main)', lander_set),
    ('main is protected the way the factory needs it', main_protected),
)


WHO = {  # who has to do each step, in words (the factory checks every one from GitHub; it never does them itself)
    frozen: 'the owner: take the old queue label off the changes it still holds',
    finished: "the owner: wait for the old queue's last run to finish",
    agents_stopped: fresh_words.stop_words(),
    version_written: 'nobody: the factory writes it down the first time it checks',
    approver_rule: 'the owner: run set-up again for approvals on the page, and merge what it proposes',
    old_checks_off: 'the owner: take the old checks out of the branch protection',
    main_protected: 'the owner: run protect so main is protected the way the factory needs it',
    lander_set: 'the owner: run set-up again for the factory to land changes, and merge what it proposes',
}

UNREADABLE, AT_STEP = fresh_words.CUTOVER_UNREADABLE, fresh_words.CUTOVER_AT_STEP


def under_way(gh, cfg, root):
    """Steps done while the cut-over is under way (some, not all); -1: unreadable, read as under way; else 0."""
    try:
        done = len(load(gh, cfg, root)['done'])
    except FactoryError:
        return -1 if record_problem(gh, cfg, root) else 0
    return done if 0 < done < len(STEPS) else 0


def awaiting_start(gh, cfg, root):
    """True from the moment adoption is recorded until the first step is done: the owner is told the first step."""
    from sfk.mergejob import lander_on_main

    try:
        started = load(gh, cfg, root)['done']
    except FactoryError:
        return False
    recorded = bool(tasks.show(root, 'refs/remotes/origin/' + cfg['main'], adopt.AS_IS))
    return not started and recorded and lander_on_main(cfg, root) == 'old'


def settings_pr(gh):
    """The number of the open settings pull request (the one set-up and the cut-over open), or 0."""
    from onboarding.publish import BRANCH

    return next((p['number'] for p in gh.open_prs() if ((p.get('head') or {}).get('ref') or '').startswith(BRANCH)), 0)


def kit_lands(cfg, root):
    """True when the factory lands (main is protected its way, so nobody merges by hand): the kit's own settings change
    then lands on the owner's approval, a record pressed on the page or a GitHub review of its exact version."""
    from sfk.mergejob import lander_on_main

    return cfg.get('merge_mode') == 'job' and lander_on_main(cfg, root) == 'factory'


def settings_words(gh, n):
    """What the owner does with settings change #n: merge it, or (GitHub says it conflicts: a hand edit of the file
    since) run the cut-over again, which closes it and opens a new one."""
    try:
        conflicts = gh.pr(n).get('mergeable') is False
    except FactoryError:
        conflicts = False  # cannot tell: the usual words
    if conflicts:
        return 'the settings change #%d conflicts with main: run the cut-over command again, it opens a new one' % n
    return 'merge the settings change #%d' % n


def steps_in_words(gh, cfg, root):
    """One owner line while the cut-over is under way: done, next and who does it, what is held."""
    done = under_way(gh, cfg, root)
    if done < 1 and not awaiting_start(gh, cfg, root):
        return ''
    text, check = STEPS[done]
    held = held_changes(gh, cfg)
    why = check(gh, cfg, root)[1]  # what holds it, by name: a timed workflow, the labelled changes
    return 'The cut-over is at step %d of %d. Done: %s. Next: %s (%s). %s%s' % (
        done + 1,
        len(STEPS),
        '; '.join(t for t, _ in STEPS[:done]) or 'nothing yet',
        text,
        'the owner: ' + settings_words(gh, settings_pr(gh)) if check is lander_set and settings_pr(gh) else WHO[check],
        ('Held until it ends: %s.' % ', '.join('#%d' % n for n in held)) if held else 'No change is held.',
        ' Not yet: %s.' % why if why else '',
    )


HELD_MARKS = ('ready; lands after the cut-over', 'held: ')


def merge_marks(gh, cfg):
    """[(pull request number, the machine's factory/merge mark)], read by the machine's account only."""
    return [
        (pr['number'], st)
        for pr in gh.open_prs()
        for st in [release.status_of(gh, (pr.get('head') or {}).get('sha'), 'factory/merge', cfg)]
        if st and not fresh_duties.own_spec(pr, adopt.accounts(cfg))  # the factory's own spec change is not held
    ]


def held_changes(gh, cfg):
    """The numbers of the approved changes that wait for the cut-over to end."""
    return sorted(n for n, st in merge_marks(gh, cfg) if (st.get('description') or '').startswith(HELD_MARKS))


def record_problem(gh, cfg, root):
    """'' when there is no record or it can be read; else why the record on the page issue cannot be read."""
    try:
        n = marks.page.page_issue(root, cfg)
    except FactoryError:
        return ''
    for c in gh.comments(n):
        body = c.get('body') or ''
        if body.startswith(MARK) and ((c.get('user') or {}).get('login') or '').lower() in makers(cfg):
            try:
                state = json.loads(body[len(MARK) :].split(' -->')[0])
            except ValueError:
                return 'the mark in the comment is not valid JSON'
            if not isinstance(state, dict) or not isinstance(state.get('done', []), list):
                return 'the mark in the comment does not hold a list of done steps'
            return ''
    return ''


def load(gh, cfg, root):
    """The checklist as it stands, from the mark on the page issue: a second computer sees the same state."""
    bad = record_problem(gh, cfg, root)
    if bad:  # never read as "not started": that would hand changes to a queue that is frozen
        raise FactoryError('the cut-over record on the page issue is unreadable: %s' % bad)
    try:
        _, _, state = marks.find(gh, cfg, root, MARK, makers(cfg))
    except FactoryError:
        raise FactoryError(
            'the cut-over keeps its record on the page issue, and set-up has not recorded it: run set-up again'
        ) from None
    done = state.get('done')
    return dict(state, done=done if isinstance(done, list) else [])


def save(gh, cfg, root, state):
    note = 'The cut-over checklist (kept by the factory): %d of %d steps done.' % (len(state['done']), len(STEPS))
    marks.write(gh, cfg, root, MARK, state, note, makers(cfg))


def hold_reason(gh, cfg, root):
    """Why an approved change is held, not handed to the old queue ('' when it may be); unreadable fails closed."""
    try:
        done = len(load(gh, cfg, root)['done'])
    except FactoryError as e:
        return 'the cut-over record cannot be read (%s)' % e
    return 'the cut-over is in progress and the old queue is frozen' if 0 < done < len(STEPS) else ''


def in_progress(gh, cfg, root):
    """The sentence while the cut-over is under way, else '': the factory's queue opens nothing then."""
    done = under_way(gh, cfg, root)
    return UNREADABLE % record_problem(gh, cfg, root) if done < 0 else AT_STEP % (done + 1) if done else ''


def lapsed(gh, cfg, root, done):
    """[(step number, text, why)] of the first `done` steps that are not true any more (writing the version is not
    something that can stop being true)."""
    return [
        (i + 1, text, why)
        for i, (text, check) in enumerate(STEPS[:done])
        for ok, why in [(True, '') if check is version_written else check(gh, cfg, root)]
        if not ok
    ]


@kept
def regressions(gh, cfg, root):
    """Page lines for the steps already done that are not true any more (while the cut-over is under way)."""
    from sfk.mergejob import rules_config

    try:
        cfg = rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)  # settings as they are on main
    except FactoryError:
        return []
    done = under_way(gh, cfg, root)
    return (
        ['Cut-over step %d is not true any more: %s (%s)' % x for x in lapsed(gh, cfg, root, done)] if done > 0 else []
    )


def back(gh, cfg, root, out=print, builder=None):
    """`cutover --back`: undo the checklist (the settings on main are a person's to change); the page says so. While
    main says the factory lands, the settings change that undoes it is opened (again, every time: the page names it)."""
    from sfk.mergejob import lander_on_main

    try:
        before = len(load(gh, cfg, root)['done'])
    except FactoryError:
        before = 0  # an unreadable record is replaced: the checklist starts again either way
    save(gh, cfg, root, {'done': [], 'back': fmt(now()), 'was_at': before})
    if builder is not None and lander_on_main(cfg, root) == 'factory':  # the factory lands (checklist finished or not)
        adopt.write_settings(cfg, root, builder, {'lander': 'old', 'adoption': 'observe'}, out)
    out('cutover: undone: %d of %d steps were done; every step is to be checked again' % (before, len(STEPS)))
    out(WAY_BACK)
    return 0


def undone_note(gh, cfg, root):
    """The page line after `cutover --back`, while the checklist has not started again ('' otherwise)."""
    try:
        _, _, state = marks.find(gh, cfg, root, MARK, makers(cfg))
    except FactoryError:
        return ''
    if not state.get('back') or state.get('done'):
        return ''
    from sfk.mergejob import lander_on_main

    if lander_on_main(cfg, root) != 'old':  # what the page says is what the next pass does
        n = settings_pr(gh)
        where = 'on this page' if cfg.get('approval_source') == 'records' else 'on GitHub, as a review'
        fix = (
            ('approve the settings change #%d %s: the factory lands it' % (n, where))
            if n and kit_lands(cfg, root)
            else 'merge the settings change #%d' % n
            if n
            else 'undo the cut-over again: it opens the settings change to merge'
        )
        return 'The cut-over was undone at %s, but the factory still lands: %s' % (state['back'], fix)
    try:
        prot = gh.protection(cfg['main']) or {}
    except FactoryError:  # cannot tell: the way back says nothing about the old checks
        prot = {}
    checks = (prot.get('required_status_checks') or {}).get('contexts') or []
    back = " (put the old checks back in main's protection first: it requires the factory's)" * any(
        c.startswith('factory/') for c in checks
    )
    said = 'The cut-over was undone at %s: the old process lands again until every step is checked again%s'
    left = settings_pr(gh)  # step 7's change is still open: a later merge makes the factory the lander again
    return said % (
        state['back'],
        back + ' (the settings change #%d from step 7 is still open: close it)' % left * bool(left),
    )


SETTINGS = 'these settings on main'
GONE = {'old_queue_label': '', 'old_queue_workflow': '', 'old_agent_accounts': [], 'old_queue_handover': False}
OLD_SETTINGS = tuple(GONE)


def leftovers(gh, cfg, root):
    """[(what, what to do)] of the old process still around once the cut-over is complete: its open pull requests, its
    workflow, its label and its settings."""
    if not adopt.cut_over(gh, cfg, root):
        return []
    found, ref = [], 'refs/remotes/origin/' + cfg['main']
    try:  # a pull request is the old process's only if it was open, and not the factory's, when adoption was recorded
        facts = json.loads(tasks.show(root, ref, adopt.AS_IS) or '{}')
        then = {x['number'] for x in facts.get('open_pull_requests') or [] if not x.get('ours')}
    except (ValueError, TypeError, KeyError, AttributeError):
        then = set()
    agents = old_agents(cfg)
    for pr in sorted(old_prs(gh, cfg), key=lambda p: p['number']):  # also what an old agent opened since adoption
        who = (pr.get('user') or {}).get('login') or 'someone'
        if pr['number'] in then or who.lower() in agents:
            todo = 'nobody lands it: on GitHub you can close it if you wish'
            if cfg.get('merge_mode') == 'job':  # main is protected for the factory: nobody merges it by hand
                todo = 'nobody lands it: on GitHub you can close it, or its author can open the work again as a card'
            found.append(('pull request #%d by %s' % (pr['number'], who), todo))
    flow = cfg.get('old_queue_workflow')
    for f in git(root, 'ls-tree', '-r', '--name-only', ref, '.github/workflows', check=False).stdout.split() * bool(
        flow
    ):
        body = git(root, 'show', '%s:%s' % (ref, f), check=False).stdout
        names = {x.strip().replace("'", '').replace('"', '') for x in body.splitlines()}
        if f.endswith('/' + flow) or 'name: ' + flow in names:
            found.append(
                ('the workflow %s' % flow, 'it only runs the old queue: on GitHub you can remove it if you wish')
            )
    if cfg.get('old_queue_label'):
        found.append(
            ('the label %s' % cfg['old_queue_label'], 'nothing reads it now: on GitHub you can delete it if you wish')
        )
    left = [k for k in OLD_SETTINGS if cfg.get(k) not in (None, '', [], False)]
    if left:
        found.append(('%s: %s' % (SETTINGS, ', '.join(left)), 'ask for a settings change that removes them'))
    return found


def leftover_line(gh, cfg, root):
    """The page line about what is left of the old process ('' when nothing is)."""
    left = leftovers(gh, cfg, root)
    if not left:
        return ''
    more = ' (and %d more)' % (len(left) - 3) if len(left) > 3 else ''
    shown = '; '.join('%s: %s' % x for x in left[:3])
    return 'The old process is not gone: %d left. %s%s. None of this does harm while the old queue is frozen' % (
        len(left),
        shown,
        more,
    )


def held_notes(gh, cfg, root):
    """The page's cut-over lines: the steps in words, what is held and for how long, what the old process left."""
    bad = record_problem(gh, cfg, root)
    if bad:
        return [UNREADABLE % bad]
    notes = [x for x in (undone_note(gh, cfg, root), steps_in_words(gh, cfg, root), leftover_line(gh, cfg, root)) if x]
    notes += fresh_duties.page_lines(root, cfg)
    limit, late, ready = float(cfg.get('cutover_deadline_minutes', 120)) * 60, [], 0
    for _, st in merge_marks(gh, cfg):
        text, since = st.get('description') or '', st.get('created_at')
        ready += text.startswith('ready; lands after the cut-over')
        if text.startswith('held: ') and since:
            began = datetime.strptime(since, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
            if (now() - began).total_seconds() > limit:
                late.append(since)
    if cfg.get('lander') == 'old' and cfg.get('old_queue_handover') and not cfg.get('old_queue_label'):
        notes.append(
            'the old queue hand-over is on but its label is not named: approved changes wait. '
            'Run set-up again and name the label'
        )
    if ready:
        notes.append('%d approved change%s ready; lands after the cut-over' % (ready, '' if ready == 1 else 's'))
    if late:
        n, at = len(late), len(load(gh, cfg, root)['done']) + 1
        notes.append('%d change%s held: the cut-over is at step %d since %s' % (n, 's'[: n != 1], at, min(late)))
    if step := in_progress(gh, cfg, root):
        notes.append(step)
    return notes


@kept
def run(gh, cfg, root, step=None, out=print, builder=None, through=False, said=False):
    """Check the next step, refusing to skip one; settings are read as on main. Returns the steps done."""
    from sfk.mergejob import rules_config

    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % ((cfg['main'],) * 2), check=False)
    cfg = rules_config(root, 'refs/remotes/origin/' + cfg['main'], cfg)
    state = load(gh, cfg, root)
    done = len(state['done'])
    if done == 0:
        out(WAY_BACK)
        said = True  # a refusal below does not say it a second time
    if step is not None and step > done + 1:
        raise FactoryError('step %d cannot be checked: step %d is not true yet. %s' % (step, done + 1, WAY_BACK))
    if step is not None and 0 < step <= done:  # a step already done: say whether it still holds, check no other
        text, check = STEPS[step - 1]
        ok, why = check(gh, cfg, root)
        out(
            'cutover: step %d %s: %s%s'
            % (step, 'is still true' if ok else 'is not true any more', text, '' if ok else ' (%s)' % why)
        )
        return done
    if done == len(STEPS):
        out('cutover: every step is done; the factory lands changes')
        if builder is not None and any(x[0].startswith(SETTINGS) for x in leftovers(gh, cfg, root)):
            adopt.write_settings(cfg, root, builder, GONE, out)  # the settings change that retires the old settings
        return done
    own_label_off(gh, cfg, root)
    for number, before, why in lapsed(gh, cfg, root, done)[:1]:  # what was true earlier must still be, before the next
        said or out(WAY_BACK)
        out('cutover: step %d is not true any more: %s (%s); fix it first' % (number, before, why))
        return done
    text, check = STEPS[done]
    ok, why = check(gh, cfg, root)
    if not ok:
        said or out(WAY_BACK)  # first, as at the start: the last line stays the refusal
        out('cutover: step %d is not true yet: %s (%s)' % (done + 1, text, why))
        if check is lander_set and builder is not None:  # the last step is a settings change: the owner merges it
            adopt.write_settings(cfg, root, builder, {'lander': 'factory', 'adoption': 'enforce'}, out)
        return done
    state = load(gh, cfg, root)  # a step may have written to the mark (the version)
    state['done'].append({'step': done + 1, 'at': fmt(now())})
    save(gh, cfg, root, state)
    out('cutover: step %d done: %s%s' % (done + 1, text, ' (%s)' % why if why else ''))
    return run(gh, cfg, root, None, out, builder, through, said) if through and step is None else done + 1
