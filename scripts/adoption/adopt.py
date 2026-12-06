"""Adopting a half-built project: the facts, and a factory that acts only on what it created.

`factory adopt` writes `.factory/as-is.json` from the repository and GitHub alone, with nothing taken from a
document's own claims: what landed (`Task:` lines), the older work that has none (listed once), the open pull requests
with who opened them (left alone) in the order to take them, each planning document's size and how far it is behind the
product, the files documents name that the code lacks, the gate run twice on main with both times, and the tests that
pass today (the must-keep-working set).

Two rules hold while a project is adopted. The machine and the runner act only on what the factory created: a pull
request on a branch the factory did not create gets no status and no comment, never a push, and a card counts only if
the queue opened it or `trusted_cards` (on main) names it. And `adoption: observe` lets the factory's own gate report
beside the project's existing checks without blocking anything.
"""

import json
import os
import posixpath
import re
import shlex
import subprocess
import time
from pathlib import Path

from chatstart import filesafe
from codemap import ownerwords
from freshstart import older, planmeaning
from management import pagewords
from planning.formatting import format_file
from readers.docstates import doc_states, document_disagreements  # noqa: F401  (adopt.doc_states stays)

from adoption import toolprofile
from sfk import answers, flow, gateprofile, leaks, mergejob, selfreport, tasks, words
from sfk.common import (
    FactoryError,
    generated_or_copied,
    git,
    made_by,
    maker,
    makers,
    project_root,
    safe_git,
    says_generated,
)

AS_IS = tasks.AS_IS
PATH_MENTION = re.compile(r'`([^`\s]+)`')
COMMIT_CAP = 40  # the record that lands is a few hundred lines, so what grows with the project is counted, not listed
DOC_ROWS, GROUPS, LOG_CAP = 20, 40, 20000
PLANNING_DOCS = ['README.md', 'docs/**/*.md']


def accounts(cfg, runner_login=''):
    """The logins that are the factory's own."""
    names = [runner_login, cfg['accounts'].get('runner')] + [
        cfg['accounts'].get(k) for k in ('builder', 'reviewer', 'reviewer2', 'merger')
    ]
    return {str(x).lower() for x in names if x}


OPENED = '<!-- factory-opened '
OPENED_WHOLE = re.compile(
    r'Factory: opened (?:pull request )?#(\d+)(?: for this card)?\.\n\n<!-- factory-opened (\d+) -->\s*'
)


def opened_by(body):
    """{pull request number} a runner comment records, only when it is that opening line and nothing else (agent output
    is echoed into card comments, and could carry the mark)."""
    m = OPENED_WHOLE.fullmatch(body)
    return {int(m.group(2))} if m and m.group(1) == m.group(2) else set()


def recorded_opening(gh, pr, cfg):
    """True when the runner's own comment on the card names this pull request as one it opened."""
    m = re.match(r'task/(\d+)', (pr.get('head') or {}).get('ref') or '')
    runner = maker(cfg, 'runner')
    if not (m and runner):
        return False
    try:
        comments = gh.comments(int(m.group(1)))
    except (FactoryError, KeyError):
        return False
    return any(
        ((c.get('user') or {}).get('login') or '').lower() == runner and pr['number'] in opened_by(c.get('body') or '')
        for c in comments
    )


def created_by_factory(pr, cfg, runner_login='', gh=None):
    """The factory's own: branch `task/<id>`, a factory account, and (when adopting) a recorded opening."""
    ref = (pr.get('head') or {}).get('ref', '')
    author = ((pr.get('user') or {}).get('login') or '').lower()
    if not (flow.is_factory_branch(ref) and author in accounts(cfg, runner_login)):
        return False
    if gh is not None and cfg.get('project') == 'existing' and not flow.is_settings_branch(ref):  # it has no card
        return recorded_opening(gh, pr, cfg)
    return True


def record_openings(gh, cfg, n, before):
    """After an agent ran for card #n: each pull request on the card's branches that was not there before and that a
    factory account opened is recorded as opened by the runner, once."""
    from sfk import flow as f

    for branch in (f.spec_branch(n), f.branch(n), f.recut_branch(n)):
        for pr in gh.prs_for_branch(branch):
            author = ((pr.get('user') or {}).get('login') or '').lower()
            if pr['number'] in before or author not in accounts(cfg, gh.login()) or recorded_opening(gh, pr, cfg):
                continue
            gh.comment(
                n, 'Factory: opened pull request #%d for this card.\n\n%s%d -->' % (pr['number'], OPENED, pr['number'])
            )


def unrecorded_factory_prs(gh, cfg, n):
    """The pull requests on card #n's spec, build and recut branches that a factory account opened and that no record of
    the runner names: a listing, for the core to choose from."""
    from sfk import flow as f

    return [
        pr
        for branch in (f.spec_branch(n), f.branch(n), f.recut_branch(n))
        for pr in gh.prs_for_branch(branch)
        if ((pr.get('user') or {}).get('login') or '').lower() in accounts(cfg, gh.login())
        and not recorded_opening(gh, pr, cfg)
    ]


def record_opening(gh, n, number):
    """The runner's record, on card #n, that pull request #number is one it opened."""
    gh.comment(n, 'Factory: opened pull request #%d for this card.\n\n%s%d -->' % (number, OPENED, number))


def refuse_foreign_branch(gh, cfg, branch):
    """The factory pushes only to a `task/<id>` branch it created: never main, never a person's branch."""
    if not flow.is_factory_branch(branch):
        raise FactoryError('%s is not a branch the factory creates; the factory does not push to it' % branch)
    for pr in gh.prs_for_branch(branch):
        if pr.get('state', 'open') != 'open':
            continue  # a closed or merged pull request is history, not a branch someone is working on
        if not created_by_factory(pr, cfg, gh.login(), gh):
            raise FactoryError('%s was opened by someone else; the factory does not push to it' % branch)


def foreign_branch(gh, cfg, branch):
    """Why the factory may not push to `branch` (a person's pull request is on it), or ''."""
    try:
        refuse_foreign_branch(gh, cfg, branch)
    except FactoryError as e:
        return str(e)
    return ''


FINDINGS = '<!-- factory-findings '


