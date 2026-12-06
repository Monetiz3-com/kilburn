"""An in-memory GitHub with the same methods as sfk.github.GitHub, for tests."""

import itertools
import subprocess

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import REAL_CLEAN  # noqa: E402,F401  (the set-up behaviour the tests switch off, see _paths)

import gh_shapes  # noqa: E402  (what GitHub's answers look like)

from sfk import flow  # noqa: E402
from sfk.common import DEFAULTS, FactoryError, fmt, merge, now  # noqa: E402
from sfk.github import LIVE_RUNS  # noqa: E402

CFG = merge(
    DEFAULTS,
    {
        'repo': 'acme/widgets',
        'local_origin': True,  # the tests' origin is a folder
        'accounts': {
            'builder': 'bot-build',
            'reviewer': 'bot-review',
            'reviewer2': 'bot-review2',
            'runner': 'runner-person',
        },
        'readback': 'off',  # the read-back before a build has its own tests (test_0_9_2_c_readback_built)
        'owner_approval': 'risk',  # most tests are about other rules; the owner's approval has its own tests
        'mode': 'practice',  # and they are practice projects: `doctor` asks for a sandbox or this word on a real one
    },
)


GOAL = (  # a goal contract of a plan (the section `plan check` asks of a project with no landed build)
    '\n## Goal contract\n- Prohibited outcome: an export that drops a row\n- Environment: a laptop, no network\n'
    '- Final observer: the owner opens the file in a spreadsheet\n'
    '- Deciding observation: the sheet shows every row of the report and the header\n'
)
REQ_MIN = '# Requirement\n' + GOAL  # the smallest requirement file that passes the goal contract


BLOCKER = 'Blocker: R-1 app.py:1 actual: the export fails expected: the export works'  # a valid one, for a test


