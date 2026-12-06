"""factory page: the one writer of the status page. It computes every open card with the same `facts` and `decide`
the loop uses (with the manifest on main and carried approvals), adds what landed from `Task:` lines on main, and
writes one JSON file and one page body. The body is at most POST_LIMIT characters, carries no names, local paths,
hosts or emails (anything the leak patterns would catch is withheld) and never mentions a person; what waits for the
owner comes first, so a cut loses the least important lines. The issue it edits is named by `page_issue` in the
config on main, never found by its author or label. It writes only when the content changed."""

import hashlib
import json
import re
from pathlib import Path

from adoption import adopt
from chatstart import filesafe
from codemap import ownerwords
from freshstart import standing as freshstanding
from freshstart import words as freshwords
from inbox import confirm as inbox_confirm
from inbox import pagelines as inbox_lines
from infra import page as infra_page
from management import controls, pagewords
from onboarding import hiddenwords
from reporting import beside, health, heartbeat, pressedwords, queuewords, report_wave, settingswords
from reporting.pagesays import (
    _short,
    adopt_findings,
    adopt_matters,
    approval_mark,
    first_items,
    machine_time,
    main_failing,
    plan_waits,
    progress,
    protection_notes,
    reviewer_rule,
    risky_note,
    unstable_gate,
)
from reviewing import followup

from . import (
    approvals,
    decisions,
    evidence,
    flow,
    fullrun,
    gates,
    leaks,
    lost,
    notes,
    pack,
    release,
    runner,
    tasks,
    words,
)
from .common import FactoryError, SettingsRefused, git, made_by, makers, now, one_pass
from .leaks import safe

MARK = '<!-- factory-page -->'
STALE_HOURS = 6
PAGE_FILE = '.factory/page.json'  # what the machine writes of the page on this computer
OTHER_KINDS = (
    'inbox',
    'infra',
    'release',
    'halt',
    'hold',
    'goal',
    'finding',
    'merged',
    'main',
    'settings',
    'control',
)  # items that are not cards: the issue lists them
FINISHED_STAGES = (
    'done',
    'landed',
    'closed',
)  # 'unverified' (labelled done, not on main) is not finished: it shows as waiting


def freshness(root, cfg):
    """Each spec file's last commit on main against main's last product change. Stale when the product moved more
    than STALE_HOURS after the spec last changed. Returns (rows, last product change time)."""
    main = 'refs/remotes/origin/' + cfg['main']
    log = git(root, 'log', main, '--first-parent', '--format=@%ct', '--name-only', '-n', '400').stdout
    product, stamp = None, None
    for ln in log.splitlines():
        if ln.startswith('@'):
            stamp = int(ln[1:])
        elif ln.strip() and health.is_product(ln.strip()):
            product = stamp
            break
    out = []
    for path in cfg.get('spec_files') or []:
        r = git(root, 'log', '-1', '--format=%ct', main, '--', path, check=False)
        t = int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
        stale = t is None or (product is not None and product - t > STALE_HOURS * 3600)
        out.append({'path': path, 'at': t, 'stale': stale})
    return out, product


def page_issue(root, cfg):
    """The number of the issue the page is written to, from the config on main."""
    raw = tasks.show(root, 'refs/remotes/origin/' + cfg['main'], '.factory/config.json')
    try:
        n = (json.loads(raw) if raw else {}).get('page_issue')
    except (ValueError, AttributeError):  # garbled or not an object: not a missing page; say what is wrong
        raise SettingsRefused(
            'the settings on main are not valid JSON, or not an object: undo the settings change that broke them'
        ) from None
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise FactoryError(
            "the page's issue is not recorded on main: run set-up again, answer y to 'Send the settings to GitHub "
            "now', then merge the settings pull request it opens"
        )
    return n