def _observed(gh, cfg):
    """[(pull request, the machine's newest observation of its head)], in change order: nobody else's is believed."""
    seen = [
        (pr, next(made_by(gh, (pr.get('head') or {}).get('sha'), mergejob.OBSERVE, makers(cfg)), None))
        for pr in gh.open_prs()
    ]
    return [(pr, st) for pr, st in sorted(seen, key=lambda x: x[0]['number']) if st]


def _found_now(gh, cfg):
    """{key: finding} for each open change whose newest observation says the scan found something."""
    return {
        'pr%d@%s' % (pr['number'], pr['head']['sha'][:12]): {  # handled belongs to one version, not to the change
            'pr': pr['number'],
            'where': 'in change #%d' % pr['number'],
        }
        for pr, st in _observed(gh, cfg)
        if 'privacy scan' in (st.get('description') or '')
    }


def _landed_hits(gh, root, kept, last, main):
    """The hits that come from a kept finding's own change: the merge commit of its pull request is among what landed
    since `last`, and these are the lines it added. A later change with another secret is not covered by it."""
    from sfk import leaks

    inside, out = set(git(root, 'rev-list', '%s..%s' % (last, main), check=False).stdout.split()), set()
    for f in kept.values():
        try:
            merge = (gh.pr(f['pr']) or {}).get('merge_commit_sha') if f.get('pr') else None
            if merge in inside:
                out |= set(leaks.scan_diff(merge + '^', merge, root)[1])
        except (FactoryError, KeyError):
            continue
    return out


def _added_by(root, last, main, left):
    """The first commit since `last` that added one of the hits `left`, and whether it is gone from main's files now:
    {'commit': <short>, 'gone': True} when a later commit took it out again (it stays in main's history), else {}."""
    from sfk import leaks

    for c in git(root, 'rev-list', '--reverse', '--no-merges', '%s..%s' % (last, main), check=False).stdout.split()[
        :300
    ]:
        try:
            mine = set(leaks.scan_diff(c + '^', c, root)[1]) & left
        except FactoryError:
            continue
        if mine:
            gone = all(git(root, 'grep', '-qF', '--', v, main, check=False).returncode != 0 for _, v in mine)
            return {'commit': c[:12], 'gone': True} if gone else {}
    return {}


def findings(gh, cfg, root):
    """The scan's findings the owner has not recorded as handled: {key: finding}. Kept on the page issue's mark until
    then (the old queue landing the change does not clear it); what lands on main between passes is scanned too."""
    from sfk import leaks, marks

    now_ = _found_now(gh, cfg)
    try:
        _, _, state = marks.find(gh, cfg, root, FINDINGS, makers(cfg))
    except FactoryError:
        return now_
    kept, changed = dict(state.get('found') or {}), False
    for key, f in now_.items():
        if key not in kept:
            kept[key], changed = f, True
    main = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    last = state.get('scanned')
    if main and last and last != main:  # what landed since the last pass, by anyone, is read for secrets
        try:
            _, hits = leaks.scan_diff(last, main, root, every=True)  # not the net: add and remove count
        except FactoryError:
            hits = []
        left = set(hits) - _landed_hits(gh, root, kept, last, main)  # what is left was not told as a change's own
        if left:
            kept['main@' + main[:12]] = dict(
                {'where': 'in what landed on main (%s)' % main[:12], 'landed': True},
                **_added_by(root, last, main, left),
            )
            changed = True
    if main and last != main:
        changed = True
    if changed:
        keep_findings(gh, cfg, root, {'found': kept, 'scanned': main or last, 'handled': state.get('handled') or []})
    handled = set(state.get('handled') or [])
    return {k: v for k, v in kept.items() if k not in handled}


def keep_findings(gh, cfg, root, state):
    from sfk import marks

    note = "What the factory's scan found, kept until the owner records it as handled."
    marks.write(gh, cfg, root, FINDINGS, state, note, makers(cfg))


def mark_handled(gh, cfg, root, key):
    """The owner recorded this finding as handled: it is not told again."""
    from sfk import marks

    _, _, state = marks.find(gh, cfg, root, FINDINGS, makers(cfg))
    keep_findings(gh, cfg, root, dict(state, handled=sorted(set(state.get('handled') or []) | {key})))


def finding_items(gh, cfg, root):
    """The owner's items for the open findings: one press, `handled`, once they have dealt with it."""
    from sfk import approvals

    out = []
    for key, f in sorted(findings(gh, cfg, root).items()):
        item = {
            'item': approvals.item('finding', key),
            'title': 'Something that looks like a secret was found %s' % f.get('where', ''),
            'version': 'found:' + key,
            'values': ['handled'],
        }
        said = words.say(
            "The factory's scan found something that looks like a secret or a private name %s" % f.get('where', ''),
            'It stays on this page until you say it is dealt with, even if the change has landed',
            'Remove it and change the secret if it was real, then say so. ' + pagewords.press_sentence(cfg, item),
        )
        out.append(dict(item, sentence=said))
    return out


def observations(gh, cfg):
    """One page line per change only observed: what its grade would have said; the old process decides."""
    out = []
    for pr, st in _observed(gh, cfg) if cfg.get('adoption') == 'observe' else []:
        said = re.sub(r' \(main [0-9a-f]+\)$', '', st.get('description') or '')
        if said.startswith('would have failed: '):
            said = 'would have failed because ' + said[len('would have failed: ') :]
        out.append(
            words.say(
                'Observing only: change #%d %s' % (pr['number'], said),
                'The old process still decides what lands',
                'Nothing to do unless you want to look at it',
            )
        )
    return out or (
        ['the factory is only observing; the old process decides'] if cfg.get('adoption') == 'observe' else []
    )


