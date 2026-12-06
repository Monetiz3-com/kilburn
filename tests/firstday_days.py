"""Stretches of the first day that more than one walk begins with, so that each is written once."""

import json
import re

import firstday
import firstday_shapes as shapes
from firstday_steps import ANSWERS, ONE_FAMILY, TYPED_PRACTICE

OWNER = {'tty': True}  # the owner's own commands are typed at a terminal


def fill_contract(req):
    """The owner's answers for the goal contract the template asks for (a project with no landed build)."""
    for want, say in (
        ('<what must never happen>', 'a count that is wrong'),
        ('<where it runs, in a phrase>', 'a laptop'),
        ('<who or what judges the result>', 'the owner'),
        ('<what the final observer sees that decides pass or fail>', 'the count printed on the screen'),
    ):
        req = req.replace(want, say)
    return req


def tiny_plan(d):
    """What the owner and the chat write into the plan files: one requirement and one task, no placeholder left."""
    prd = (d.project / 'docs/program/PRD.md').read_text()
    prd = prd.replace(
        '<describe what the user gets, in a sentence a test can decide>', 'A caller who counts None gets 0.'
    )
    prd = prd.replace(
        '<describe the parts, the data and where it runs, in a few lines>', 'A single module, tally/count.py.'
    )
    prd = re.sub(r'<[^\n]*write None\. when there (?:are none|is none)>', 'None.', prd)
    prd = prd.replace('- TBD: None.', 'None.')
    (d.project / 'docs/program/PRD.md').write_text(prd)
    task = {
        'id': 'T-1',
        'title': 'Count an absent list',
        'goal': 'count(None) returns 0',
        'acceptance': ['count(None) returns 0 and count([1, 2]) returns 2'],
        'paths': ['tally/count.py'],
        'risk': [],
        'depends': [],
        'requirements': ['R-1'],
        'must_not': 'change the public name count',
        'undo': 'revert the commit',
        'size': 10,
    }
    wave = {'wave': 1, 'requirements': ['R-1'], 'tasks': [task]}
    (d.project / 'docs/plan/wave-1.json').write_text(json.dumps(wave, indent=2) + '\n')
    req = (d.project / 'docs/plan/requirement.md').read_text()
    req = fill_contract(req.replace("<write the requirement in the owner's own words>", 'Counting None gives 0.'))
    req = req.replace('- <name each decision and who made it>', '- None.')
    req = re.sub(r'- TBD: <[^>\n]*>', '- None.', req)
    (d.project / 'docs/plan/requirement.md').write_text(req)


def clean_day_to_the_plan(r=None, family='claude', chat='claude'):
    """The clean small project, from nothing to an open plan change: set-up, the settings merged, the cut-over and
    protect, install for both tools, the tiny plan checked and opened. Returns the Day; each command's result is kept
    in `r` (a dict) under its name."""
    r = {} if r is None else r
    files, executable, kept = shapes.clean_small()
    d = firstday.Day(files, executable, kept=kept)
    answers = dict(
        ANSWERS, project='existing'
    )  # one tool, claude, does every job (the one guard the kit has seen work)
    if family == 'default':  # Claude Code builds, Codex reviews: two families, the chat is the one named
        answers.update(builder_model='claude', reviewer_model='gpt')
    answers['tool'] = chat
    if family == 'codex':  # the other tool builds and reviews (its guard is a stand-in, shown or not by what it prints)
        answers.update(builder_model='gpt', reviewer_model='gpt')
    typed = [x for x in TYPED_PRACTICE if not (family == 'default' and x == ONE_FAMILY)]
    r['setup'] = d.run('setup', answers=answers, typed=typed, limit=240, **OWNER)
    d.merge(1)
    d.store_tokens()
    cut = [(r'type its name', 'cutover')]
    none_said(d)
    r['cutover 1'] = d.run('cutover', typed=cut, **OWNER)
    d.merge(2)
    r['cutover 2'] = d.run('cutover', typed=cut, **OWNER)
    r['protect'] = d.run('protect', '--apply')
    d.merge(3)
    r['cutover 3'] = d.run('cutover', typed=cut, **OWNER)
    r['install claude'] = d.run('install', '--tool', 'claude-code')
    r['install codex'] = d.run('install', '--tool', 'codex')
    tiny_plan(d)
    r['plan check'] = d.run('plan', 'check')
    r['plan open 1'] = d.run('plan', 'open')
    digest = re.search(r'names --yes (\w+)', r['plan open 1'].out)
    if digest:  # the owner is asked to say yes to names: says it, then opens again
        r['names'] = d.run(
            'names', '--yes', digest.group(1) if digest else 'none', typed=[(r'type its name', 'yes')], **OWNER
        )
        r['plan open'] = d.run('plan', 'open')
    else:  # nothing was asked: the first open opened the plan
        r['plan open'] = r['plan open 1']
    return d


