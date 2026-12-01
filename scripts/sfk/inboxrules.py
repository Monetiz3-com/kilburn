"""What in the inbox decides, kept in the core: whose words an item is, which proposals may be shown or acted on at all,
which presses a proposal offers, which question may be answered, whether what an item was closed with is still true
and whether two open items disagree. The package beside the core only keeps the words, shows them and does what is
decided here."""

import re

from . import leaks
from .common import DEFAULTS, agent_logins, maker

KINDS = ('question', 'clarification', 'new requirement', 'instruction', 'not-actionable')
CHANGES = ('clarification', 'new requirement')  # the kinds of proposal that change a requirement of the plan
ACTS = (*CHANGES, 'question', 'instruction')  # the kinds the owner's yes sets going: 'not-actionable' is only dropped
POINTERS = ('requirement', 'card', 'answer', 'dropped')
PROPOSAL_KEYS = {'kind', 'reqs', 'text', 'conflicts', 'hash'}  # any other key is refused when acting, but an
# instruction's scope and value
MAX_TEXT = 300
PLAN_OWN = ('docs/plan/', 'docs/program/PRD.md')
SCOPES = re.compile(r'^(team|pace|card:\d+|role:\w+|side:(primary|secondary)|first:\d+|other:\d+)$')
SETTINGS = {k for k in DEFAULTS if '_' in k}  # a setting named in words, such as max_failures
CONTROL = re.compile(r'\b(control/\S+|halt|takeover|pause the team)\b')
FILE = re.compile(r'\S+/\S*|\S+\.(?:py|json|md|yml|yaml|toml|sh|txt)\b')


def contained(cfg):
    """Real work with agents in a container: the one case where no agent can be writing as the owner's own account."""
    from . import sandbox

    return cfg.get('mode') == 'real' and sandbox.runtime(cfg) != 'none'


def provenance(cfg, issue, run):
    """'relayed' for a run or an agent's account. Otherwise 'not confirmed' BY DEFAULT: an item is the owner's words
    ('owner') only where the kit can show the writing account could not be an agent's: real work with agents in a
    container. Practice mode and the owner's own computer put an agent in the owner's own sign-in."""
    who = ((issue.get('user') or {}).get('login') or '').lower()
    if run or who in agent_logins(cfg):
        return 'relayed'
    owners = {str(o).lower() for o in cfg.get('owners') or []}
    return 'owner' if who in owners and contained(cfg) else 'not confirmed'


def problem(cfg, p, acting=False):
    """'' when the proposal may be shown to the owner, else the plain reason it may not: its kind, no secret, no name
    of a setting, a control or a file outside the plan's own. With `acting` (the owner's yes is about to set it going)
    it is held to more: a kind that can act, no key beyond the proposal's own, one short line of words that cannot
    pass for a mark of the machine's, no private name or path, and the requirement it changes named as it should be."""
    if not isinstance(p, dict) or p.get('kind') not in KINDS:
        return 'it is not one of the kinds a proposal may be'
    words = p.get('text')
    text = ' '.join([str(words or '')] + [str(x) for x in p.get('reqs') or []])
    if leaks.scan_text(text, [], leaks.engine(cfg)):
        return 'it holds a secret'
    if SETTINGS & set(re.findall(r'[A-Za-z_]+', text)):
        return 'it names a setting'
    if p['kind'] != 'instruction' and CONTROL.search(text):
        return 'it names a control'
    if p['kind'] == 'instruction' and not SCOPES.match(str(p.get('scope') or '')):
        return 'it names a control the owner may not give from here'
    if any(not tok.startswith(PLAN_OWN) for tok in FILE.findall(text)):
        return "it names a file outside the plan's own"
    if not acting:
        return ''
    from . import plan, queue  # (here: plan reaches the page, which reaches the inbox)

    reqs = p.get('reqs') or []
    if p['kind'] not in ACTS:
        return 'it is something that is only dropped'
    if set(p) - PROPOSAL_KEYS - ({'scope', 'value'} if p['kind'] == 'instruction' else set()):
        return 'it names something the inbox may not change on its own'
    if not isinstance(words, str) or not words.strip() or len(words) > MAX_TEXT or '\n' in words:
        return 'its words are empty, too long or on more than one line'
    if '<!--' in words or '`' in words or queue.neutralised(words) != words or leaks.local_refs(text):
        return 'its words look like a mark of the machine, or hold a private name or path'
    if p['kind'] == 'new requirement' and cfg.get('id_pattern'):
        return 'your plan has its own kind of ids, so this line has to be added to it by hand'
    if p['kind'] in CHANGES:  # a clarification names exactly the one requirement it changes; a new one may name its kin
        if not isinstance(reqs, list) or (p['kind'] == 'clarification' and len(reqs) != 1):
            return 'it does not name exactly the requirement it changes'
        if any(not plan.REQ_LINE.match('- %s: x' % r) for r in reqs):
            return 'it names something that is not a requirement'
    return ''