def checks_class(gh, cfg, head):
    """Who stands behind the checks on a head: `machine` (the factory's own statuses, from its runner or merge
    account) or `none`. Anyone else's status counts for nothing."""
    if not head:
        return 'none'
    machine = any(
        str(s.get('context', '')).startswith('factory/')
        and ((s.get('creator') or {}).get('login') or '').lower() in makers(cfg)
        for s in gh.statuses(head) or []
    )
    return 'machine' if machine else 'none'


def grader_words(gh, cfg, head):
    """What the merge job said of a head it refused: its newest failed grade status without the framing ('' if none)."""
    bad = (s for s in made_by(gh, head, flow.GRADER, makers(cfg)) if s.get('state') in ('failure', 'error'))
    return re.sub(r'^#\d+ (?:grade failed|\S+ [0-9a-f]{12,40}): ', '', next(bad, {}).get('description') or '')


def unstable(gh, cfg, head):
    """What the machine said about a head whose grade failed once and passed once ('' when it said nothing)."""
    return next((s.get('description') or '' for s in made_by(gh, head, flow.UNSTABLE, makers(cfg))), '') if head else ''


def cards(root, cfg, gh, landed):
    """One row per card. A card is done only when its `Task:` line is on main, whatever its label says. The card's
    state is read by the runner's account (`accounts.runner`), never by whoever runs the page; with none set the
    state is not read at all and the page says so."""
    me = cfg['accounts'].get('runner') or ''
    on_main, manifest = runner.manifest_on_main(root, cfg), runner.manifest_reader(root, cfg)
    carried, owner = runner.carry_reader(root, gh, cfg), approvals.reader(root, cfg)
    reqs, consumed = runner.reqs_reader(root, cfg), runner.consumed_reader(root, cfg)  # as the runner reads a card
    working = release.shown_working(gh, cfg, root, landed)  # None: no staging is set, so a landing is done
    rows = []
    listed = list(adopt.cards(gh, cfg, gh.issues_all(cfg['label']), root))
    side_holds = runner.held_sides(gh, cfg, me, [i for i in listed if i.get('state') != 'closed']) if me else {}
    for issue in listed:
        n, title = issue['number'], issue.get('title', '')
        row = {
            'n': n,
            'title': title,
            'stage': flow.stage_of(issue),
            'owner': False,
            'blocker': '',
            'recut': '',
            'verdict': '',
            'unproven': '',
            'plan_id': (re.search(r'^Wave task: \S+/(\S+)\s*$', issue.get('body') or '', re.M) or [None, ''])[1],
        }
        if (mine := {flow.task_id(n) + k for k in ('', '.p', '.l')}) & set(landed):  # its change, plan or lessons
            if working is None or mine & set(working):
                row.update(stage='done')
            else:  # landed is not done: done is working in staging
                row.update(stage='landed', blocker='landed, not yet shown working in staging')
        elif issue.get('state') == 'closed':
            claimed = row['stage'] == 'done' or 'stage/done' in flow.label_names(issue)
            row.update(
                stage='unverified' if claimed else 'closed', blocker='labelled done but not on main' if claimed else ''
            )
        elif not me:  # no runner account: what the card waits for cannot be read, and is not guessed
            rows.append(row)
            continue
        else:
            try:
                f = flow.facts(gh, cfg, issue, me, on_main, manifest, carried, reqs, owner, consumed)
                d = flow.decide(f, cfg)
            except FactoryError as e:
                row.update(blocker='could not be read: %s' % e, owner=True)
                rows.append(row)
                continue
            st = f['state']
            human = d['stage'] == 'human' or f['stage'] == 'human'
            row.update(
                stage=f['stage'],
                owner=human,
                blocker=(d['note'] if human else '') or (flow.park_reason(st, n, cfg) if human else ''),
                holder=d['run'] or ('a person' if human else 'the loop'),
                kind=('kind ' + f['kind']) if f['kind'] else '',
                attempts='attempts spec %d/%d, build %d/%d'
                % (
                    st.get('spec_fails', 0),
                    flow.kind_cfg(f['kind'], cfg)['max_failures'] + st.get('spec_more', 0) + bool(st.get('other_spec')),
                    st.get('fails', 0),
                    flow.kind_cfg(f['kind'], cfg)['max_failures'] + st.get('more', 0) + bool(st.get('other_build')),
                ),
                wait=flow.waiting_text(st)
                or (runner.side_wait_text(side_holds, runner.run_side(cfg, d)) if d['run'] else ''),
                updated=st.get('updated', ''),
                refused=st.get('refused', ''),
                recut=flow.recut_answer(f),
                checks='checks %s (%s)' % (f['checks'], checks_class(gh, cfg, (f['active'] or {}).get('head'))),
                unstable=unstable(gh, cfg, (f['active'] or {}).get('head')),
                verdict=' · '.join(
                    x for x in (flow.verdict_words(f, cfg), followup.line(st.get('advisory_card'))) if x
                ),
                unproven=(f['active'] or {}).get('unproven') or '',
                beside=beside.said(gh, cfg, me, notes.task_paths(f, issue)) if f['stage'] in ('spec', 'build') else '',
            )
            kind, version = flow.owner_wait(f, d)
            if kind == 'merge' and f['spec_landed'] and f['pr']:  # cleared: only the owner is missing
                need, _ = flow.review_need(f, cfg, False)
                row.update(cleared=True, version=version or f['pr']['head'], risky='' in need or len(need) == 2)
            if f['checks'] == 'fail' and not human and not f.get('is_plan') and (f.get('active') or {}).get('head'):
                bad = evidence.outside_failures(gh, f['active']['head'])
                if bad:
                    said = '; '.join('%s: %s' % (name, line[:100] or 'no reason given') for name, line in bad[:3])
                    row['blocker'] = words.say(
                        "The project's own checks failed on this change (%s)" % said,
                        'The change cannot land until they pass, and the builder is told the same lines',
                        'Nothing to do unless it keeps failing; then look at the check named',
                    )
            if f.get('is_plan') and f['checks'] == 'fail' and not human:
                said = f.get('fail_text') or grader_words(
                    gh, cfg, f['active']['head']
                )  # the line, else the merge job's own
                why = ' '.join(str(said or 'the grade failed').split())[:200]
                row['blocker'] = words.say(
                    'The check of the plan failed: %s' % why,
                    'The plan cannot land until its check passes',
                    'Change the plan files as that line says, and the check runs again',
                )
            if human:
                row.update(offer(f, d, cfg))
                row['plan_items'] = plan_items(f, d, cfg)
            if f['is_plan'] and (f['plan_pr'] or {}).get('state') == 'open':
                row['plan_pr_n'] = f['plan_pr'].get(
                    'number'
                )  # the blank form is not the whole story: a plan is written
                if row.get('owner') or row.get('cleared'):  # the one screen the owner reads before approving
                    from . import plan  # plan imports the queue, which imports this page

                    row['screen'] = (
                        plan.screen(root, cfg, f['plan_pr'], flow.plan_branch(n))
                        if f['plan_kind'] == 'plan'
                        else pack.screen(root, cfg, f['plan_pr'], flow.lessons_branch(n))  # [] for lessons
                    )
            if row.get('owner') and row.get('version'):
                row['since'] = waiting_since(gh, n, me, row['version'])
            if (
                row.get('owner')
                and 'approve' in (row.get('values') or ())
                and owner(row.get('item') or approvals.item('card', n), row.get('version', ''))
            ):  # the owner approved this exact version: one state, shown once, as the card says
                row.update(
                    values=['hold'], labels={'hold': 'Take my approval back'}, sentence=pagewords.APPROVED_SENTENCE
                )
            held = approvals.hold_of(root, cfg, row.get('item') or approvals.item('card', n), row.get('version', ''))
            for pi in row.get('plan_items') or []:  # a hold on the plan's own item
                held = held or approvals.hold_of(root, cfg, pi['item'], pi['version'])
            if held and (row.get('owner') or row.get('cleared')):  # the owner said hold: not an item until it runs out
                row.update(
                    owner=False,
                    cleared=False,
                    blocker='held by the owner since %s; it is listed again after %s hours'
                    % (held, cfg['hold_deadline_hours']),
                )
            since = st.get('gate_since')
            if (
                since
                and not row['blocker']
                and (now() - flow._time(since)).total_seconds() > 60 * cfg.get('gate_deadline_minutes', 60)
            ):
                row['blocker'] = 'waiting for its checks since %s: %s' % (since, st.get('gate_why') or 'no result yet')
            if f['stage'] == 'done':  # a label anyone can set: done only when the Task: line is on main
                row.update(stage='unverified', blocker='labelled done but not on main')
        rows.append(row)
    return rows


