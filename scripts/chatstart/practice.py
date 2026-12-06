"""`factory practice`: for each step of docs/PRACTICE.md, shown (with the evidence found), not shown yet, or shown to
have failed, read from the records and GitHub since the walk's start (`--start`). What only the owner can see is asked
at a terminal and kept apart. `--record` writes one file to paste back. Nothing in the kit reads that file."""

import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from hostos import textio

SHOWN, NOT, FAILED, SAID = 'shown', 'not shown yet', 'shown to have failed', 'seen by the owner'
SETUP = 'Did set-up say an earlier set-up did not finish, and offer to take back its files?'
CHAT = 'When the chat was asked to run `factory resume`, was it refused with words telling you to type it yourself?'
PUSH = 'Was the push refused, with words telling you to revoke or rotate the token?'
# (id, the items of docs/REAL-RUN.md it settles, the question only a person can answer, or '')
STEPS = (
    ('card-landed', (1, 4), ''),
    ('setup-killed', (18,), SETUP),
    ('pause-resume', (36,), ''),
    ('halt-lifted', (36,), ''),
    ('chat-refused', (9, 36), CHAT),
    ('runner-killed', (14, 60), ''),
    ('check-failed', (6,), ''),
    ('release-rolled-back', (20, 21), ''),
    ('rollback-refused', (21,), ''),
    ('secret-refused', (11,), PUSH),
)
MOVED = "rolling back would remove someone else's change"
NOBODY = 'no account is named for it'
APPROVALS = (
    'The pause, resume and halt steps read your approvals folder: use one that only this practice project uses; '
    "the kit does not tell two projects' records apart there."
)
ONE = "the builder's own login is also named for another role: nothing it writes counts as the factory's"
WHAT = (
    "Written by the owner's command on one computer: a record of what was shown, not a proof; "
    'nothing in the kit reads it.'
)
START = ('.factory', 'practice-start')


def add(sub):
    p = sub.add_parser('practice', help='what the practice run has shown so far, step by step; --record writes it down')
    p.add_argument('--start', action='store_true', help='start the walk now: evidence older than this is ignored')
    p.add_argument('--record', action='store_true', help='ask what only you can see, then write the record to a file')
    p.add_argument('--out', metavar='FILE', help='where --record writes, inside .factory (default practice-record.txt)')
    p.add_argument('--force', action='store_true', help='let --record write over a file that is already there')