def landed(d):
    """Whether the card's change is on main: the project's count handles None."""
    firstday.git(d.project, 'fetch', '-q', 'origin')
    return 'None' in firstday.git(d.project, 'show', 'origin/main:tally/count.py', check=False)


def advance(d, rounds=16, r=None):
    """One card, through the real command line: the runner and the checks machine a pass at a time, and each time the
    page
    prints a line for the owner to type (`approve-local`), the owner types it at a pseudo-terminal. Stops when the
    change is
    on main. Returns the number of rounds it took, or None (the commands are kept in the Day's log)."""
    typed, r = set(), {} if r is None else r
    for n in range(rounds):
        r['run %d' % n] = d.run('run', '--once')
        r['machine %d' % n] = d.run('machine', '--once')
        body = d.on_github('page_body')
        for item, version, value in re.findall(r'approve-local --item (\S+) --version (\w+) --value (\w+)', body):
            if (item, version) not in typed:
                typed.add((item, version))
                name = [(r'type its name \(([^)]+)\)', lambda m: m.group(1))]
                r['approve %s' % item] = d.run(
                    'approve-local', '--item', item, '--version', version, '--value', value, typed=name, **OWNER
                )
        if landed(d):
            return n + 1
    return None


# ---- the adoption of a half-built project (tests/test_the_whole_adoption.py)
OLD_AGENT, A_PERSON = 'old-agent', 'a-person'
CHECK_CMD = 'python3 -m unittest discover -s tests -p "test_*.py"'
LATER = 'waits until the cut-over has handed landing to the factory'
PRS = (
    (OLD_AGENT, 'shop/refunds.py', 'Refunds, written by the old agent'),
    (OLD_AGENT, 'shop/tax.py', 'Tax by country, written by the old agent'),
    (OLD_AGENT, 'web/src/discount.ts', 'Discount codes, written by the old agent'),
    (A_PERSON, 'docs/NOTES.md', 'Notes on the order flow, by a person'),
)


def evidence(d, wrong=False):
    """The chat's verdicts on the old task list, as a file: one task that exists, one claimed done that is not there,
    and (when `wrong`) a verdict whose quoted line is not in the file it names."""
    tasks = [
        {
            'task': 'T-03',
            'verdict': 'exists',
            'file': 'shop/orders.py',
            'quote': 'return sum(price * qty for price, qty in lines)',
        },
        {'task': 'T-04', 'verdict': 'nothing', 'file': '', 'quote': ''},
        {
            'task': 'T-08',
            'verdict': 'partly',
            'file': 'web/src/format.ts',
            'quote': 'export function describe(line: Line): string {',
        },
    ]
    if wrong:
        tasks.append(
            {
                'task': 'T-06',
                'verdict': 'exists',
                'file': 'shop/invoices.py',
                'quote': 'return due_date(order_id) + thirty_days',
            }
        )
    else:
        tasks.append(
            {'task': 'T-05', 'verdict': 'exists', 'file': 'shop/invoices.py', 'quote': 'return "INV-%05d" % order_id'}
        )
    path = d.base / 'evidence.json'
    path.write_text(json.dumps({'tasks': tasks, 'left_out': []}))
    return path