def parked_values(st):
    """The choices `runner.release` will accept for a parked card, from the card's own state. A plan's `accept` is the
    owner's record on the plan's own item, offered there (`plan_items`), not on the card."""
    return [
        v
        for v in flow.allowed_choices(st)
        if v != 'accept' or st.get('parked_why') in ('advisory', 'inherited', 'readback')
    ]


def plan_items(f, d, cfg):
    """The items a plan or lessons pull request waiting for the owner is offered under: `plan/<pull request number>`
    (`lessons/<n>`) with the pull request's exact head as the version, the one name the merge job reads. A clean plan
    takes approve and hold; a plan with the checker's questions open takes hold, and accept only for a plan and only
    with the owner's records (under `review` the merge job cannot honour it)."""
    pp = f.get('plan_pr')
    if not f.get('is_plan') or not pp or pp.get('state') != 'open':
        return []
    st = f['state']
    waiting = d.get('waiting') or st.get('waiting')
    records = (cfg or {}).get('approval_source') == 'records'
    if waiting == 'merge':
        values, why = ['approve', 'hold'], 'merge'
    elif waiting == 'questions' or st.get('parked_why') == 'plan':
        values = ['hold'] + (['accept'] if f['plan_kind'] == 'plan' and records else [])
        why = 'questions'
    else:
        return []
    item = {'item': approvals.item(f['plan_kind'], pp['number']), 'version': pp['head'], 'values': values}
    said = pagewords.PLAN_SENTENCE[why if why == 'merge' or 'accept' in values else 'held']
    if f.get('notes') and why == 'merge':
        said = pagewords.NOTES_SENTENCE % f['notes']
    if f.get('pack') and why == 'merge':
        said = pagewords.PACK_SENTENCE % f['pack'] + pagewords.PACK_PROVED * ('server' in f['pack'])
    return [dict(item, sentence=said + (' ' + pagewords.press_sentence(cfg, item) if records else ''))]