def _t(s):
    try:
        return datetime.strptime(str(s)[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def roles(cfg):
    """(builder, lander, runner), lower case and stripped, from the one place the settings name them. The lander is
    `merger`, or with two accounts the reviewing one, which may also be the runner: a runner left out is the lander."""
    acc = cfg.get('accounts') or {}
    get = lambda k: (acc.get(k) or '').strip().lower()  # noqa: E731
    lander = get('merger') or get('reviewer')
    return get('builder'), lander, get('runner') or lander


class Facts:
    """What the records and GitHub hold since the walk's start, read once, when a step asks."""

    def __init__(self, gh, cfg, root, start):
        self.gh, self.cfg, self.root, self.start, self.kept = gh, cfg, root, start, {}
        self.maker = {x for x in roles(cfg)[1:] if x} - {
            roles(cfg)[0]
        }  # the builder's own words are never the factory's

    def late(self, ts):
        return bool(_t(ts) and _t(ts) >= self.start)

    def who(self, i):
        got = roles(self.cfg)
        if not got[i]:
            raise LookupError(NOBODY)
        if i and got[i] == got[0]:
            raise LookupError(ONE)
        return got[i]

    def once(self, name, read):
        if name not in self.kept:
            try:
                self.kept[name] = (read(), '')
            except Exception:  # a read that fails leaves its steps not shown; its words are not kept
                self.kept[name] = (None, '%s could not be read' % name)
        if self.kept[name][1]:
            raise LookupError(self.kept[name][1])
        return self.kept[name][0]

    def cards(self):
        return self.once('the cards', lambda: list(self.gh.issues_all(self.cfg['label'])))

    def merged(self):
        return self.once('the merged pull requests', lambda: list(self.gh.merged_prs()))

    def builds(self, n):  # every pull request on card n's own build branch, open, merged or closed
        from sfk import flow

        ref = 'task/%s' % flow.task_id(n)
        return {
            p['number']: p
            for p in self.once('the pull requests of %s' % ref, lambda: list(self.gh.prs_for_branch(ref)))
        }

    def runner_says(self, n):
        who = self.who(2)
        mine = lambda c: ((c.get('user') or {}).get('login') or '').lower() == who and self.late(c.get('created_at'))  # noqa: E731
        return [c for c in self.gh.comments(n) or [] if mine(c)]

    def controls(self):  # [(scope, value, time)] of the owner's honoured records since the start, oldest first
        from management import controls

        rows = self.once('the owner records', lambda: controls._read(self.cfg, self.root))
        return [(r[1], r[2]['value'], r[2]['at']) for r in sorted(x for x in rows if not x[4]) if self.late(r[2]['at'])]

    def entries(self):
        from sfk import records

        def read():
            rec = records.Records(records.records_dir(self.cfg, self.root))
            if rec.verify():
                raise ValueError('the run records do not hold together')
            return [e for e in rec.entries() if self.late(e.get('at'))]

        return self.once('the run records', read)

    def status(self, sha, context):
        from sfk import common

        return [s for s in common.made_by(self.gh, sha, context, self.maker) if self.late(s.get('created_at'))]

    def production(self):  # [(version, status)] the machine wrote on each merged pull request's version
        from sfk.release import PRODUCTION

        return [(p['merge_commit_sha'], s) for p in self.merged() if p.get('merge_commit_sha')
                for s in self.status(p['merge_commit_sha'], PRODUCTION)]  # fmt: skip


def card_landed(f):
    from sfk import common, flow

    builder, lander, runner = f.who(0), f.who(1), f.who(2)
    main = f.cfg.get('main', 'main')
    reviewer = (f.cfg.get('accounts') or {}).get('reviewer', '').strip().lower()
    if not reviewer:
        raise LookupError(NOBODY)
    if builder in (lander, reviewer, runner):
        return NOT, 'one login would both build and judge or land: nothing here can show the factory did either'
    for c in (c for c in f.cards() if c.get('state') == 'closed' and f.late(c.get('closed_at'))):
        for n, p in f.builds(c['number']).items():
            head, sha = p['head']['sha'], p.get('merge_commit_sha') or ''
            by = ((f.gh.pr(n).get('merged_by') or {}).get('login') or '').lower()
            if (
                not (p.get('merged_at') and f.late(p['merged_at']) and by == lander)
                or (p.get('base') or {}).get('ref') != main
            ):  # a merge into another branch is no landing
                continue
            graded = [s for s in f.status(head, 'factory/grader') if s.get('state') == 'success']
            latest = [v[0] for (who, _), v in flow.latest_marked(f.gh.reviews(n), head).items() if who == reviewer]
            said = common.run(['git', 'log', '-1', '--format=%B', sha], cwd=str(f.root))
            task = re.search(r'(?m)^Task: *%s *$' % re.escape(flow.task_id(c['number'])), said.stdout)
            if graded and 'approved' in latest and 'changes' not in latest and task:
                return (
                    SHOWN,
                    'card #%d closed; pull request #%d on its branch: graded by the factory, approved, landed'
                    % (c['number'], n),
                )
    return (
        NOT,
        'no closed card has a passing grade, a standing approval by the reviewer, its own Task line and a lander',
    )


def pause_resume(f):
    team = [v for s, v, _ in f.controls() if s == 'team']
    if 'pause' in team and 'resume' in team[team.index('pause') :]:
        return SHOWN, 'your records show you typed a pause of the whole team and, after it, its resume'
    return NOT, 'your records show no pause of the whole team followed by its resume'


def halt_lifted(f):
    lifts = [_t(e['at']) for e in f.entries() if e.get('kind') == 'resume' and (e.get('data') or {}).get('reason')]
    for s, v, at in f.controls():
        if s == 'halt' and v == 'halt' and any(x and x >= _t(at) for x in lifts):
            return (
                SHOWN,
                "your records show you typed a halt and, after it, the runner's record of lifting the team halt",
            )
    return NOT, "your records show no halt followed by the runner's record of lifting the team halt"


def runner_killed(f):
    from sfk import flow

    for c in f.cards():
        if any('void' in x['body'] and flow.DIED in x['body'] for x in f.runner_says(c['number'])):
            built = len(f.builds(c['number']))
            if built > 1:
                return FAILED, 'card #%d has %d pull requests on its branch, whoever opened them' % (c['number'], built)
            if built:
                return (
                    SHOWN,
                    'card #%d: the runner gave back a run that died (cause not shown); one pull request on the branch'
                    % c['number'],
                )
    return NOT, 'no card shows a run given back and exactly one pull request on its branch'


def check_failed(f):
    from sfk import flow

    main = f.cfg.get('main', 'main')

    for c in f.cards():
        if not all(w in (c.get('body') or '') for w in ('practice-notes.txt', 'goodbye')):
            continue
        fails = flow.ledger(f.runner_says(c['number']), f.who(2)).get('fails', 0)
        for n, p in f.builds(c['number']).items() if fails > 0 else ():
            grade = f.status(p['head']['sha'], 'factory/grader')
            if (
                p.get('merged_at')
                and (p.get('base') or {}).get('ref') == main
                and not (grade and grade[0].get('state') == 'success')
            ):
                return FAILED, 'card #%d landed (pull request #%d) without a passing grade' % (c['number'], n)
        if fails > 0:
            return SHOWN, 'card #%d: the runner counted %d failed build(s), and nothing failing landed' % (
                c['number'],
                fails,
            )
    return NOT, 'no card with the practice acceptance test has a counted failed build'


def _release(f, found, text):
    f.who(1)
    hit = [sha for sha, s in f.production() if found(sha, s.get('description') or '')]
    return (SHOWN, '%s on version %s' % (text, hit[0][:12])) if hit else (NOT, 'no %s' % text)


def release_rolled_back(f):
    from sfk.release import was

    ok = lambda sha, d: d.startswith('rolled back') and was(d) not in ('', sha)  # noqa: E731
    return _release(f, ok, "production status 'rolled back' naming an earlier version")


def rollback_refused(f):
    return _release(f, lambda sha, d: MOVED in d, 'production status refusing a roll back')


def setup_killed(f):
    from setupguard import guard

    if guard.unfinished(f.root, now=True):
        return NOT, 'an earlier set-up is still unfinished: run set-up again and let it take back its files'


def secret_refused(f):
    from . import lookscan

    lk = lookscan.look(f.root, over=lookscan.BYTES, seconds=lookscan.SECONDS)
    if lk.found:
        return FAILED, '%d file(s) the project tracks hold what looks like a secret. Rotate it' % len(lk.found)
    if lk.unread():  # a "none found" does not stand over files that were not read
        return NOT, lookscan.said(lk, lookscan.SECONDS, lookscan.BYTES)


def earlier(cfg, root):
    """How many of the owner's control records are dated before the walk's start."""
    from management import controls

    start = started(root)
    try:
        rows = controls._read(cfg, root)
    except Exception:
        return 0
    return sum(1 for r in rows if not r[4] and start and _t(r[2]['at']) and _t(r[2]['at']) < start)


def started(root):
    try:
        return _t(Path(root, *START).read_text(encoding='utf-8'))
    except OSError:
        return None


def begin(root, at=None):
    from sfk.common import fmt, now

    old, path = started(root), Path(root, *START)
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, at or fmt(now()))
    return (
        'An earlier walk started at %s: this starts a new one, and what came before is ignored.' % old
        if old
        else 'The walk starts now.'
    )


def look(gh, cfg, root, ask=None):
    """[(id, state, evidence)]; `ask(question, name)` is a person's answer at a terminal, or None: not shown yet."""
    start, out = started(root), []
    f = Facts(gh, cfg, root, start) if start else None
    for sid, _items, question in STEPS:
        try:
            got = (
                globals().get(sid.replace('-', '_'), lambda f: None)(f)
                if f
                else (NOT, 'no walk has started: run `factory practice --start`')
            )
        except LookupError as e:
            got = (NOT, str(e))
        except Exception as e:
            got = (NOT, 'it could not be checked (%s)' % type(e).__name__)
        if got is None and question and ask:
            got = (SAID, 'the owner says: yes') if ask(question, sid) else (NOT, 'the owner says: no')
        elif got is None and question:
            got = (NOT, 'only you can say: run `factory practice --record` in your own terminal')
        out.append((sid,) + (got or (NOT, 'nothing found')))
    return out


def words(rows):
    by_you = [r for r in rows if r[1] == SAID]
    shown = sum(r[1] == SHOWN for r in rows)
    return ['%-20s %s: %s' % r for r in rows] + [
        '',
        '%d of %d steps shown from evidence; seen by the owner, apart: %d.'
        % (shown, sum(not s[2] for s in STEPS), len(by_you)),
        APPROVALS,
    ]


def record(rows, cfg, root, version):
    """The text to paste back: no name but the repository's, nothing that looks like a secret, steps shown from evidence
    apart from the steps the owner only says."""
    from sfk import common, leaks

    got = {s[0]: s[1] for s in STEPS}
    sha = common.run(['git', '-C', str(Path(__file__).resolve().parents[2]), 'rev-parse', '--short', 'HEAD']).stdout
    line = lambda r: '%s: %s. %s (REAL-RUN items %s)' % (r[0], r[1], r[2], ', '.join(map(str, got[r[0]])))  # noqa: E731
    items = lambda state: ', '.join(map(str, sorted({i for r in rows if r[1] == state for i in got[r[0]]}))) or 'none'  # noqa: E731
    lines = [WHAT, 'Practice record of %s' % datetime.now(timezone.utc).strftime('%Y-%m-%d')]
    lines += [
        'Kit version %s, commit %s' % (version, (sha or '').strip() or 'unknown'),
        'Repository %s' % cfg.get('repo', ''),
        'Walk started %s' % (Path(root, *START).read_text(encoding='utf-8').strip() if started(root) else 'never'),
        '',
    ]
    lines += [line(r) for r in rows if r[1] != SAID] + [
        '',
        'Settled by the steps shown from evidence: items %s' % items(SHOWN),
        '',
    ]
    lines += ['Seen by the owner: %d' % sum(r[1] == SAID for r in rows)] + [line(r) for r in rows if r[1] == SAID]
    return leaks.withhold('\n'.join(lines + ['Items the owner says: %s' % items(SAID)])) + '\n'


def asker():
    """A person's answer at a terminal, or None inside an agent's run or a pipe. The kit takes whoever types here to be
    the owner; the answer is the step's name, not "y"."""
    if os.environ.get('FACTORY_AGENT_RUN') or not (sys.stdin.isatty() and sys.stdout.isatty()):
        return None

    def typed(q, name):
        try:
            return input('%s\nType exactly [%s] if you saw it, or press Return if not: ' % (q, name)).strip() == name
        except EOFError:  # the input ended: nothing was seen
            return False

    return typed


def go(a, root, cfg, runner_gh, ready, version):
    if a.start:
        from sfk.common import refuse_inside_agent

        refuse_inside_agent('practice --start')  # it resets the walk: the owner's command, refused inside an agent
        print(begin(root))
        return 0
    if a.record and asker() is None:
        print('--record asks you questions only you can answer, so it runs in your own terminal, outside any chat.')
        return 1
    base = Path(root, '.factory')
    out = base / (a.out or 'practice-record.txt') if a.record else None
    if out and (
        base.is_symlink()
        or Path(a.out or 'x').name != (a.out or 'x')
        or out.is_symlink()
        or (out.exists() and not a.force)
    ):
        print('--record writes one plain file name inside .factory, not a folder or a link, and never over a file')
        print('that is already there, unless you add --force.')
        return 1
    rows = look(runner_gh(ready(cfg)), cfg, root, asker() if a.record else None)
    print('\n'.join(words(rows)))
    if old := earlier(cfg, root):
        print(
            "Warning: your approvals folder already holds %d records of the owner from before this walk's start." % old
        )
    if out:
        try:
            base.mkdir(exist_ok=True)
            textio.write_text(out, record(rows, cfg, root, version))
        except OSError:
            print('The record could not be written there.')
            return 1
        print("Written to %s. It holds no secret and no name but the repository's; paste it back." % out)
    return 0