def observed_findings(gh, cfg, root=None):
    """Page lines for what the scan found while observing and in what landed since; never hidden or forgotten."""
    found = findings(gh, cfg, root) if root is not None else _found_now(gh, cfg)
    out = []
    for _key, f in sorted(found.items()):
        if f.get('landed') and f.get('gone'):
            out.append(
                words.say(
                    "The factory's scan found something that looks like a secret or a private name in a commit that "
                    'landed on main (%s); a later commit took it out again' % f['commit'],
                    "It is in no file now, but it stays in main's history: anyone with the repository can read it",
                    "Replace that key at its service; rewriting main's history to remove it is optional",
                )
            )
        elif f.get('landed'):
            out.append(
                "the factory's scan found something that looks like a secret or a private name %s: it is on main now"
                % f['where']
            )
        else:
            try:
                landed = ' (it has landed on main since)' if (gh.pr(f['pr']) or {}).get('merged_at') else ''
            except (FactoryError, KeyError):
                landed = ''
            out.append(
                "#%d: the factory's scan found something that looks like a secret or a private name (observing: it "
                'blocks nothing, so look at it yourself)%s' % (f['pr'], landed)
            )
    return out


def tree(root, ref):
    """{path: (blob id, bytes)} of every file at `ref`, in one read."""
    out = {}
    for line in git(root, 'ls-tree', '-r', '-l', ref).stdout.splitlines():
        meta, _, path = line.partition('\t')
        kind, blob, size = meta.split()[1:4]
        if kind == 'blob':
            out[path] = (blob, int(size) if size.isdigit() else 0)
    return out


def read_batch(root, blobs):
    """{path: text} for {path: blob id}, through one git process."""
    paths = list(blobs)
    argv, env = safe_git(['git', '-C', str(root), 'cat-file', '--batch'])
    asked = ''.join('%s\n' % blobs[p] for p in paths).encode()
    data, at, out = (subprocess.run(argv, input=asked, capture_output=True, env=env).stdout if paths else b''), 0, {}
    for path in paths:
        end = data.find(b'\n', at)
        head = data[at:end].split()
        at = end + 1
        if len(head) == 3 and head[1] == b'blob':
            size = int(head[2])
            out[path] = data[at : at + size].decode(errors='replace')
            at += size + 1
    return out


def touched_at(root, ref, paths):
    """{path: time of its last commit} for those that a bounded read of the history reaches, in one git process."""
    want, out, stamp = set(paths), {}, None
    log = git(root, 'log', ref, '--format=@%ct', '--name-only', '-n', str(LOG_CAP), check=False).stdout
    for line in log.splitlines():
        if line.startswith('@'):
            stamp = int(line[1:])
        elif line in want and line not in out:
            out[line] = stamp
    return out


def area_of(path):
    return '/'.join(path.split('/')[:-1][:2]) or '.'


def grouped(rows):
    """The disagreements as one row per area and kind, counted, largest first (ties by area): the rule that picks the
    ten the owner reads. Each row keeps its first example."""
    by = {}
    for row in rows:
        kind = 'conflict' if ' vs ' in row['doc'] else 'missing'
        key = (area_of(row['doc'].split(' vs ')[0]), kind)
        group = by.setdefault(key, dict(row, area=key[0], kind=kind, count=0, docs=set()))
        group['count'] += row['doc'] not in group['docs']  # a count of documents: one naming three files is one
        if row['doc'] == group['doc'] and row['doc'] in group['docs']:  # another id of the same two documents
            group['names'] += '; ' + row['names']
        group['docs'].add(row['doc'])
    ranked = sorted(by.values(), key=lambda g: (-g['count'], g['area'], g['kind']))
    return [{k: v for k, v in g.items() if k != 'docs'} for g in ranked[:GROUPS]], len(ranked)


def cut_over(gh, cfg, root):
    """True when the cut-over checklist is complete: every step is recorded as done on the page issue."""
    from . import cutover

    try:
        return len(cutover.load(gh, cfg, root)['done']) >= len(cutover.STEPS)
    except FactoryError:
        return False


def cards(gh, cfg, issues, root=None):
    """While adopted a card counts if the queue opened it, `trusted_cards` names it, or (after cut-over) a writer did"""
    if cfg.get('project') != 'existing':
        return issues
    from sfk import queue

    mine = {i['number'] for i in queue.opened(gh, cfg).values()} | {int(n) for n in cfg.get('trusted_cards') or []}
    ordinary = root is not None and cut_over(gh, cfg, root)  # after the cut-over the project is an ordinary one

    def counts(i):
        if i['number'] in mine or selfreport.written_by_machine(i, cfg) or own_plan_card(i, cfg):
            return True
        if not ordinary:
            return False
        try:  # a card a person with write access opened counts, and every later edit of it was made by such a person
            return all(gh.permission(who) in ('write', 'maintain', 'admin') for who, _ in gh.issue_writers(i['number']))
        except (FactoryError, KeyError):
            return False

    return [i for i in issues if counts(i)]


def stranger_notes(gh, cfg, root):
    """The page's line about cards left out after the cut-over (opened or edited by a person without write access, or
    not checkable just now): it names them, with the way to count one (`trusted_cards`)."""
    if cfg.get('project') != 'existing' or not cut_over(gh, cfg, root):
        return []
    issues = gh.issues_all(cfg['label'])
    kept = {i['number'] for i in cards(gh, cfg, issues, root)}
    left = sorted(i['number'] for i in issues if i['number'] not in kept and i.get('state') != 'closed')
    return [
        'Not counted, because a person without write access opened or edited it, or because that could not be checked '
        "just now: %s. One that a person with write access has read can be counted as the factory's own: a settings "
        'change names it (`trusted_cards`), and the owner approves that change' % ', '.join('#%d' % n for n in left)
    ] * bool(left)


def passed_gate(gh, cfg, head):
    """True when the factory's own scan and test both passed on exactly this head, by the account that makes them."""
    who = flow.gate_login(cfg, (cfg['accounts'].get('runner') or '').lower())
    try:
        have = {
            st.get('context'): st.get('state')
            for st in reversed(gh.statuses(head) or [])
            if ((st.get('creator') or {}).get('login') or '').lower() == who
        }
    except FactoryError:
        return False
    return all(have.get(c) == 'success' for c in ('factory/scan', 'factory/test'))