def waiting_since(gh, n, me, version):
    """When the card began to wait for the owner at exactly this version: the first of the runner's own state comments
    that names it ('' when none does)."""
    for c in gh.comments(n):
        if ((c.get('user') or {}).get('login') or '').lower() != me.lower():
            continue
        m = flow.STATE_RE.search(c.get('body') or '')
        try:
            st = json.loads(m.group(1)) if m else {}
        except ValueError:
            st = {}
        if st.get('waiting_head') == version or (st.get('parked') and decisions.version_of(n, st) == version):
            return c.get('created_at') or ''
    return ''


def offer(f, d, cfg=None):
    """What the owner may decide on a card that waits for a person: the exact version, the values it offers and what
    each does. The card's own state is read as well as this pass's decision, because a card that is already waiting
    gets a bare 'human' decision. {} when no exact version is known, so the card is not offered for a decision. A
    parked card with no pull request is versioned by its state, so a change in that state voids a pending press."""
    st = f['state']
    waiting = d.get('waiting') or st.get('waiting')
    head = d.get('waiting_head') or st.get('waiting_head') or (f['active'] or {}).get('head') or ''
    if f.get('is_plan') and f.get('plan_pr'):  # a plan is decided on its own item, `plan_items`
        parked = (
            {'version': decisions.version_of(f['number'], st), 'values': parked_values(st)} if st.get('parked') else {}
        )
        if parked:
            parked['sentence'] = 'Choose: %s.' % '; '.join(pagewords.CHOICE_WORDS[v] for v in parked['values'])
        return parked
    if waiting == 'merge' and head:
        sp = f.get(
            'spec_pr'
        )  # the item is named by the task id of the pull request that carries `head` (spec: `<n>.s`)
        this = {
            'item': flow.card_item_for(f['number'], bool(sp and sp.get('state') == 'open' and sp.get('head') == head)),
            'version': head,
            'values': ['approve', 'hold'],
        }
        return {
            'item': this['item'],
            'version': head,
            'values': ['approve', 'hold'],
            'press': pagewords.press_sentence(cfg or {}, this),
            'sentence': 'Approving lets this exact version land on main; holding keeps it from landing. '
            + (
                pagewords.press_sentence(cfg or {}, this)
                if (cfg or {}).get('approval_source') == 'records'
                else 'Without buttons, approve the pull request on GitHub.'
            ),
        }
    # only once the runner has parked it: before, a press would be on a state that the park then changes
    if st.get('parked'):
        version = decisions.version_of(f['number'], st)  # always the state: a press voids once the park changes
        values = parked_values(st)
        this = {'item': approvals.item('card', f['number']), 'version': version, 'values': values}
        return {
            'version': version,
            'values': values,
            'press': pagewords.press_sentence(cfg or {}, this),
            'sentence': '%s Choose: %s.'  # how to press first: a long list of choices never cuts the command
            % (pagewords.press_sentence(cfg or {}, this), '; '.join(pagewords.choice_word(v, st) for v in values)),
        }
    return {}