class FakeGitHub:
    """Faults, switched on by a test for one call of the kit (`fail`, `lag`): what GitHub does that an in-memory one
    never would: an answer of 5xx or 429 or 404, a reply lost after the change was made, a read behind a write."""

    def fail(self, method, error='HTTP 502 Bad Gateway', times=1, after=False, skip=0, when=None):
        """The next `times` calls of `method` (after `skip` that go through) raise `error` (a FactoryError, or the text
        of one). With `after` the call is made first and its reply is lost: the change is on GitHub, the kit is told it
        failed. With `when`, only a call it says yes to (given the call's arguments) counts. Returns the list of what
        the faulted calls were given, for the test to look at."""
        error = error if isinstance(error, Exception) else FactoryError(error)
        seen = []
        self.__dict__.setdefault('_faults', {}).setdefault(method, []).append(
            {'error': error, 'left': times, 'after': after, 'skip': skip, 'seen': seen, 'when': when}
        )
        return seen

    def count_calls(self):
        """Start counting the calls made to this GitHub, by method; the Counter fills as the kit runs."""
        import collections

        self.__dict__['_counter'] = collections.Counter()
        return self.__dict__['_counter']

    def lag(self, method, calls=1, answer=None, skip=0):
        """After `skip` reads, the next `calls` reads of `method` answer `answer` (what it answers now, when none is
        given), whatever is written meanwhile."""
        now = getattr(self, method)() if answer is None else answer
        self.__dict__.setdefault('_lags', {})[method] = [now, calls, skip]

    def __getattribute__(self, name):
        attr = object.__getattribute__(self, name)
        here = object.__getattribute__(self, '__dict__')
        if not callable(attr) or name.startswith('_'):
            return attr
        if '_counter' in here:
            here['_counter'][name] += 1  # a count of the calls made (`count_calls`)
        lag = here.get('_lags', {}).get(name)
        if lag and lag[2] > 0:
            lag[2] -= 1
        elif lag and lag[1] > 0:
            lag[1] -= 1
            return lambda *a, **k: lag[0]
        faults = [f for f in here.get('_faults', {}).get(name, []) if f['left']]
        if not faults:
            return attr

        def faulty(*a, **k):
            f = faults[0]
            if f['when'] and not f['when'](*a, **k):
                return attr(*a, **k)
            if f['skip']:
                f['skip'] -= 1
                return attr(*a, **k)
            f['left'] -= 1
            f['seen'].append((a, k))
            if f['after']:
                attr(*a, **k)
            raise f['error']

        return faulty

    def __init__(self, login='runner-person'):
        self.me = login
        self.issues_ = {}
        self.comments_ = {}
        self.prs = []
        self.created_prs, self.pushed = [], {}
        self.trees = {}
        self.edits = {}  # comment id -> the logins that edited it (GitHub's edit history)
        self.reviews_ = {}
        self.runs = {}
        self.review_comments_ = {}
        self.job_logs = {}
        self.statuses_ = {}
        self.events_ = {}  # issue number -> its labeled and unlabeled events
        self.ids = itertools.count(1000)
        self.log = []
        self.writers = {}
        self.perms = {}
        self.clock = itertools.count(1)
        self.repos = {}  # 'owner/name' -> {'private': bool}: the repositories made through `create_private_repo`

    # --- setup helpers
    def tick(self):
        return '2026-11-22T00:%02d:00Z' % next(self.clock)

    def add_issue(self, n, body, labels=('factory',), title='Card', author=None):
        self.writers[n] = [((author or self.me).lower(), self.tick())]
        self.issues_[n] = {
            'number': n,
            'title': title,
            'body': body,
            'labels': [{'name': x} for x in labels],
            'user': {'login': author or self.me},
        }
        self.comments_[n] = []
        for x in labels:  # GitHub keeps who put each label on, from the card's first words
            self.label_event(n, 'labeled', x, author)
        if any(x in ('stage/' + y for y in ('spec', 'build', 'gate', 'review', 'human')) for x in labels):
            # a card past intake has the runner's record, as the runner writes it before it moves a card on
            self.say(n, self.me, 'Factory state (kept by the runner).\n<!-- factory-state {"ledger": 1} -->')
        return self.issues_[n]

    def open_pr(self, n, author='bot-build', head='a' * 40, draft=False, spec=False, body=None, recut=False):
        """The builder's PR for card n on the merge job's scheme: task/<n> (or task/<n>.s for its spec PR)."""
        tid = '%d.s' % n if spec else '%d.r' % n if recut else '%d' % n
        spec = spec or recut  # a re-cut PR is a spec-like PR: no "Closes"
        pr = {
            'number': (300 if recut else 200 if spec else 100) + n,
            'state': 'open',
            'merged_at': None,
            'merged_by': None,
            'user': {'login': author},
            'head': {'sha': head, 'ref': 'task/' + tid},
            'body': body
            if body is not None
            else 'Task: %s\n' % tid
            + ('' if spec else '\nCloses #%d\n\nUnproven: nothing beyond the acceptance tests.\n' % n),
            'draft': draft,
        }
        self.prs.append(pr)
        self.reviews_.setdefault(pr['number'], [])
        return pr

    def land_spec(self, n, by='a-person'):
        """Card n's spec PR, merged: without an on-main check, a merged spec PR is a landed spec."""
        pr = self.open_pr(n, head='5' * 40, spec=True)
        self.merge(pr, by)
        return pr

    def push(self, pr, head, tree=None):
        """A new head on a pull request. `tree` is the files it holds (default: its own, so each head differs); a
        commit with the same tree as an earlier one changed no file."""
        self.stored(pr['number'])['head']['sha'] = head  # GitHub keeps the head: the `pr` given is a copy
        if tree is not None:
            self.trees[head] = tree

    def review(self, pr, who, state, body=None):
        """A review. With no body the default depends on who reviews and on what: the reviewer account checks
        (`Factory check:`) on a build PR and reviews as the planning side on a spec PR, and the second reviewer account
        reviews as the planning side. Pass body='' for a review with no marker at all."""
        if body is None:
            spec = pr['head']['ref'].endswith(('.s', '.r'))  # a spec PR is approved by the planning side
            body = {
                'bot-review': 'Factory %s\n(test)' % ('review: spec_reviewer' if spec else 'check: build_checker'),
                'bot-review2': 'Factory review: reviewer2\n(test)',
            }.get(who, '')
            if state == 'CHANGES_REQUESTED' and body:  # a change request names its blocker, as the prompt asks
                body += '\n' + BLOCKER
        if state == 'CHANGES_REQUESTED' and 'app.py:1 actual' in body:  # the blocker's file is one the head changes
            self.pushed.setdefault(pr['head']['sha'], {}).setdefault('app.py', 'x')
        self.reviews_[pr['number']].append(
            {'user': {'login': who}, 'state': state, 'commit_id': pr['head']['sha'], 'body': body}
        )
        # the run that made a review is taken to have ended guarded: the runner's line names it (the real runner writes
        # it after judging the run; a test of what an unjudged review does posts its review another way, `review_at`)
        self.say(
            pr['number'],
            self.me,
            'Factory: guarded review %d by %s on %s%s'
            % (
                7000 + len(self.reviews_[pr['number']]) - 1,
                who,
                pr['head']['sha'],
                ' family=' + flow.review_family(body) if flow.review_family(body) else '',  # the relay's stamp, as read
            ),
        )

    def set_checks(self, sha, conclusion='success', name='ci'):
        """One CI check run, plus the runner's own passing scan and test gates (always required)."""
        self.runs[sha] = [{'name': name, 'status': 'completed', 'conclusion': conclusion}]
        for ctx in ('factory/scan', 'factory/test'):
            if not any(s['context'] == ctx for s in self.statuses_.get(sha, [])):
                self.post_status(sha, ctx, 'success', 'passed')

    METHOD_COMMITS = {
        'merge': 'c' * 40,
        'squash': 'd' * 40,
        'rebase': 'e' * 40,
    }  # what each method leaves as the merge commit

    def merge(self, pr, by, method='merge'):
        """A person merges `pr`: GitHub gives the pull request a merge commit (a merge commit, a squash commit or the
        last of the rebased ones, by `method`)."""
        self.stored(pr['number']).update(
            state='closed',
            merged_at='2026-11-22T00:00:00Z',
            merged_by={'login': by},
            merge_commit_sha=self.METHOD_COMMITS[method],
        )

    def approve_pr(self, n, sha, body):
        pr = next(p for p in self.prs if p['number'] == n)
        self.reviews_.setdefault(n, []).append(
            {'user': {'login': self.me}, 'state': 'APPROVED', 'commit_id': sha, 'body': body}
        )
        return pr

    def dismiss_reviews(self, n, message, who=None, states=('APPROVED',)):
        if who == '':
            raise FactoryError('dismiss_reviews: the account is named')
        if getattr(self, 'dismiss_fails', False):
            raise FactoryError('GitHub refused the dismissal')
        for r in self.reviews_.get(n, []):
            if who is None or who.lower() == ((r.get('user') or {}).get('login') or '').lower():
                if r['state'] not in states:
                    continue  # GitHub refuses COMMENTED and DISMISSED; the real method asks only for the states named
                r['state'] = 'DISMISSED'
        self.log.append(('dismiss', n, message))

    def say(self, n, who, body):
        self.comments_.setdefault(n, []).append(  # a pull request has comments of its own, as on GitHub
            {'id': next(self.ids), 'user': {'login': who}, 'body': body, 'created_at': self.tick()}
        )

    def edit_issue(self, n, who, body):
        self.issues_[n]['body'] = body
        self.writers[n].append((who.lower(), self.tick()))

    def stage(self, n):
        return [lb['name'] for lb in self.issues_[n]['labels'] if lb['name'].startswith('stage/')]

    # --- the GitHub interface
    may_write = (
        'owner',
        'the-owner',
        'owner-signin',
    )  # the logins GitHub says may write here, beside the signed-in account
    repo = 'acme/widgets'  # the repository the account reads write access of (`personal.verified_logins`)

    def login(self):
        return self.me

    def repo_named(self, name):
        return self.repos.get(name.lower())

    def repo_empty(self, name):
        return not self.repos[name.lower()].get('pushed')

    def create_private_repo(self, name):
        if name.lower() in self.repos:
            raise FactoryError('HTTP 422: name already exists on this account')
        self.repos[name.lower()] = {'full_name': name, 'private': True}
        return self.repos[name.lower()]

    def issues(self, label):  # open issues only, as GitHub lists them
        return [
            gh_shapes.issue(i)
            for i in self.issues_.values()
            if label in [lb['name'] for lb in i['labels']] and i.get('state', 'open') == 'open'
        ]

    def issue(self, n):
        if n not in self.issues_:  # a pull request is an issue under its own number
            pr = next((p for p in self.prs if p['number'] == n), None)
            if pr is not None:
                as_issue = {k: pr.get(k) for k in ('number', 'title', 'body', 'user', 'state')}
                return gh_shapes.issue(dict(as_issue, title=pr.get('title') or '', labels=[]))
        return gh_shapes.issue(self.issues_[n])

    def issues_all(self, label):
        return [gh_shapes.issue(i) for i in self.issues_.values() if label in [lb['name'] for lb in i['labels']]]

    def set_issue_body(self, n, body):
        if n not in self.issues_:  # as GitHub answers for an issue that is not there
            raise FactoryError('issues/%d: HTTP 404 Not Found' % n)
        self.issues_[n]['body'] = body

    def r(self, tail):
        return tail

    def api(self, path, method='GET', body=None, paginate=False, ok404=False):
        """What GitHub answers at a few addresses the tests ask: the labels, the task branches, and who may write here
        (what `personal.verified_logins` reads: the signed-in account and the owners the tests name)."""
        if '/collaborators' in path:
            return [{'login': w, 'permissions': {'push': True}} for w in (self.login(), *self.may_write)]
        if path == 'repos/%s' % self.repo:
            return {'permissions': {'push': True}}
        if path.startswith('labels'):
            return [{'name': n} for n in getattr(self, 'labels_made', [])]
        if path.startswith('git/matching-refs/heads/'):
            prefix = path[len('git/matching-refs/heads/') :].split('?')[0]
            return [{'ref': 'refs/heads/' + b} for b in self.pushed if b.startswith(prefix)]
        return None

    def create_label(self, name, color, description=''):
        self.labels_made = getattr(self, 'labels_made', []) + [name]

    def next_number(self):
        """The next number of GitHub's one sequence, shared by issues and pull requests: above every number made in it
        so far, and never one a test took by hand (`add_issue(n)`, `open_pr`'s 100 + n)."""
        made = list(self.issues_) + [c['number'] for c in self.created_prs]
        n = max(made, default=0) + 1
        while n in self.issues_ or any(p['number'] == n for p in self.prs):
            n += 1
        return n

    def create_issue(self, title, body, labels=()):
        n = self.next_number()
        self.add_issue(n, body, labels=labels, title=title)
        self.page_number = n
        return {'number': n}

    def file_on(self, branch, path, bom=False):
        text = self.pushed.get(branch, {}).get(path)
        text = (
            text if bom or text is None else text.lstrip('\ufeff')
        )  # as the real reader: a mark is dropped unless asked
        return (text, 'blob') if text is not None else (None, None)

    def branch_sha(self, name):
        origin = getattr(self, 'origin_url', None)
        if origin and name in ('main', 'prod'):  # GitHub says what the origin of the test's project holds
            ref = ['git', '-C', str(origin), 'rev-parse', '-q', '--verify', 'refs/heads/' + name]
            got = subprocess.run(ref, capture_output=True, text=True).stdout.strip()
            if got or name == 'prod':
                return got or None
        return ('b' * 40) if name == 'main' or name in self.pushed else None

    def create_branch(self, name, sha):
        if name in self.pushed:  # as GitHub answers: a reference of that name exists
            raise FactoryError('git/refs: HTTP 422 Reference already exists')
        self.pushed[name] = {}

    def squash_allowed(self):
        return getattr(self, 'squash', True)

    def branch_rules(self, branch):
        return getattr(self, 'rules', [])  # the rules rulesets put on the branch: none, unless a test sets some

    def protection(self, branch):
        return getattr(self, 'prot', None)  # no protection, unless a test sets one

    def put_file(self, branch, path, text, message, sha=None):
        self.pushed[branch][path] = text

    def create_pr(self, head, base, title, body):
        prs, n = self.created_prs, self.next_number()
        prs.append({'number': n, 'head': head, 'base': base, 'title': title, 'body': body})
        self.prs.append(
            {
                'number': n,
                'head': {'ref': head, 'sha': ('%040x' % n)},
                'state': 'open',
                'merged_at': None,
                'merged_by': None,
                'user': {'login': self.me},
                'title': title,
                'body': body,
                'draft': False,
            }
        )
        self.reviews_.setdefault(n, [])
        return {'number': n}

    def pin_issue(self, n):
        self.pinned = getattr(self, 'pinned', []) + [n]

    def close_issue(self, n, by=None):
        for pr in self.prs:  # a pull request is closed through its issue number, as on GitHub
            if pr['number'] == n:
                pr['state'] = 'closed'
        if n in self.issues_:
            self.issues_[n].update(state='closed', closed_by={'login': by or self.me})  # who closed it, as GitHub says
        if n in self.issues_ or any(pr['number'] == n for pr in self.prs):  # and its events say who closed it
            self.events_.setdefault(n, []).append({'event': 'closed', 'actor': {'login': by or self.me}})

    def reopen_issue(self, n):
        self.issues_[n]['state'] = 'open'
        self.events_.setdefault(n, []).append({'event': 'reopened', 'actor': {'login': self.me}})

    def comments(self, n):
        return [gh_shapes.comment(c, n) for c in self.comments_.get(n, [])]

    def comments_by_number(self, numbers, since=''):
        return {n: [gh_shapes.comment(c, n) for c in self.comments_.get(n, [])] for n in numbers}  # a batch

    def open_pr_sizes(self):
        return gh_shapes.frozen({p['number']: p for p in self.prs if p['state'] == 'open'})

    def comment(self, n, body):
        self.say(n, self.me, body)
        return {'id': self.comments_[n][-1]['id']}

    def delete_comment(self, cid):
        for cs in self.comments_.values():
            cs[:] = [c for c in cs if c['id'] != cid]

    def delete_branch(self, name):
        self.pushed.pop(name, None)

    def with_powers(self, *powers, errors=None):
        """The same GitHub under a key that holds only `powers` ('ref', 'status', 'comment'): a call beyond them is
        refused as GitHub refuses a fine-grained token that lacks the permission."""
        return Keyed(self, powers, errors)

    def comment_editors(self, cid):
        edits = list(self.edits.get(cid, []))
        return edits if len(edits) <= 1000 else edits[:1000] + ['']  # GitHub's reader stops at 1,000 and says so

    def comment_last_editor(self, cid):
        return (self.edits.get(cid) or [None])[-1]  # None: never edited

    def edit_comment(self, cid, body):
        for cs in self.comments_.values():
            for c in cs:
                if c['id'] == cid:
                    c['body'] = body
                    c['updated_at'] = self.tick()  # GitHub's own time of the edit

    def label_event(self, n, kind, label, by=None):
        """One event of the issue's history, as GitHub keeps it: `labeled` or `unlabeled`, and who did it."""
        self.events_.setdefault(n, []).append(
            {'id': next(self.ids), 'event': kind, 'actor': {'login': by or self.me}, 'label': {'name': label}}
        )

    def label_events(self, n):
        return list(self.events_.get(n, []))

    def add_labels(self, n, labels, by=None):
        for x in labels:
            self.label_event(n, 'labeled', x, by)
        self.issues_[n]['labels'] += [{'name': x} for x in labels]
        for pr in self.prs:  # a pull request is an issue to GitHub: its labels are the same
            if pr['number'] == n:
                pr['labels'] = pr.get('labels', []) + [{'name': x} for x in labels]
        self.log.append(('label', n, tuple(labels)))

    def remove_label(self, n, label, by=None):
        self.label_event(n, 'unlabeled', label, by)
        self.issues_[n]['labels'] = [lb for lb in self.issues_[n]['labels'] if lb['name'] != label]
        for pr in self.prs:
            if pr['number'] == n:
                pr['labels'] = [lb for lb in pr.get('labels', []) if lb['name'] != label]
        self.log.append(('unlabel', n, label))

    def issue_writers(self, n):
        return list(self.writers[n])

    def permission(self, login):
        if login in self.perms:
            return self.perms[login]
        return 'write' if login == self.me.lower() or login.startswith('bot-') else 'none'

    def open_prs(self, strict=False):
        return [gh_shapes.pull(x, False) for x in self.prs if x['state'] == 'open']

    def merged_prs(self):
        return [gh_shapes.pull(x, False) for x in self.prs if x.get('merged_at') is not None]

    def pr_heads(self):
        return {x['head']['ref'] for x in self.prs}

    def prs_for_branch(self, branch):
        return [gh_shapes.pull(p, False) for p in self.prs if p['head']['ref'] == branch]

    def stored(self, n):
        return next(p for p in self.prs if p['number'] == n)  # the one a test changes; `pr` is GitHub's answer

    def pr(self, n):
        return gh_shapes.pull(self.stored(n), True)

    def reviews(self, n):
        return [gh_shapes.review(r, i) for i, r in enumerate(self.reviews_.get(n, []))]

    def review_comments(self, n):
        return gh_shapes.frozen(self.review_comments_.get(n, []))

    def job_log_tail(self, job_id, lines=60):
        return '\n'.join(self.job_logs.get(job_id, '').splitlines()[-lines:])

    def check_runs(self, sha):
        return [gh_shapes.check_run(c, sha, i) for i, c in enumerate(self.runs.get(sha, []))]

    def git_commit(self, sha):  # no history here: nothing carries (repo_helpers.RepoGitHub reads a real origin)
        return {'tree': self.trees[sha], 'parents': []} if sha in self.trees else None

    def compare(self, base, head):
        return None

    def changed_files(self, base, head):
        mine, theirs = self.pushed.get(head, {}), self.pushed.get(base, {})
        return [p for p, t in mine.items() if theirs.get(p) != t] + list(getattr(self, 'removed', {}).get(head, ()))

    def changed_patches(self, base, head):
        return dict(getattr(self, 'patches', {}).get(head, {}))

    def statuses(self, sha):
        return [gh_shapes.status(s, i) for i, s in enumerate(self.statuses_.get(sha, []))]

    def workflow_runs(self, sha):
        every = getattr(self, 'workflow_runs_', {})
        if sha is None:  # the runs still going, on any commit
            return gh_shapes.frozen([r for rs in every.values() for r in rs if r.get('status') in LIVE_RUNS])
        return gh_shapes.frozen(every.get(sha, []))

    def post_status(self, sha, context, state, description, creator=None):
        who = {'login': creator or self.login()}
        self.statuses_.setdefault(sha, []).insert(
            0,
            {
                'context': context,
                'state': state,
                'description': description,
                'creator': who,
                'created_at': fmt(now()),
            },
        )