def shop_plan(d, area='root'):
    """What the owner and the chat write into the plan files for the first wave: one requirement of one area (cancel an
    order), a task for it, a trace for every requirement the old list gave, each the later list's reason."""
    prd = (d.project / 'docs/program/PRD.md').read_text()
    prd = prd.replace(
        '- R-1: <describe what the user gets, in a sentence a test can decide>',
        '- R-1: A shop owner can cancel an open order, and its status then reads cancelled.',
    )
    prd = prd.replace('<describe the parts, the data and where it runs, in a few lines>', 'A Python package, shop.')
    prd = re.sub(r'<[^\n]*write None\. when there (?:are none|is none)>', 'None.', prd)
    prd = prd.replace('- TBD: None.', 'None.')
    later = '\n'.join('- R-%d: %s' % (n, LATER) for n in range(2, 15))  # the thirteen tasks not yet done
    prd = re.sub(r'(## Later\n\n)[^\n]*\n', lambda m: m.group(1) + later + '\n', prd)
    (d.project / 'docs/program/PRD.md').write_text(prd)
    req = (d.project / 'docs/plan/requirement.md').read_text()
    req = fill_contract(
        req.replace("<write the requirement in the owner's own words>", 'The shop must let an owner cancel an order.')
    )
    req = req.replace('- <name each decision and who made it>', '- None.')
    req = re.sub(r'- TBD: <[^>\n]*>', '- None.', req)
    (d.project / 'docs/plan/requirement.md').write_text(req)
    task = {
        'id': 'T-1',
        'title': 'Cancel an order',
        'goal': 'cancel_order returns the order with the status cancelled',
        'acceptance': ['cancel_order returns an order whose status is cancelled and order_total still adds the lines'],
        'paths': ['shop/orders.py'],
        'risk': [],
        'depends': [],
        'requirements': ['R-1'],
        'must_not': 'change the name order_total',
        'undo': 'revert the commit',
        'size': 10,
    }
    wave = {'wave': 1, 'requirements': ['R-1'], 'tasks': [task]}
    (d.project / 'docs/plan/wave-1.json').write_text(json.dumps(wave, indent=2) + '\n')
    trace = {}
    for n in range(2, 15):
        trace['R-%d' % n] = {'nothing_exists': 'searched the code for this requirement: nothing yet'}
    trace['R-1'] = {
        'touches': [{'path': 'shop/orders.py', 'quote': 'def order_total(lines):'}],
        'missing': 'there is no function that cancels an order',
    }
    for n, path, line in (
        (2, 'shop/orders.py', 'def order_total(lines):'),
        (3, 'shop/invoices.py', 'def invoice_number(order_id):'),
    ):
        trace['R-%d' % n] = {
            'touches': [{'path': path, 'quote': line}],
            'unserved': {area: 'already there in the old project; nothing in the first wave changes it'},
        }
    (d.project / 'docs/plan/trace.json').write_text(json.dumps(trace, indent=2) + '\n')


def half_built_day(r):
    """The adoption of the half-built project, in order, as far as the plan is opened: set-up in place (practice, the
    default arrangement, the chat in Codex), the old agent's three pull requests and a person's, install, adopt (its
    settings merged), the map, the old plan read (the wrong verdict refused, then the right ones), the plan written and
    opened. Each command's result is kept in `r`; the pull requests' numbers in `r['prs']`. Returns the Day."""
    files, executable, kept = shapes.half_built()
    d = firstday.Day(files, executable, kept=kept)
    answers = dict(
        ANSWERS, project='existing', tool='codex', builder_model='claude', reviewer_model='gpt', test_cmd=CHECK_CMD
    )
    answers.update(old_agent_accounts=OLD_AGENT, old_queue_label='agent-ready', old_queue_workflow='auto-merge.yml')
    lines = [(r'Write exactly this line', 'n')] * 2
    typed = [x for x in TYPED_PRACTICE if x != ONE_FAMILY] + lines
    r['setup'] = d.run('setup', answers=answers, typed=typed, limit=240, **OWNER)
    d.merge(1)
    d.store_tokens()
    r['prs'] = {}
    for n, (who, path, title) in enumerate(PRS):
        number = d.open_pr_as(who, 'old-%d' % n, path, '# %s\n' % path, title)
        r['prs'][number] = who
        if who == OLD_AGENT:
            d.on_github('label', number, 'agent-ready')
    r['install codex'] = d.run('install', '--tool', 'codex')
    r['install claude'] = d.run('install', '--tool', 'claude-code')
    r['adopt'] = d.run('adopt')
    settings = re.search(r'settings pull request #(\d+)', r['adopt'].out)
    if settings:
        d.merge(int(settings.group(1)))
    r['map show'] = d.run('map', 'show')  # it makes the map in the kit's own state folder the first time
    r['oldplan look'] = d.run('oldplan', 'look', readonly=True)
    r['oldplan take'] = d.run('oldplan', 'take', 'ROADMAP.md', '--under', 'Tasks', typed=[(r'yes', 'yes')], **OWNER)
    r['evidence wrong'] = d.run('oldplan', 'evidence', str(evidence(d, wrong=True)), typed=[(r'yes', 'yes')], **OWNER)
    r['evidence'] = d.run(
        'oldplan',
        'evidence',
        str(evidence(d)),
        typed=[(r'names of tasks not done', ''), (r'yes', 'yes')],
        **OWNER,
    )
    shop_plan(d)
    r['plan check'] = d.run('plan', 'check')
    r['plan open 1'] = d.run('plan', 'open')
    digest = re.search(r'names --yes (\w+)', r['plan open 1'].out)
    if digest:
        r['names'] = d.run('names', '--yes', digest.group(1), typed=[(r'type its name', 'yes')] * 2, **OWNER)
        r['plan open'] = d.run('plan', 'open')
    else:
        r['plan open'] = r['plan open 1']
    return d