def counted_merges(gh, cfg, gated=True):
    """[(task id, pull request)] of factory pull requests merged into main by anyone (`gated`: if its checks passed)"""
    me, out = gh.login(), []
    for pr in gh.merged_prs():
        if (pr.get('base') or {}).get('ref') != cfg['main'] or not created_by_factory(pr, cfg, me, gh):
            continue
        ids = tasks.TASK_LINE.findall(pr.get('body') or '')
        h = pr.get('head') or {}
        if len(ids) == 1 and h.get('ref') == 'task/' + ids[0] and (not gated or passed_gate(gh, cfg, h.get('sha', ''))):
            out.append((ids[0], pr))
    return out


def landed(gh, cfg, root, ref):
    """{task id: sha} of what landed on `ref`: its `Task:` lines plus the factory's merged pull requests."""
    got = dict(tasks.landed(root, ref))
    taken_back = tasks.reverted(root, ref) - set(got)
    try:
        merged = counted_merges(gh, cfg)
    except FactoryError:
        return got  # the history is the answer where GitHub cannot be read
    for tid, pr in merged:
        if tid not in taken_back:  # a landing the history took back is not landed again by its merged pull request
            got.setdefault(tid, pr.get('merge_commit_sha') or (pr.get('head') or {}).get('sha') or '')
    return got


def merged_without_approval(gh, cfg, root=None):
    """[(task id, pull request, who merged, handled)] for factory changes merged by someone else unapproved."""
    from sfk import release

    who_makes, out = maker(cfg), []
    try:
        merged = counted_merges(gh, cfg, gated=False)  # a merge past a failing gate is the one to tell the owner of
    except FactoryError:
        return out  # where GitHub cannot be read nothing is said, as for what landed
    for tid, pr in merged:
        head = (pr.get('head') or {}).get('sha') or ''
        review = release.status_of(gh, head, 'factory/review', cfg)
        ready = release.status_of(gh, head, 'factory/merge', cfg)  # observing: approved is said as ready, not as review
        if (review or {}).get('state') == 'success' or (ready or {}).get('description', '').startswith('ready; '):
            continue
        # who merged it is not in GitHub's list of pull requests, only in the one read by number
        who = (((gh.pr(pr['number']) or {}).get('merged_by') or {}).get('login') or 'someone').lower()
        if (
            who == who_makes
            or answers.former_lander(cfg, root, who)  # the owner's record says it landed work before, and it graded
            and any(  # this head: a status from any other account is no proof
                x.get('state') == 'success'
                for ctx in (mergejob.GRADER, mergejob.REVIEW)
                for x in made_by(gh, head, ctx, {who})
            )
        ):
            continue
        mark = HANDLED % tid
        said = any(
            who_makes
            and mark in (c.get('body') or '')
            and ((c.get('user') or {}).get('login') or '').lower() == who_makes
            for c in gh.comments(pr['number'])
        )
        out.append((tid, pr, who, said))
    return out


FORMER_NOTE = (
    ' If an account that landed work before merged it: set-up keeps a record, signed by you, of an account it replaces,'
    ' and none was made for this one.'
)
WEAK_NOTE = (
    ' A record of this account exists, but it does not count now (a record made in practice mode does not count'
    ' once the project is real): look at the change, then say so.'
)
HANDLED = '<!-- factory-handled merged/%s -->'


def merged_items(gh, cfg, root=None):
    """The owner's items for those changes: one press, `handled`, once they have looked. It stays until then."""
    from sfk import approvals

    out = []
    for tid, pr, who, said in merged_without_approval(gh, cfg, root):
        if said:
            continue
        item = {
            'item': approvals.item('merged', tid),
            'title': "Change %s was merged by %s without the factory's approval" % (tid, who),
            'version': 'merged:' + ((pr.get('head') or {}).get('sha') or '')[:12],
            'values': ['handled'],
        }
        sentence = words.say(
            "Pull request #%d (task %s) was merged by %s without the factory's approval" % (pr['number'], tid, who),
            'It is on main, and nobody the factory trusts approved this version',
            'Look at what it changed, then say so. '
            + pagewords.press_sentence(cfg, item)
            + (WEAK_NOTE if answers.former_state(cfg, root, who) == 'weak' else FORMER_NOTE),
        )
        out.append(dict(item, sentence=sentence))
    return out


def mark_merged_handled(gh, cfg, tid, root=None):
    """The owner recorded this merge as handled: the machine says so on the pull request, where it is read from."""
    for found, pr, _, _ in merged_without_approval(gh, cfg, root):
        if found == tid:
            gh.comment(pr['number'], 'Factory: the owner recorded this merge as handled.\n\n' + HANDLED % tid)


def own_plan_card(issue, cfg):
    """A plan or lessons card the runner's own account opened (`plan open`): always the factory's own, whatever the
    project's old process or the state of adoption."""
    runner = ((cfg.get('accounts') or {}).get('runner') or '').lower()
    author = ((issue.get('user') or {}).get('login') or '').lower()
    labels = {(x.get('name') if isinstance(x, dict) else x) for x in issue.get('labels') or []}
    return bool(runner) and author == runner and bool({'plan', 'lessons'} & labels)


def label_on_main(root, cfg):
    """The label the settings on main already name ('' when main holds none): once chosen it is kept."""
    try:
        raw = tasks.show(root, 'refs/remotes/origin/' + cfg['main'], '.factory/config.json')
        label = (json.loads(raw) if raw else {}).get('label')
    except (ValueError, AttributeError, FactoryError):
        return ''
    return label if isinstance(label, str) else ''


def safe_label(gh, cfg, root=None):
    """(label to use, why it changed). Open issues that already carry the label are not the factory's cards, unless a
    factory account opened them; a label main already names is kept, and a re-run never changes it."""
    label = cfg['label']
    try:
        chosen = label_on_main(root or project_root(), cfg)
    except FactoryError:  # no project folder: nothing is chosen on main
        chosen = ''
    own = accounts(cfg, gh.login())

    def not_ours(name):
        return [i for i in gh.issues(name) if ((i.get('user') or {}).get('login') or '').lower() not in own]

    if chosen:
        said = ('the label on main, "%s", is kept' % chosen) * (chosen != label)
        others = not_ours(chosen)
        if others:  # kept, but never in silence: the owner chooses whether the clash stands
            said += ('; ' if said else '') + (
                '%d open issue(s) not opened by the factory carry the label "%s", so they will show as its cards: '
                'say so to whoever administers GitHub if another label is wanted' % (len(others), chosen)
            )
        return chosen, said
    taken = not_ours(label)
    if not taken:
        return label, ''
    for candidate in ('%s-adopted' % label, '%s-cards' % label, '%s-2' % label):
        if not gh.issues(candidate):
            return (
                candidate,
                'open issues already carry the label "%s" (%d of them), so "%s" is used for the factory'
                % (
                    label,
                    len(taken),
                    candidate,
                ),
            )
    raise FactoryError('every candidate label is already in use on open issues; pick one by hand')