class Keyed:
    """One key's view of a FakeGitHub: what it holds is the key's own. A call beyond its powers raises what the real
    client raises for GitHub's refusal of a fine-grained token (the plain sentence, GitHub's words on `detail`); a
    call named in `errors` raises the error given (a 5xx, a 429, a time-out, a 404)."""

    NEEDS = {'create_branch': 'ref', 'post_status': 'status', 'comment': 'comment'}

    def __init__(self, gh, powers, errors=None):
        self.gh, self.powers, self.errors = gh, set(powers), errors or {}

    def __getattr__(self, name):
        got = getattr(self.gh, name)
        if name not in self.NEEDS and name not in self.errors:
            return got

        def call(*a, **k):
            if name in self.errors:
                raise self.errors[name]
            if self.NEEDS[name] not in self.powers:
                from sfk.github import refused

                raise refused('gh: Resource not accessible by personal access token (HTTP 403)')
            return got(*a, **k)

        return call


READS = (  # what the fake answers as GitHub does; each answers something that refuses to be changed
    'issue',
    'issues',
    'issues_all',
    'comments',
    'comments_by_number',
    'label_events',
    'comment_editors',
    'comment_last_editor',
    'issue_writers',
    'open_prs',
    'merged_prs',
    'prs_for_branch',
    'pr',
    'open_pr_sizes',
    'reviews',
    'review_comments',
    'check_runs',
    'statuses',
    'workflow_runs',
    'protection',
    'changed_files',
    'changed_patches',
    'git_commit',
    'compare',
)
for _name in READS:
    setattr(FakeGitHub, _name, gh_shapes.read(getattr(FakeGitHub, _name)))