def none_said(d):
    """The owner says, typed, that the old process has no queue label, no timed workflow and no agent accounts (the
    settings of these projects leave all three empty, and the cut-over does not pass a step it cannot check)."""
    for kind in ('label', 'workflow', 'agents'):
        d.run(
            'cutover',
            '--none',
            kind,
            typed=[(r'type its name', 'cutover'), (r'Type exactly', 'there is no old ' + kind)],
            **OWNER,
        )


def cutover_through(d, said):
    """The cut-over, one command at a time, the owner doing what each refusal says: the timed workflow that merges is
    taken off main, the old queue's label off the old agents' changes, their changes closed (not the person's), the
    settings change that makes the factory the lander merged, main protected. `said` collects each command's result
    in order (the refusals are what the owner reads). Returns True when the last line says every step is done."""
    cut = [(r'type its name', 'cutover')]
    git = lambda *a: firstday.git(d.project, *a)  # noqa: E731
    none_said(d)
    for _ in range(14):
        x = d.run('cutover', typed=cut, **OWNER)
        said.append(x)
        out = x.out
        if 'every step is done' in out:
            return True
        if 'workflows on a timer' in out and 'auto-merge.yml' in out:
            git('checkout', '-q', '-b', 'owner-no-timer')
            git('rm', '-q', '.github/workflows/auto-merge.yml')
            git('commit', '-q', '-m', 'Remove the old timer')
            git('push', '-q', 'origin', 'owner-no-timer')
            opened = d.on_github('agent_pr', 'the-owner', 'owner-no-timer', 'main', 'Remove the old timer', 'No timer')
            d.merge(opened['number'])
            git('checkout', '-q', 'main')
            d.pull()
        elif 'still has changes labelled' in out:
            for n in sorted(re.findall(r'#(\d+)', out.split('labelled')[1].split('\n')[0])):
                d.on_github('unlabel', n, 'agent-ready')
        elif 'old agents still have open changes' in out:
            for n in re.findall(r'#(\d+)', out.split('still have open changes')[1].split('\n')[0]):
                d.on_github('close_issue', n)
        elif 'protect --apply' in out:
            said.append(d.run('protect', '--apply'))
            more = re.findall(r'opened pull request #(\d+)', said[-1].out)
            for n in more:
                d.merge(int(n))
        elif re.search(r'settings pull request #\d+', out):
            d.merge(int(re.findall(r'settings pull request #(\d+)', out)[-1]))
            d.pull()
    return False


# ---- the adoption of a large half-built project (tests/test_the_whole_adoption_large.py)
SCAN_BYTES = '2000'  # the scan budget the walk lowers (FACTORY_SCAN_BYTES): the deploy scan is cut
VOUCH = 'I have checked: nothing here goes live'
REACH = 'no, nothing here reaches a cloud'
NOT_LIVE = 'no, nothing goes live here'


def timed(r, key, d, *args, **more):
    """One command of the walk, with the seconds it took kept in `r[key + ' seconds']`."""
    done = d.run(*args, **more)
    r[key] = done
    r[key + ' seconds'] = done.seconds
    return done