def owner_count(rows, extra=0):
    """How many things wait for the owner: open cards (a plan or lessons change is a card), and `extra` more (releases
    and halts). The queue stops opening cards when this reaches `owner_items_max`."""
    return extra + sum(1 for x in rows if x['owner'] and x['stage'] not in FINISHED_STAGES)


def owner_load(root, cfg, gh, rows):
    """`owner_count` with everything the owner is asked to decide: cards, plans, lessons, releases and choices."""
    extra = len(release.release_items(gh, cfg, root)) + len(decisions.halt_items(root, cfg))
    return owner_count(rows, extra + len(infra_page.items(gh, cfg, root)))  # a plan waiting for its yes counts too


ASIDE = 'The factory carries on, but this needs a look'
LOOK = 'Open what it names, then refresh the page'
NAMELESS = 'Run `factory doctor` for the full list, then refresh the page'  # for a warning that names nothing to open


def looked_at(text):
    """A warning with its three sentences; the closing one says to open what it names only when it names something."""
    names = re.search(r'`|#\d|\w/\w|\.\w{2,4}\b|\(\w+\.\w+\)', text)
    return words.three(text, ASIDE, LOOK if names else NAMELESS)


def waiting_items(rows):
    """The page's items for the owner: a card that waits for a person AND has an exact version, and a plan or lessons
    pull request under its own item (`plan/<n>`). Nothing else."""
    out = []
    for x in sorted(rows, key=lambda r: r['n']):
        if x.get('owner') and x.get('version') and x.get('values') and not x.get('plan_items'):  # a plan: its own item
            out.append(
                {
                    'item': x.get('item') or approvals.item('card', x['n']),
                    'title': x['title'],
                    'version': x['version'],
                    'values': list(x['values']),
                    'sentence': x.get('sentence', ''),
                    'since': x.get('since', ''),
                    **({'labels': x['labels']} if x.get('labels') else {}),
                }
            )
        for pi in x.get('plan_items') or []:
            if x.get('owner'):
                out.append(
                    dict(
                        pi,
                        title=x['title'],
                        since=x.get('since', ''),
                        **({'screen': x['screen']} if x.get('screen') else {}),
                    )
                )
    return out