def presses(proposal):
    """What the owner may press on a proposal: nothing to do with it but drop, or approve and drop."""
    return ['drop'] if proposal.get('kind') == 'not-actionable' else ['approve', 'drop']


def waiting_question(rows, n):
    """The row of run's question `n` that the team is waiting on, or None: only such a question can be answered."""
    return next((r for r in rows if r['n'] == n and r['kind'] == 'question' and r['state'] == 'waiting'), None)


def parse(pointer):
    """('requirement', 'R-41') for `requirement:R-41`; ('', '') for anything that is not one of the four forms."""
    kind, _, ref = str(pointer or '').partition(':')
    return (kind, ref.strip()) if kind in POINTERS and ref.strip() else ('', '')


def holds(gh, cfg, root, item, pointer):
    """Is what an item was closed with true now? A requirement of the plan on main that is not retired, a card the queue
    opened, an answer the machine wrote on the item, or the owner's own drop (their whole record history of it)."""
    from . import approvals, plan, queue, tasks

    kind, ref = parse(pointer)
    if kind == 'requirement':
        text = tasks.show(root, 'refs/remotes/origin/' + cfg['main'], plan.PRD) or ''
        return ref in plan.requirement_texts(text) and ref not in {
            r for r, _, gone in plan.requirement_lines(text) if gone
        }
    if kind == 'card':
        return ref.isdigit() and int(ref) in {
            c['number'] for c in queue.opened(gh, cfg).values() if c.get('state_reason') != 'not_planned'
        }  # a card closed as not planned is no card the item became
    if kind == 'answer':
        return any(
            str(c.get('id')) == ref and ((c.get('user') or {}).get('login') or '').lower() == maker(cfg)
            for c in gh.comments(item['n'])
        )
    if kind == 'dropped':
        records, _ = approvals.open_store(cfg, root)
        mine = approvals.records_of(records, cfg, approvals.item('inbox', item['n'], ref)) if records else []
        return any(r['value'] == 'drop' and r['version'] == ref for r in mine)
    return False


def open_item(item):
    return item.get('state') in ('open', 'waiting')


def reqs_of(item):
    return [r for r in ((item.get('proposal') or {}).get('reqs') or []) if isinstance(r, str)]


def changes(item):
    return open_item(item) and (item.get('proposal') or {}).get('kind') in CHANGES


def disagreements(cfg, root, items):
    """[(kind, item numbers, requirement, the plan's line or None)]: pairs of open items that propose different things
    for one requirement, and each item whose proposal names a requirement it disagrees with (`proposal.conflicts`)."""
    from . import plan, tasks

    out, mine = [], [i for i in items if changes(i)]
    for n, a in enumerate(mine):
        for b in mine[n + 1 :]:
            shared = sorted(set(reqs_of(a)) & set(reqs_of(b)))
            if shared and a['proposal'].get('hash') != b['proposal'].get('hash'):
                out.append(('items', (a['n'], b['n']), shared[0], None))
    lines = plan.requirement_texts(tasks.show(root, 'refs/remotes/origin/' + cfg['main'], plan.PRD) or '')
    return out + [
        ('plan', (i['n'],), r, lines[r]) for i in mine for r in i['proposal'].get('conflicts') or [] if r in lines
    ]


def tangled(cfg, root, items, item):
    """Does this item disagree with another open item or with the plan? Then it is not used until the owner decides."""
    return any(item['n'] in numbers for _, numbers, _, _ in disagreements(cfg, root, items))


def open_plan_change(gh, mark):
    """`mark` (the machine's routed mark, or None) while the plan change it names is still open, else None: a plan
    change closed without landing leaves the item free to be said yes to again."""
    return mark if mark and gh.pr(int(mark.group(2))).get('state') == 'open' else None


def landed(item, rid, prd_lines):
    """Is requirement `rid` in the plan on main as the item proposed it (`prd_lines` is {id: line})?"""
    text = ((item.get('proposal') or {}).get('text') or '').strip()
    line = re.sub(r'\s*\(spec:[^)]*\)\s*$', '', re.sub(r'^-\s*[^:]+:\s*', '', prd_lines.get(rid, ''))).strip()
    return bool(text) and line == text
