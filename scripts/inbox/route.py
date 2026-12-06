"""Routing a confirmed inbox item into the paths the plan already has. It acts only after the owner's yes for this exact
item and proposal, and it checks the proposal again here: what a program proposed is never taken on trust.

- a clarification changes the line of a requirement; a new requirement is a new line (and an entry on the later list
  until the planner cuts its tasks): both through a plan change the owner still approves like any other;
- a question is answered in a comment on the item, from what the proposal holds;
- an instruction to the team waits for the controls (their own item), and says so."""

import re
import shutil
import tempfile
from pathlib import Path

from hostos import textio

from sfk import inboxrules as rules
from sfk.common import FactoryError, git, maker

from . import close, store
from . import routewords as words

ROUTED = '<!-- factory-inbox-routed %s %s -->'  # the requirement, and the plan pull request opened for it
ROUTED_RE = re.compile(r'<!-- factory-inbox-routed (\S+) (\d+) -->')
WAITS = '<!-- factory-inbox-waits controls -->'
WAITS_RE = re.compile(re.escape(WAITS))


def scratch(root, cfg):
    """A clone of the project of its own, on main, so the owner's own working folder is never touched. Only the plan's
    files are written (`queue.plan_files`: never the project's code, however large), and a clone that fails leaves no
    folder behind."""
    from sfk import queue  # (here: the page imports this package, and the queue reaches the page)

    folder = Path(tempfile.mkdtemp(prefix='factory-inbox-'))
    where = folder / 'p'
    try:
        git(
            root,
            'clone',
            '-q',
            '--no-checkout',
            git(root, 'config', '--get', 'remote.origin.url').stdout.strip(),
            str(where),
        )
        git(where, 'sparse-checkout', 'set', '--no-cone', *queue.plan_files(cfg))
        git(where, 'checkout', '-q')
        for key, default in (('user.name', 'factory'), ('user.email', 'factory.noreply')):
            git(where, 'config', key, git(root, 'config', '--get', key, check=False).stdout.strip() or default)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder, where


def into_plan(gh, cfg, root, item, out):
    """A clarification or a new requirement, as a plan change. ('routed' | 'waits', the sentence)."""
    from sfk import plan  # (here: the page imports this package, and plan reaches the page)

    proposal = item['proposal']
    folder, where = scratch(root, cfg)
    try:
        path = where / plan.PRD
        prd = path.read_text(encoding='utf-8')
        rid = proposal['reqs'][0] if proposal['kind'] == 'clarification' else plan.next_requirement_id(where, prd)
        textio.write_text(path, plan.edited_prd(prd, proposal, rid, words.NEW_REQUIREMENT_WHY))
        if plan.run(where, cfg, out=lambda *_: None):
            return 'waits', words.plan_waits('your plan has a problem of its own that has to be fixed first')
        try:
            _, pr = plan.open_change(
                where, cfg, gh, 'plan', out=lambda *_: None, note='From inbox item #%d.' % item['n']
            )
        except FactoryError:
            return 'waits', words.plan_waits('another plan change is still open')
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    line = words.routed(rid, pr)
    gh.comment(item['n'], '%s\n\n%s' % (line, ROUTED % (rid, pr)))
    out(line)
    return 'routed', line


def answer(gh, cfg, root, item, out):
    from sfk import queue  # (here: the page imports this package, and plan reaches the page)

    gh.comment(item['n'], words.answered(queue.neutralised(item['proposal']['text'].strip())))
    mine = [c for c in gh.comments(item['n']) if ((c.get('user') or {}).get('login') or '').lower() == maker(cfg)]
    done, line = close.close(gh, cfg, root, item, 'answer:%s' % mine[-1]['id'])
    return ('closed' if done else 'waits'), line


def controls(gh, cfg, root, item, out):
    """Until the controls exist: the item says it waits for them, once."""
    if not store.mark_of(gh, cfg, item['n'], WAITS_RE):
        gh.comment(item['n'], '%s\n\n%s' % (words.waits_for_controls(), WAITS))
    return 'waits', words.waits_for_controls()


def apply(gh, cfg, root, item, items, out=print):
    """What the owner's yes does: ('closed' | 'routed' | 'waits' | 'refused', the sentence for the owner). The yes was
    read and checked by the approvals; here the proposal is looked at again, and an item that disagrees with another
    open item or with the plan is not used."""
    why = rules.problem(cfg, item.get('proposal'), acting=True)
    if why:
        return 'refused', words.not_usable(why)
    if rules.tangled(cfg, root, items, item):
        return 'refused', words.not_usable('it does not agree with another item or with the plan')
    kind = item['proposal']['kind']
    if kind in rules.CHANGES:
        sent = rules.open_plan_change(gh, store.mark_of(gh, cfg, item['n'], ROUTED_RE))  # one plan change at a time
        return ('routed', words.routed(*sent.groups())) if sent else into_plan(gh, cfg, root, item, out)
    return (answer if kind == 'question' else controls)(gh, cfg, root, item, out)


def settle(gh, cfg, root, items, out=print):
    """Every pass: close the items whose plan change has landed (their requirement is in the plan on main as the item
    proposed). Returns the numbers closed."""
    from sfk import plan, tasks  # (here: the page imports this package, and plan reaches the page)

    closed = []
    lines = plan.requirement_texts(tasks.show(root, 'refs/remotes/origin/' + cfg['main'], plan.PRD) or '')
    for item in items:
        if item.get('state') not in ('open', 'waiting'):
            continue
        m = store.mark_of(gh, cfg, item['n'], ROUTED_RE)  # the machine's own mark: no one else's comment counts
        if m and rules.landed(item, m.group(1), lines):
            done, line = close.close(gh, cfg, root, item, 'requirement:%s' % m.group(1))
            if done:
                closed.append(item['n'])
                out(line)
    return closed