def batch_item(rows, cfg):
    """`batch/plain`: one item approving every plain cleared card together, each for its exact version (only with
    buttons and two or more such cards; risky ones never). Its version digests the list: any change is a new batch."""
    if not approve_url(cfg):
        return []
    members = [
        {'item': x['item'], 'version': x['version'], 'title': x['title']}
        for x in sorted(rows, key=lambda r: r['n'])
        if x.get('cleared')
        and not x['risky']
        and x.get('owner')
        and x.get('item')
        and x.get('version')
        and 'approve' in (x.get('values') or ())
    ]
    if len(members) < 2:
        return []
    digest = hashlib.sha256('\n'.join('%s@%s' % (m['item'], m['version']) for m in members).encode()).hexdigest()[:40]
    return [
        {
            'item': approvals.item('batch', 'plain'),
            'title': 'Approve %d plain changes together' % len(members),
            'version': digest,
            'values': ['approve'],
            'members': [{'item': m['item'], 'version': m['version']} for m in members],
            'sentence': 'Approves each of these exactly as it is now, and nothing else: %s. Risky changes are decided '
            'one by one.' % '; '.join(m['title'].replace('`', "'") for m in members),
        }
    ]


@one_pass
def compute(root, cfg, gh, readings=None, notes=()):
    """(page body, data) for the main version as fetched now."""
    main = cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main))
    sha = git(root, 'rev-parse', 'refs/remotes/origin/' + main).stdout.strip()
    landed = adopt.landed(gh, cfg, root, sha)
    rows = cards(root, cfg, gh, landed)
    done, total, how = progress(root, cfg, rows)
    from . import plan  # imports the queue, which imports this page: so it waits until it is used

    by_requirement = plan.requirement_progress(root, cfg, gh, landed)
    if by_requirement:  # the plan names the product's requirements: progress is how many are served
        done, total, how = by_requirement
    r = readings if readings is not None else health.readings(root, main, gh, cfg)
    roadblocks = [  # each roadblock is three plain sentences: what happened, what it means, what to do
        words.say(
            'A health measure is over its limit (%s: %s)' % (k, _short(r.get(k))),
            'Left alone it keeps getting worse',
            'Look at the health report and fix it, or raise the limit on purpose',
        )
        for k in r.get('failing', [])
        if k != 'merge_job_halted'  # the halted lander is an item with a choice, not a measure over its limit
    ]
    roadblocks += [
        words.say(
            'Card #%d is held at %s: %s' % (x['n'], x['stage'], x['blocker']),
            'It carries on by itself when that clears',
            'If it waits past its deadline this page offers you to try it again or drop it',
        )
        for x in rows
        if x['blocker'] and not x['owner']
    ]
    roadblocks += adopt_findings(root, sha, landed) + protection_notes(gh, cfg)
    roadblocks += [
        words.say(
            'A file of a pack is not used: %s' % t,
            'No agent is given it, and nothing it says applies',
            'Change the pack through a pack change, or ask for the file to be made smaller or free of secrets',
        )
        for t in pack.main_problems(root, cfg)
    ]

    folder = hiddenwords.folder_report(cfg) if cfg.get('checks_on') == 'machine' else None
    if folder and not folder[0]:  # once, not once per change: what to do, and where
        roadblocks.append(
            words.say(
                'The checks machine has no folder for hidden checks',
                'Until it exists no change that adds or fixes behaviour is graded: each shows "not run"',
                'On the checks machine run python3 $KIT/scripts/factory.py hidden init (a new machine does it itself)',
            )
        )
    roadblocks += [
        words.three(note, 'The factory carries on, but this needs a look', 'Open what it names, then refresh the page')
        for note in notes
    ]
    since = gates.main_failing_since(gh, cfg, sha)  # main failing its own tests, in either mode
    from . import queue  # the queue reads the page's cards, so this import waits until it is used

    load = owner_load(root, cfg, gh, rows)
    stopped = (
        words.say(
            '%d items are waiting for you' % load,
            'The queue opens nothing more until some are decided',
            'Approve, hold or drop the items at the top of this page',
        )
        if load >= cfg['owner_items_max']
        else ''
    )
    risky = risky_note(cfg, rows)
    first = first_items(
        gh, cfg, root, since, stopped, queuewords.refusals(root, cfg), unstable_gate(root, sha), risky
    )  # page data: both pages show them, first, in the one order
    from .runner import start_blocks  # late: the runner imports this module

    block = (
        'No agent starts: %s' % why if (why := start_blocks(cfg, root)) else ''
    )  # first: nothing runs till it is dealt with
    first = [('block', block)] * bool(block) + first
    first += inbox_lines.lines(gh, cfg, root, rows, landed)  # the open inbox, a roadblock first when it waited too long
    shown = [text for _, text in first] + adopt.observations(gh, cfg)

    waiting = (
        batch_item(rows, cfg)
        + waiting_items(rows)
        + release.release_items(gh, cfg, root)
        + decisions.halt_items(root, cfg)
        + queue.hold_items(root, cfg, gh, landed)
        + adopt.finding_items(gh, cfg, root)
        + adopt.merged_items(gh, cfg, root)
        + decisions.main_items(gh, cfg, root)
        + settingswords.items(gh, cfg, root)
        + inbox_confirm.items(gh, cfg, root)
        + infra_page.items(gh, cfg, root)
        + controls.page_items(gh, cfg, root)
    )
    titles = {approvals.item('card', x['n']): x['title'] for x in rows}
    titles.update({i['item']: i['title'] for i in waiting if i.get('title')})
    held = {(approvals.item('card', x['n']), x.get('version')) for x in rows if 'held by the owner' in x['blocker']}
    for name, why in decisions.refused(
        cfg, root, {i['item']: {'version': i['version'], 'values': i['values']} for i in waiting}, held
    )[:5]:
        item, value = decisions.press_of(cfg, root, name)
        what = ('your %s on "%s"' % (value, titles[item])) if item in titles else 'one of your earlier presses'
        line = '%s was not used: %s' % (what, pressedwords.in_words(why))
        if line not in shown:  # the same unnamed press said twice is one line
            shown.append(line)
    if unread := approvals.unread(root, cfg):
        shown.append(unread)
    shown += [freshwords.release_unset(root)] * bool(release.release_unset(cfg, root))  # said, not a hold
    if not cfg['accounts'].get('runner'):
        shown.append("the runner's account is not set, so what each card waits for cannot be read (accounts.runner)")
    rendered = [
        main_failing(text) if kind == 'main' else text if text in (stopped, block, risky) else looked_at(text)
        for kind, text in first
    ] + [looked_at(x) for x in shown[len(first) :]]
    firsts, roadblocks = rendered[: len(first)], rendered[len(first) :] + roadblocks
    blank = plan_waits(queue.unwritten(root, cfg), rows)
    late = [h for h in queue.holds(root, cfg, gh, landed) if h['late']]
    matters = adopt_matters(root, sha, cfg)
    code = ownerwords.paragraph(root, cfg)  # the page never starts a build
    fresh, product = freshness(root, cfg)
    asks = gh.issues(cfg['ask_label']) if cfg.get('ask_label') else []
    said = heartbeat.at(gh, cfg, root, 'runner', 'agents')  # the runner's own count: this machine knows nothing of it
    agents = '%s Worked out %s.' % (said, words.ago(heartbeat.at(gh, cfg, root, 'runner', 'agents_at'))) if said else ''
    from reporting import pagerender

    standing = freshstanding.listed(cfg, root)
    body = pagerender.render(
        sha,
        rows,
        done,
        total,
        how,
        roadblocks,
        fresh,
        product,
        asks,
        leaks.terms(root),
        late,
        approval_mark(cfg),
        firsts,
        blank,
        matters,
        [i for i in waiting if i['item'].split('/')[0] in OTHER_KINDS],
        code,
        fullrun.sentence(gh, cfg, root),
        (agents + ' ' + reviewer_rule(cfg)).strip(),  # with doctor's reviewer line: who looks at a risky card
        standing=standing,
    )
    data = {
        'mode': cfg.get('mode', ''),
        'main': sha,
        'landed': sorted(landed),
        'cards': rows,
        'asks': [a['number'] for a in asks],
        'waiting': waiting,
        'code': code,
        'agents': agents,
        'reviewer': reviewer_rule(cfg),  # who looks at a risky card: the same sentence on both pages
        'matters': matters,  # what adoption found that matters: the web page and the summary say it too
        'owner_notes': [n for n in [blank] + lost.notes(gh, cfg, root) if n],  # not items
        'release': release.last(gh, cfg, root),
        'notes': shown,
        'first': [text for _, text in first],  # the first items, in the ruled order: the summary leads with them
        'main_failing_since': since,
        'waves': report_wave.summaries(root, cfg, gh, rows, landed),
        'last_runner': heartbeat.at(gh, cfg, root, 'runner') or max([x.get('updated', '') for x in rows] or ['']),
        'last_machine': heartbeat.at(gh, cfg, root, 'machine') or machine_time(gh, sha),
        'approvals': approval_mark(cfg),
        'standing': standing,  # the owner's answers kept without a row: shown, never pressed
    }
    return body, data