def history(root, ref, landed):
    added = git(root, 'log', ref, '--diff-filter=A', '--format=%H', '--', AS_IS).stdout.split()
    start = added[-1] + '^' if added else ref  # what came before the first record: the record itself is not history
    log = git(root, 'log', start, '--first-parent', '--reverse', '--format=%H').stdout.split()
    rows = [{'sha': h[:12]} for h in log if h not in landed.values()]
    return {'commits': rows[:COMMIT_CAP], 'truncated': len(rows) > COMMIT_CAP, 'count': len(rows)}


def names_a_file(name):
    """Whether a backticked word of a document names a file of the project: it has a folder and an extension, and is
    no absolute or home path, no pattern, no address and no image tag."""
    return bool(
        '/' in name
        and re.search(r'\.\w{1,5}$', name)
        and not re.match(r'[/~]|\w+:', name)
        and not re.search(r'[*?{}$:]', name)
    )


def documents(root, cfg, ref):
    """(the planning documents that are the project's own words, where documents disagree, what was left out: counts).
    Generated documents and copies are counted once, never read or listed; every read is one pass."""
    from sfk import page

    files = tree(root, ref)
    docs = sorted(f for f in files if mergejob.matches(f, cfg.get('planning_docs') or PLANNING_DOCS))
    left = generated_or_copied({d: files[d][0] for d in docs if files[d][1]})
    own = [d for d in docs if d not in left]
    product = page.freshness(root, dict(cfg, spec_files=[]))[1]
    times, texts = touched_at(root, ref, own), read_batch(root, {d: files[d][0] for d in own})
    for d in [d for d in own if says_generated(texts.get(d, ''))]:  # a document that says it is generated
        left[d] = 'generated'
    own = [d for d in own if d not in left]
    rows, disagree, tail = [], [], {'found_by_tail': 0, 'could_be_several': 0}
    by_base = {}  # the files by their last name: a lookup by tail never reads them all for each name
    for f in files:
        by_base.setdefault(posixpath.basename(f), []).append(f)
    for path in own:
        at = times.get(path)
        behind = max(0, (product - at) // 3600) if product and at else 0
        rows.append({'path': path, 'bytes': files[path][1], 'behind_hours': int(behind)})
        for name in sorted({m for m in PATH_MENTION.findall(texts.get(path, '')) if names_a_file(m)}):
            if name in files or posixpath.normpath(posixpath.join(posixpath.dirname(path), name)) in files:
                continue
            tails = [f for f in by_base.get(posixpath.basename(name), ()) if f.endswith('/' + name)]  # by its tail
            tail[len(tails) > 1 and 'could_be_several' or 'found_by_tail'] += bool(tails)
            if not tails:
                disagree.append({'doc': path, 'names': leaks.safe(name, 300, markup=False)})
    counts = {
        'total': len(docs),
        'generated': sum(v != 'copy' for v in left.values()),  # generated files and data (lock files)
        'copies': sum(v == 'copy' for v in left.values()),
        **tail,
    }
    return rows, disagree + document_disagreements(texts), counts


def timed(root, cfg, ref, cmd):
    """One run of `cmd` on main as the grade of main runs it: the gate (`test_cmd`) is that grade itself,
    any other command (`must_keep_cmd`) one graded command in its environment, wrapper and home folder."""
    start, log = time.monotonic(), []
    with mergejob.graded_tree(root, ref, ref, cfg) as work, gateprofile.run_home(cfg) as c:
        if cmd != cfg.get('test_cmd'):
            env, limit = mergejob.graded_env(c), gateprofile.timeout_minutes(c) * 60
            r = mergejob.run(mergejob.wrapped(cmd, work, c, True), work, env, None, limit)
        else:
            rules = {'id': 'main', 'kind': 'main', 'target': 'main', 'accept': '', 'full': True}
            why = mergejob.grade(work, ref, rules, {}, {}, cfg, log)  # the commands, not the cards' own checks
            exits = [int(x.split()[1]) for x in log if re.match(r'exit [1-9]', x)]  # what a failing command ended with
            r = subprocess.CompletedProcess(cmd, (exits[-1:] or [1])[0] if why else 0, '\n'.join(log + [why]), '')
            r.step = 'setup' * why.startswith(('grade_setup_cmd failed', 'the set-up of gate'))  # install failed
    return r, round(time.monotonic() - start, 1)


def _tail(r):
    """The last lines a failing command printed: what the owner is told when the gate fails on main as it is."""
    text = ((r.stderr or '') + '\n' + (r.stdout or '')).strip().splitlines()
    return ' | '.join(x.strip() for x in text[-3:])[:240] if r.returncode != 0 else ''


def tool_missing(run):
    """True when a run ended because a program it needs is not there: the shell's own exit codes (127 not found, 126
    cannot be run), or its words beside another failing code. A tool that says "not found" about something else and
    exits 1 is not a missing tool."""
    code = run.get('code') or 0
    return code in (126, 127) or code > 1 and 'command not found' in run.get('tail', '').lower()


def gate(root, cfg, sha):
    """The gate (`test_cmd`) twice on main: both times, and whether the two results agree."""
    if not cfg.get('test_cmd'):
        return {'note': 'no test_cmd is set, so the gate was not run', 'runs': [], 'unstable': False, 'not_run': True}
    runs = []
    try:
        for _ in range(2):  # each run in a tree and servers of its own, as a second run of the grade would be
            r, seconds = timed(root, cfg, sha, cfg['test_cmd'])
            runs.append({'ok': r.returncode == 0, 'code': r.returncode, 'seconds': seconds, 'tail': _tail(r)})
            if r.returncode != 0 and getattr(r, 'step', '') == 'setup':
                runs[-1]['setup'] = True  # the install step failed, the tests never ran
    except gateprofile.NotRun as e:
        return {'note': str(e), 'runs': [], 'unstable': False, 'servers_failed': True}

    ran = [r for r in runs if not r.get('setup') and not tool_missing(r)]  # no install, or no program: no tests ran
    return {
        'runs': runs,
        'unstable': runs[0]['ok'] != runs[1]['ok'],
        'measured_seconds': gateprofile.measured_seconds(ran) if ran else 0,
        'note': ''
        if ran
        else 'not measured: %s, so the tests never ran and took no time'
        % (
            'a program the command needs is missing'
            if not any(r.get('setup') for r in runs)
            else 'the install step failed'
        ),
    }


def must_keep(root, cfg, sha):
    if not cfg.get('must_keep_cmd'):
        return {'tests': [], 'note': 'no must_keep_cmd is set: name the command that prints the passing tests'}
    try:
        r, _ = timed(root, cfg, sha, cfg['must_keep_cmd'])
    except gateprofile.NotRun as e:
        return {'tests': [], 'note': str(e)}
    if r.returncode != 0:
        return {'tests': [], 'note': 'must_keep_cmd failed (exit %d)' % r.returncode}
    return {'tests': sorted(set(r.stdout.split())), 'note': ''}


# a check that never runs the product (it only looks at a file or a word), a command that prints or lists and tests
# nothing, and a check written to pass while the gap it names is still open
SCRIPTED = re.compile(r'^(true|:|exit\s+0|test\s+-[efdsr]\s+\S+|\[\s+-[efdsr]\s+\S+\s+\]|grep\b.*)$')
NOTHING = re.compile(r'^(echo|printf|ls|cat|pwd|date|touch|sleep|mkdir|git\s+(status|log)|exit\s+[1-9]\d*)\b.*$')
NO_RUN = re.compile(  # a flag that makes the command look and not run: dry run, collect only, if present, no tests
    r'(\bmake\b.*\s-[a-zA-Z]*n\b|\s--(dry-run|just-print|recon|collect-only|co|if-present|passWithNoTests)\b)'
)
PY_BODY = r'\s*(pass|None|0|print\((["\']).*\2\)|(import sys;\s*)?(sys\.)?exit\(\d*\))\s*'  # a body that only succeeds
TAIL = r'[({]?\s*(true|:|/bin/true|exit\s+0|echo\b[^)}]*|printf\b[^)}]*)\s*;?\s*[)}]?'  # a tail that passes the whole
PINNED_OPEN = re.compile(
    r'\|\|\s*%s$|;\s*%s$|(?<!\|)\|(?!\|)\s*(true|:|cat)\s*$|^\s*(true|:)\s*\|\|'
    r'|\bxfail\b|expectedFailure|\bskip(ped)?\b|\bTODO\b' % (TAIL, TAIL),
    re.I,
)
RUNS = 'runs something'  # any command the kit could not class: it starts something, no more (an old report says 'real')


def evidence_class(command):
    """What is known of a check from its command: none, pinned-open, asserts nothing, scripted (never runs the product)
    or 'runs something'. No list of this kind is complete: 'runs something' means only that the command starts
    something the kit could not class, never that it tests anything."""
    cmd = (command if isinstance(command, str) else shlex.join(command or [])).strip()  # text, or a list of words
    if not cmd:
        return 'none'
    try:
        words = shlex.split(cmd)
    except ValueError:
        words = []
    if len(words) == 3 and words[1] in ('-c', '-lc', '-ec') and words[0] in ('sh', 'bash', 'zsh', 'dash'):
        return evidence_class(words[2])  # a shell given a body: the body is what runs
    if (
        len(words) == 3
        and words[1] == '-c'
        and re.match(r'python[\d.]*$', words[0])
        and re.fullmatch(PY_BODY, words[2])
    ):
        return 'asserts nothing'
    if PINNED_OPEN.search(cmd):
        return 'pinned-open'
    if NO_RUN.search(cmd):
        return 'asserts nothing'
    parts = [p.strip() for p in re.split(r'&&|;|\n', cmd) if p.strip()]
    plain = all(not re.search(r'[|`]|\$\(', p) for p in parts)  # a pipe or a substitution runs more than the first word
    if parts and plain and all(NOTHING.match(p) for p in parts):
        return 'asserts nothing'
    if parts and plain and all(SCRIPTED.match(p) or NOTHING.match(p) for p in parts):
        return 'scripted'
    return RUNS


def checks(root, cfg, ref):
    """Each check the project has and its evidence class: the gate, the must-keep command, and every landed task's own
    acceptance command read from main."""
    out = [{'check': 'gate', 'command': cfg.get('test_cmd') or '', 'class': evidence_class(cfg.get('test_cmd'))}]
    out.append(
        {
            'check': 'must_keep',
            'command': cfg.get('must_keep_cmd') or '',
            'class': evidence_class(cfg.get('must_keep_cmd')),
        }
    )
    for tid, m in sorted(tasks.manifests_at(root, ref).items()):
        out.append(
            {'check': 'task %s' % tid, 'command': m.get('accept') or '', 'class': evidence_class(m.get('accept'))}
        )
    return out


def checks_class(gh, cfg, head):
    from sfk import page

    return page.checks_class(gh, cfg, head)


def open_pull_requests(gh, cfg):
    """Every open pull request and who opened it, smallest first so the first wave is the safest to take."""

    me, rows, sizes = gh.login(), [], gh.open_pr_sizes()
    for pr in gh.open_prs():
        full = sizes.get(pr['number']) or gh.pr(pr['number']) or pr
        size = (full.get('additions') or 0) + (full.get('deletions') or 0)
        rows.append(
            {
                'number': pr['number'],
                'author': (pr.get('user') or {}).get('login') or '',
                'branch': (pr.get('head') or {}).get('ref') or '',
                'ours': created_by_factory(pr, cfg, me, gh),
                'size': size,
                'checks': checks_class(gh, cfg, (pr.get('head') or {}).get('sha')),
                'labels': sorted(x.get('name', '') for x in pr.get('labels') or []),
            }
        )
    return sorted(rows, key=lambda r: (bool(r['labels']), r['size'], r['number']))


SERVED = r'(?:done|served|shipped|implemented|complete[d]?)'
SERVED_MARK = re.compile(
    r'(?i)^\W{0,3}(?:\[x\]|\u2713)|\(%s\)\W*$' % SERVED
)  # a checkbox at the start, "(done)" at the end


def served(line, rest):
    """True when the document says in a status position that the requirement was done: a checkbox after the id, a
    trailing "(done)", or a status column. A word inside the sentence ("users can mark a task as done") is not one."""
    cells = [c.strip().lower() for c in line.split('|')] if line.lstrip().startswith('|') else []
    return bool(SERVED_MARK.search(rest.strip())) or any(re.fullmatch(SERVED + r'|\[x\]|\u2713', c) for c in cells)


def document_rank(path):
    """The order documents are asked what a requirement is: the requirements document first, a status note last, by
    name, so that a note which mentions a requirement never defines it."""
    name = path.lower()
    return (
        0
        if re.search(r'requirement|prd|spec', name)
        else 2
        if re.search(r'status|progress|ledger|log|notes', name)
        else 1,
        path,
    )


def existing_requirements(root, cfg, ref):
    """[{id, doc, served}]: the requirements the project already had, by its own ids (`id_pattern`)."""
    from sfk import plan

    files = tree(root, ref)
    docs = sorted(f for f in files if mergejob.matches(f, cfg.get('planning_docs') or PLANNING_DOCS) and files[f][1])
    left = generated_or_copied({d: files[d][0] for d in docs})  # a copy says nothing new
    own = [d for d in docs if d not in left]
    texts, found = read_batch(root, {d: files[d][0] for d in own}), {}
    for path in sorted(own, key=document_rank):
        if path.startswith('docs/plan/') or path == plan.PRD:
            continue
        for _, line in plan.lines_of(texts.get(path, '')):
            m = plan.REQ_LINE.match(line)
            if m and (path, m.group(1)) not in found:  # a document's own ids: never merged with another document's
                found[(path, m.group(1))] = {'id': m.group(1), 'doc': path, 'served': served(line, m.group(2))}
    return list(found.values())


def as_is(root, cfg, gh, say=lambda _: None):
    """The facts of main as it is. `say` is told, in words, what is being read, before each long step."""
    main = cfg['main']
    git(root, 'fetch', '-q', 'origin', '+refs/heads/%s:refs/remotes/origin/%s' % (main, main))  # never a stale main
    ref = 'refs/remotes/origin/' + main
    sha = git(root, 'rev-parse', ref).stdout.strip()
    say('reading the history and the planning documents of main ...')
    landed = tasks.landed(root, ref)
    docs, disagree, counts = documents(root, cfg, ref)
    groups, group_total = grouped(disagree)
    label, why = safe_label(gh, cfg)
    prs = open_pull_requests(gh, cfg)
    say("running the project's tests on main, twice, as the factory will run them (this can take a while) ...")
    return {
        'landed': sorted(landed),
        'before_adoption': history(root, ref, landed),
        'open_pull_requests': prs,  # every one: the cut-over reads which belong to the old process
        'first_wave': [r['number'] for r in prs if r['ours']],  # smallest and safest first
        'documents': sorted(docs, key=lambda r: (-r['behind_hours'], r['path']))[:DOC_ROWS],
        'documents_counted': dict(counts, own=len(docs)),
        'requirements': existing_requirements(root, cfg, ref),
        'disagreements': groups,
        'disagreements_counted': {'groups': group_total, 'findings': len(disagree)},
        'gate': gate(root, cfg, sha),
        'checks': checks(root, cfg, ref),
        'must_keep': must_keep(root, cfg, sha),
        'open_sites': planmeaning.gaps(lambda *a, **k: git(root, *a, **k), ref),
        'label': {'use': label, 'why': why},
    }


def stored(facts):
    """The facts as the as-is file keeps them: no timing, which changes on every run, and no run-to-run noise."""
    gate_ = dict(facts['gate'])
    gate_.pop('measured_seconds', None)
    gate_['runs'] = [{'ok': r['ok']} for r in gate_.get('runs', [])]
    return dict(facts, gate=gate_)


def formatted(root, cfg, rel, text):
    """`text` as the project's formatter leaves a file at `rel`: every file adopt writes goes through it."""
    cmd = cfg.get('format_cmd') or ''
    return format_file(root, cmd, Path(root) / rel, text, keep=False) if cmd else text


def write(root, cfg, gh, facts=None):
    """Write the as-is file, through the project's formatter; True when its bytes changed."""
    path = Path(root) / AS_IS
    text = json.dumps(stored(facts or as_is(root, cfg, gh)), indent=1, sort_keys=True) + '\n'
    text = formatted(root, cfg, AS_IS, text)
    if path.exists() and path.read_text(encoding='utf-8') == text:
        return False
    filesafe.put(root, path, text)
    return True


def settings_changes(cfg, f, root=None):
    """The settings adoption found a better value for: {setting: value}."""
    out = {}
    want = toolprofile.detect_profile(root) if root else ''  # the test tool the project's files show
    if want and want != cfg.get('gate_profile'):
        out['gate_profile'] = want
    if f['gate'].get('measured_seconds') and f['gate']['measured_seconds'] != cfg.get('gate_measured_seconds'):
        out['gate_measured_seconds'] = int(f['gate']['measured_seconds'])
    if f['label']['use'] != cfg['label']:
        out['label'] = f['label']['use']
    return out


def write_settings(cfg, root, builder, changes, out, extra=(), drop=()):
    """Put the found settings in the settings pull request (main's file with these values, plus `extra`)."""
    from onboarding import publish

    from sfk.common import config_path

    rel = os.path.relpath(str(config_path(root)), str(root))
    text, _sha = builder.file_on(cfg['main'], rel)
    try:
        body = json.loads(text or '')
    except ValueError:
        out('adopt: the settings on %s cannot be read, so nothing was proposed for them' % cfg['main'])
        return 0
    body = {k: v for k, v in dict(body, **changes).items() if k not in drop}  # `drop`: keys this version lacks
    text = formatted(root, cfg, rel, json.dumps(older.restamp(body), indent=2) + '\n')
    return publish.open_settings_pr(builder, cfg['main'], ([(rel, text)] if changes else []) + list(extra), out)


def gate_words(g):
    """In words, why the project's own gate cannot be trusted on main as it is ('' when it can): its servers did not
    start, or it failed on every run."""
    if g.get('servers_failed'):
        return words.say(
            'The servers the tests need did not start (%s)' % g['note'],
            'Nothing could be said about whether the tests pass on main as it is',
            'Fix the start command by answering the question about it in set-up, then run adopt again',
        )
    if g.get('not_run'):
        return words.say(
            'No command that runs the tests is set, so the tests were not run on main',
            'Nothing can be said about whether the project passes today, and no change can be judged against it',
            'Tell set-up the command that runs the tests, then run adopt again',
        )
    if g.get('runs') and not any(r['ok'] for r in g['runs']) and all(r.get('setup') for r in g['runs']):
        return words.say(
            "The project's install step (grade_setup_cmd) fails on main as it is, so its tests never ran%s"
            % (' (%s)' % g['runs'][0]['tail'] if g['runs'][0].get('tail') else ''),
            'Nothing can be said about whether the tests pass, and nothing the factory builds can be judged',
            'Fix the install step or its command (the setting grade_setup_cmd), then run adopt again',
        )
    if g.get('runs') and not any(r['ok'] for r in g['runs']):
        return words.say(
            "The project's own tests fail on main as it is%s"
            % (' (%s)' % g['runs'][0]['tail'] if g['runs'][0].get('tail') else ''),
            'Nothing the factory builds can be judged against a gate that is already red',
            (  # a fresh copy of main has no installed packages, which set-up's proof (it links them in) never shows
                'Name the command that installs the packages (grade_setup_cmd, for example npm ci), because a fresh '
                'copy of main has none installed, then run adopt again'
                if tool_missing(g['runs'][0])
                else 'Fix main first, or change the test command, then run adopt again'
            ),
        )
    return ''


def gate_notes(gh, cfg, root):
    """The page lines for a gate that is red (or could not start) on main as adoption found it, and the standing line
    for a gate whose tests set-up could not show to catch a fault (the owner accepted it), and what no gate guards (said
    as information): [] when all are fine, or adoption has not run."""
    from sfk import gateprofile, gates

    ok = cfg.get('gates_unproven_ok') or []
    notes = [
        words.say(
            'Set-up could not show that %s catch a fault, and you accepted that'
            % (
                'the tests of the gates named %s' % '; '.join(ok)
                if len(gateprofile.gates_of(cfg)) > 1
                else 'your tests'
            ),
            'A bad change to that code would be let through, and a change that touches only it says so in its grade',
            'Add a test that uses it, then run set-up again: it proves the gate and the kit opens the change',
        )
    ] * bool(ok)
    notes += [x for x in [gates.uncovered_note(root, cfg)] if x]
    try:
        facts = json.loads(tasks.show(root, 'refs/remotes/origin/' + cfg['main'], AS_IS) or '{}')
    except ValueError:
        return notes
    if not isinstance(facts, dict):  # an as-is file of another shape is said by the page's own line
        return notes
    from reporting import pagesays

    said = gate_words(pagesays.gate_of(facts)[0])  # a gate of another shape is counted by the page, not trusted here
    sha = git(root, 'rev-parse', 'refs/remotes/origin/' + cfg['main'], check=False).stdout.strip()
    return notes + ([said] if said and not gates.main_passes(gh, cfg, sha) else [])  # a newer word on main wins


def run(root, cfg, gh, out=print, builder=None):
    facts = as_is(root, cfg, gh, lambda words_: out('adopt: ' + words_))
    changed = write(root, cfg, gh, facts)
    f = facts
    said = gate_words(f['gate'])
    if said:  # the first thing adopt says
        out('adopt: ' + said)
    out(
        'adopt: %d landed, %d older commits, %d open pull requests (%d not ours, left alone)'
        % (
            len(f['landed']),
            f['before_adoption'].get('count', len(f['before_adoption']['commits'])),
            len(f['open_pull_requests']),
            sum(not x['ours'] for x in f['open_pull_requests']),
        )
    )
    if code := ownerwords.built(root, cfg):  # builds the map of main, which the page and doctor then read
        out('adopt: ' + code)
    if not f['landed']:
        out("adopt: nothing has landed through the factory yet, so the history below is the project's own")
    changes = settings_changes(cfg, f, root)
    if not toolprofile.detect_profile(root) and not cfg.get('gates'):
        out(
            'adopt: I could not tell which test tool the project uses, so its gate runs as the profile %s says'
            % cfg['gate_profile']
        )
    mine = (Path(root) / AS_IS).read_text(encoding='utf-8')
    on_main = tasks.show(root, 'refs/remotes/origin/' + cfg['main'], AS_IS)
    extra = [(AS_IS, mine)] if mine != on_main else []  # the facts reach main in the same pull request, not by hand
    if (changes or extra) and builder is not None:
        n = write_settings(cfg, root, builder, changes, out, extra)
        if n and extra and not on_main:  # the pull request brings the record
            (Path(root) / AS_IS).unlink(missing_ok=True)
        if n:
            out(
                'adopt: proposed in settings pull request #%d: %s (merge it yourself when it looks right)'
                % (n, ', '.join(['%s = %s' % kv for kv in sorted(changes.items())] + [AS_IS for _ in extra]))
            )
    elif changes:
        out(
            'adopt: found better values (%s), but no builder account is named here to open the settings pull request: '
            'run set-up again to give the builder account and its token, then run adopt again'
            % ', '.join('%s = %s' % kv for kv in sorted(changes.items()))
        )
    gone = 'is not kept on this computer: the settings pull request carries it'  # it was taken off the disk after all
    out('adopt: %s %s' % (AS_IS, ('written' if changed else 'unchanged') if (Path(root) / AS_IS).exists() else gone))
    if f['gate']['unstable']:
        out('adopt: the gate passed once and failed once on main: it is unstable (the page says so too)')
    if f['label']['why']:
        out('adopt: ' + f['label']['why'])
    return f