def large_day(r, scale=20000, cut=False, cloud='aws'):
    """The adoption of the large half-built project, as far as the plan is opened: set-up in practice with the owner's
    typed reach no, the typed vouch over a cut scan and the typed `nothing goes live` ("partly read"), the settings
    merged, doctor, the four open pull requests, install, adopt, the old plan, the plan written and opened with the
    names said yes to. Each command's result is kept in `r`, with its seconds. Returns the Day."""
    files, executable, kept = shapes.half_built_large(scale)
    d = firstday.Day(files, executable, kept=kept, cloud=cloud)
    if cut:  # the deploy scan's budget is lowered: the scan is cut, and the owner's own check is "partly read"
        d.extra_env['FACTORY_SCAN_BYTES'] = SCAN_BYTES
    answers = dict(
        ANSWERS, project='existing', tool='codex', builder_model='claude', reviewer_model='gpt', test_cmd=CHECK_CMD
    )
    typed = [x for x in TYPED_PRACTICE if x != ONE_FAMILY and 'go live' not in x[0]]
    typed += [(r'Write exactly this line', 'n')] * 2
    typed += [
        (r'Can any command of this project', 'no'),
        (r'does anything build or go live', 'no'),
        (r'larger than the scan reads', VOUCH),
        (r'type its name \(no, nothing goes live here\)', NOT_LIVE),
        (r'type its name \(%s\)' % re.escape(VOUCH), VOUCH),
        (r'type its name \(no, nothing here reaches a cloud\)', REACH),
        (r'Accept that your tests were not shown', 'y'),
    ]
    timed(r, 'setup', d, 'setup', answers=answers, typed=typed, limit=900, **OWNER)
    if 'opened the settings pull request' not in r['setup'].out:  # set-up stopped: nothing of the rest can be walked
        return d
    d.merge(1)
    d.store_tokens()
    timed(r, 'doctor', d, 'doctor', limit=600)
    if any(
        x.startswith('PROBLEM') for x in r['doctor'].out.split('\n')
    ):  # the answer is void after the merge: the owner runs set-up again and says it again
        timed(r, 'setup again', d, 'setup', answers=answers, typed=typed, limit=900, **OWNER)
        again = re.search(r'settings pull request #(\d+)', r['setup again'].out)
        if again:
            d.merge(int(again.group(1)))
        timed(r, 'doctor again', d, 'doctor', limit=600)
    r['prs'] = {}
    for n, (_, path, title) in enumerate(PRS):  # a person's four: no old agent, no old label
        r['prs'][d.open_pr_as(A_PERSON, 'old-%d' % n, path, '# %s\n' % path, title)] = A_PERSON
    timed(r, 'install codex', d, 'install', '--tool', 'codex')
    timed(r, 'install claude', d, 'install', '--tool', 'claude-code')
    timed(r, 'adopt', d, 'adopt', limit=900)
    settings = re.search(r'settings pull request #(\d+)', r['adopt'].out)
    if settings:
        d.merge(int(settings.group(1)))
    timed(r, 'map show', d, 'map', 'show', limit=600)
    timed(r, 'oldplan look', d, 'oldplan', 'look', readonly=True)
    timed(r, 'oldplan take', d, 'oldplan', 'take', 'ROADMAP.md', '--under', 'Tasks', typed=[(r'yes', 'yes')], **OWNER)
    timed(
        r,
        'evidence',
        d,
        'oldplan',
        'evidence',
        str(evidence(d)),
        typed=[(r'not done', ''), (r'yes', 'yes')],
        **OWNER,
    )
    shop_plan(d, area='(small)')  # the map's own name of the small parts of a large project
    timed(r, 'plan check', d, 'plan', 'check')
    timed(r, 'plan open 1', d, 'plan', 'open', limit=600)
    digest = re.search(r'names --yes (\w+)', r['plan open 1'].out)
    if digest:
        timed(r, 'names', d, 'names', '--yes', digest.group(1), typed=[(r'type its name', 'yes')] * 4, **OWNER)
        timed(r, 'plan open', d, 'plan', 'open', limit=600)
    else:
        r['plan open'] = r['plan open 1']
    return d


def cutover_large(d, r):
    """The cut-over of a project whose settings name no old queue label, no old workflow and no old agents: the owner
    says so, typed (`--none label`, `--none workflow`, `--none agents`), then the steps one at a time (the timed
    workflow comes off main). Returns the commands, in order."""
    words = {
        'label': 'there is no old label',
        'workflow': 'there is no old workflow',
        'agents': 'there is no old agents',
    }
    said = []
    for what, typed_words in words.items():
        said.append(
            d.run(
                'cutover',
                '--none',
                what,
                typed=[(r'type its name', 'cutover'), (r'Type exactly', typed_words)],
                **OWNER,
            )
        )
    r['cutover'] = said
    r['cutover done'] = cutover_through(d, said)
    return said