def post(root, cfg, gh, out=print, readings=None, notes=()):
    """Write the JSON file (.factory/page.json) and the page body into the issue named on main, only when either
    changed (the file and the issue are decided apart). Returns the issue number."""
    n = page_issue(root, cfg)
    body, data = compute(root, cfg, gh, readings, notes)
    if cfg.get('page_dir'):  # the page as a file, from the very facts the issue body is written from
        from reporting import pagerender

        pagerender.write_files(root, cfg, gh, cfg['page_dir'], data=data)
    path = Path(root) / PAGE_FILE
    text = json.dumps(data, indent=1, sort_keys=True) + '\n'
    if not (path.exists() and path.read_text(encoding='utf-8') == text):
        filesafe.put(root, path, text)
    if (gh.issue(n).get('body') or '') == body:
        out('factory page unchanged on #%d (main %s)' % (n, data['main'][:12]))
        return n
    gh.set_issue_body(n, body)
    out('factory page written to #%d (%d characters, main %s)' % (n, len(body), data['main'][:12]))
    return n


def post_stopped(root, cfg, gh, why, out=print):
    """The rules on main are refused: the page's one item says the factory is stopped, in words (the issue is the one
    the local settings name when main's cannot be read). The next pass that can read the rules writes the page again."""
    try:
        n = page_issue(root, cfg)
    except FactoryError:
        n = cfg.get('page_issue')
        if not isinstance(n, int) or isinstance(n, bool) or n < 1:
            return 0
    text = words.say(
        'The factory is stopped: the settings on main are not usable (%s)' % ' '.join(str(why).split())[:300],
        'Nothing is checked or landed until they are fixed',
        'Undo the settings change that broke them (revert its pull request), and the next pass starts on its own',
    )
    body = '%s\n%s\n# Kilburn status page\n\n## Look at this first\n- %s\n' % ('Stopped.', MARK, safe(text, 600))
    if cfg.get('page_dir'):  # the page's files say it too: they must not go on offering what the old page offered
        from reporting import pagerender

        pagerender.write_files(root, cfg, gh, cfg['page_dir'], data=dict(cards=[], main='', waiting=[], notes=[text]))
    if (gh.issue(n).get('body') or '') != body:
        gh.set_issue_body(n, body)
        out('factory page says the factory is stopped (#%d)' % n)
    return n


def approve_url(cfg):
    url = str((cfg or {}).get('approve_url') or '')
    return url if re.fullmatch(r'https://[^\s"<>\']+', url) else ''
