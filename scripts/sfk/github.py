"""GitHub through the `gh` CLI: REST, plus one GraphQL read of who wrote an issue's text. Each instance acts as one
account: the token in the named env variable, or the local `gh` login when no variable is named."""

import base64
import json
import os
import re
import sys
import time
from urllib.parse import quote

from chatstart import endings
from freshstart.words import FRESH

from . import leaks, words
from .common import FactoryError, project_root, run

# GitHub marks a PR in the issues list with pull_request.url, its PR API address; nothing else marks a row as a PR.
PR_API_URL = re.compile(r'(?a)https://[^/\s#?]+/repos/[^/\s#?]+/[^/\s#?]+/pulls/\d+')  # no query or fragment


SAY = lambda line: print(line, file=sys.stderr, flush=True)  # noqa: E731  (tests replace it)
WAIT = time.sleep
EDITORS_QUERY = """query($id: ID!, $after: String) { node(id: $id) { ... on IssueComment {
  userContentEdits(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { editor { login } } } } } }"""
LAST_EDIT_QUERY = """query($id: ID!) { node(id: $id) { ... on IssueComment {
  a: userContentEdits(first: 1) { nodes { createdAt editor { login } } }
  b: userContentEdits(last: 1) { nodes { createdAt editor { login } } } } } }"""
SIZES_QUERY = """query($owner: String!, $name: String!, $after: String) { repository(owner: $owner, name: $name) {
  pullRequests(states: OPEN, first: 100, after: $after) { pageInfo { hasNextPage endCursor }
    nodes { number additions deletions } } } }"""
WRITERS_QUERY = """query($owner: String!, $name: String!, $n: Int!) { repository(owner: $owner, name: $name) {
  issue(number: $n) { author { login } createdAt
    userContentEdits(first: 100) { totalCount nodes { editor { login } editedAt } }
    timelineItems(first: 100, itemTypes: [RENAMED_TITLE_EVENT]) { totalCount
      nodes { ... on RenamedTitleEvent { actor { login } createdAt } } } } } }"""


MISSING = r'\b404\b|not found'  # "no such item"
NO_PROTECTION = (  # GitHub's 403 for branch protection on a private repository of a free plan
    r'upgrade to github|make this repository public',
    "this private repository's GitHub plan does not offer branch protection",
    'Make the repository public (fine for a practice repository with nothing real in it), or move its organisation '
    'to a paid GitHub plan, then run the command again. '
    'Until then the factory merges nothing by itself (it needs the protection for that), so each change waits for a '
    "person to merge it, and nothing on GitHub stops anyone merging or pushing to main without the factory's checks",
)
# what GitHub's answer means, in words, and what to do next: the tool's own text is never shown to an owner
REASONS = (
    (r'not (?:logged|signed) in|auth login|bad credentials|\b401\b', 'it did not accept the sign-in or the token', ''),
    NO_PROTECTION,
    (r'\b403\b|forbidden|resource not accessible', 'that account is not allowed to do this', ''),
    (MISSING, 'it has no such item, or this account cannot see it', ''),
    (r'\b422\b|validation failed', 'it refused the change as it was asked', ''),
    (
        r'\b405\b|not mergeable|is expected|approving review',
        'its own rules do not let the change merge yet',
        'Wait for the checks and the approval the change needs: the next pass tries again',
    ),
    (
        r'\b409\b|head branch was modified',
        'the change was pushed to while the merge was asked for',
        'Nothing is needed: the next pass looks at the change as it is now',
    ),
) + (endings.GITHUB_NO_NET,)
CHECK = 'Check the sign-in and the name of the repository, then run the command again'


def refused(raw):
    """The error for a request GitHub did not carry out: three plain sentences, with the reason put in words from a
    short list. The raw text of the tool is kept on `detail` for a person who looks into it, never in the message."""
    low = str(raw).lower()
    _, why, step = next(
        (r for r in REASONS if re.search(r[0], low)), (0, 'it gave an answer that could not be used', '')
    )
    e = FactoryError(
        words.say(
            'GitHub did not carry out a request: %s' % why,
            'The step that needed it did not finish',
            step or CHECK,
        )
    )
    e.detail = str(raw)[:300]
    e.no_protection = bool(re.search(NO_PROTECTION[0], low))  # the plan does not offer branch protection
    e.missing = bool(re.search(MISSING, low))  # a caller that reads "no such item" as an answer asks this
    try:  # the tool's own text goes to the log, for a person who looks into it
        runs = project_root() / '.factory' / 'runs'
        if runs.parent.is_dir():  # only in a project the factory is set up in
            runs.mkdir(exist_ok=True)
            with open(runs / 'github-errors.log', 'a') as f:
                f.write(e.detail.replace('\n', ' ') + '\n')
    except OSError:
        pass
    return e


def page_size(got):
    """How many rows a page holds: the list itself, or the one list inside a page (check runs, workflow runs)."""
    return len(next((v for v in got.values() if isinstance(v, list)), []) if isinstance(got, dict) else got or [])


def is_pr_marker(v):
    """True only for GitHub's PR marker: an object whose url is the PR's API address (positive check)."""
    return isinstance(v, dict) and isinstance(v.get('url'), str) and PR_API_URL.fullmatch(v['url']) is not None


def _name(v):
    return isinstance(v, str) and v.strip() != ''


def closed_pr_row(p):
    """Positive check of one closed-PR row: number, head and base branch names, the base repository, the head
    repository (null only for a deleted fork) and a merged_at key (null when closed without a merge; any other value
    is a merge, and a time that cannot be read counts as overdue)."""
    if not isinstance(p, dict) or not isinstance(p.get('number'), int) or isinstance(p.get('number'), bool):
        return False
    head, base = p.get('head'), p.get('base')
    if not isinstance(head, dict) or not isinstance(base, dict) or not _name(head.get('ref')):
        return False
    if not _name(base.get('ref')) or not isinstance(base.get('repo'), dict) or not _name(base['repo'].get('full_name')):
        return False
    repo = head.get('repo', False)
    if repo is not None and not (isinstance(repo, dict) and _name(repo.get('full_name'))):
        return False
    return 'merged_at' in p


LIVE_RUNS = ('queued', 'in_progress', 'waiting', 'requested', 'pending')  # the statuses of a run not yet completed


class GitHub:
    def __init__(self, repo, token_env=''):
        self.repo = repo
        self.token_env = token_env
        self._login = None

    def env(self):
        env = dict(os.environ)
        if self.token_env:
            tok = os.environ.get(self.token_env)
            if not tok:
                raise FactoryError(
                    words.say(
                        'No token is stored for this role (%s is empty)' % self.token_env,
                        'It cannot act on GitHub',
                        'Store its token in that variable on this computer, then run the command again',
                    )
                )
            env['GH_TOKEN'] = tok
        return env

    def api(self, path, method='GET', body=None, paginate=False, ok404=False):
        if paginate:  # a list is read a page at a time, each with its own limit; never a part of it
            rows, page = [], 1
            while True:
                got = self.api('%s%spage=%d' % (path, '&' if '?' in path else '?', page))
                rows += got if isinstance(got, list) else [got] if got else []
                if page_size(got) < 100:
                    return rows
                page += 1
                page % 10 or SAY('still reading %s: %d pages so far' % (path.split('?')[0], page - 1))
        body = leaks.withhold(body)  # nothing that looks like a secret leaves for GitHub, whichever call carries it
        path = leaks.withhold(path)  # and not in the path or the query
        cmd = ['gh', 'api', '-X', method, path] + (['--input', '-'] if body is not None else [])
        for attempt in range(1, 4 if method == 'GET' else 2):  # a read that times out or is slowed down is tried again
            r = run(cmd, env=self.env(), stdin=json.dumps(body) if body is not None else None, timeout=120)
            text = (r.stderr or r.stdout).lower()
            if r.returncode == 0 or not (
                r.returncode == 124 or 'rate limit' in text or re.search(r'\b50[234]\b', text)
            ):
                break
            SAY(
                'GitHub %s: waiting and trying again'
                % ('asked to slow down' if 'rate limit' in text else 'did not answer')
            )
            WAIT(60 if 'rate limit' in text else 5 * attempt)
        if r.returncode != 0:
            if ok404 and ('404' in r.stderr or 'Not Found' in r.stdout):
                return None
            raise refused((r.stderr or r.stdout).strip())
        if not r.stdout.strip():
            return None
        try:
            return json.loads(r.stdout)
        except ValueError:  # a cut or malformed answer is a failed read, never a crash or a value
            raise FactoryError('gh api %s %s returned malformed JSON' % (method, path)) from None

    def r(self, tail):
        return 'repos/%s/%s' % (self.repo, tail)

    def login(self):
        if self._login is None:
            self._login = self.api('user')['login']
        return self._login

    def issues(self, label):
        rows = self.api(self.r('issues?state=open&per_page=100&labels=%s' % quote(label, safe='')), paginate=True)
        if not isinstance(rows, list) or not all(isinstance(i, dict) for i in rows):
            raise FactoryError('the open %s issues could not be read' % label)
        if any('pull_request' in i and not is_pr_marker(i['pull_request']) for i in rows):
            raise FactoryError('the open %s issues could not be read: a malformed pull_request field' % label)
        return [i for i in rows if 'pull_request' not in i]

    def issues_all(self, label):
        """Open and closed issues with the label (pull requests left out)."""
        q = 'issues?state=all&per_page=100&labels=%s' % quote(label, safe='')
        rows = self.api(self.r(q), paginate=True)
        if not isinstance(rows, list):
            raise FactoryError('the %s issues could not be read' % label)
        return [i for i in rows if isinstance(i, dict) and 'pull_request' not in i]

    def set_issue_body(self, n, body):
        return self.api(self.r('issues/%d' % n), 'PATCH', {'body': body})

    def pin_issue(self, n):
        node = self.issue(n)['node_id']
        return self.graphql('mutation($id: ID!) { pinIssue(input: {issueId: $id}) { issue { number } } }', id=node)

    def issue(self, n):
        return self.api(self.r('issues/%d' % n))

    def close_issue(self, n):
        return self.api(self.r('issues/%d' % n), 'PATCH', {'state': 'closed', 'state_reason': 'completed'})

    def reopen_issue(self, n):
        return self.api(self.r('issues/%d' % n), 'PATCH', {'state': 'open'})

    def comments(self, n):
        return self.api(self.r('issues/%d/comments?per_page=100' % n), paginate=True)

    def comments_by_number(self, numbers, since=''):
        """{n: [comments]}: for many, one read of the repository's comments (changed since the ISO time `since`), a page
        at a time; for few, one read each."""
        if len(numbers) < 20:
            return {n: self.comments(n) for n in numbers}
        out = {n: [] for n in numbers}
        for c in self.api(
            self.r('issues/comments?per_page=100&sort=created&direction=asc' + ('&since=' + since if since else '')),
            paginate=True,
        ):
            n = int(c['issue_url'].rsplit('/', 1)[1])
            out[n].append(c) if n in out else None
        return out

    def open_pr_sizes(self):
        """{number: {additions, deletions}} of every open pull request, a hundred to a read (not one read each); {}
        when it cannot be read, and the caller then reads them one at a time."""
        owner, name = self.repo.split('/', 1)
        out, after = {}, None
        try:
            while True:
                d = self.graphql(SIZES_QUERY, owner=owner, name=name, **({'after': after} if after else {}))
                d = d['repository']['pullRequests']
                out.update({x['number']: x for x in d['nodes']})
                if not d['pageInfo']['hasNextPage']:
                    return out
                after = d['pageInfo']['endCursor']
        except (FactoryError, KeyError, TypeError, ValueError):
            return {}

    def comment(self, n, body):
        return self.api(self.r('issues/%d/comments' % n), 'POST', {'body': body})

    def label_events(self, n):
        """The `labeled` and `unlabeled` events of an issue, each with the account that did it, oldest first."""
        return self.api(self.r('issues/%d/events?per_page=100' % n), paginate=True)

    def comment_editors(self, cid):
        """The logins that edited comment `cid` after it was written (GitHub's own edit history), '' for an editor
        that cannot be named, and a trailing '' when the history is too long to read (over 1,000 edits). The history is
        read a page at a time: the runner edits its own state comment on every change."""
        node = (self.api(self.r('issues/comments/%d' % cid)) or {}).get('node_id')
        if not node:
            return ['']
        out, after = [], ''
        for _ in range(10):
            d = (self.graphql(EDITORS_QUERY, id=node, after=after) or {}).get('node') or {}
            edits = d.get('userContentEdits') or {}
            out += [((e or {}).get('editor') or {}).get('login') or '' for e in edits.get('nodes') or []]
            page = edits.get('pageInfo') or {}
            if not page.get('hasNextPage'):
                return out
            after = page.get('endCursor') or ''
        return out + ['']

    def comment_last_editor(self, cid):
        """Who edited comment `cid` last: a login, '' when that cannot be named, None when it was never edited. Both
        ends of GitHub's edit history are read and the later edit wins, so its order and its length do not matter."""
        node = (self.api(self.r('issues/comments/%d' % cid)) or {}).get('node_id')
        if not node:
            return ''
        found = (self.graphql(LAST_EDIT_QUERY, id=node) or {}).get('node') or {}
        edits = [e for k in 'ab' for e in (found.get(k) or {}).get('nodes') or []]
        last = max(edits, key=lambda e: (e or {}).get('createdAt') or '', default=None)
        return None if last is None else ((last.get('editor') or {}).get('login') or '')

    def edit_comment(self, cid, body):
        return self.api(self.r('issues/comments/%d' % cid), 'PATCH', {'body': body})

    def add_labels(self, n, labels):
        return self.api(self.r('issues/%d/labels' % n), 'POST', {'labels': list(labels)})

    def remove_label(self, n, label):
        return self.api(self.r('issues/%d/labels/%s' % (n, quote(label, safe=''))), 'DELETE', ok404=True)

    def create_label(self, name, color, description=''):
        if self.api(self.r('labels/%s' % quote(name, safe='')), ok404=True) is None:
            self.api(self.r('labels'), 'POST', {'name': name, 'color': color, 'description': description})

    def prs_for_branch(self, branch):
        owner = self.repo.split('/')[0]
        return self.api(self.r('pulls?state=all&per_page=100&head=%s' % quote('%s:%s' % (owner, branch))))

    def open_prs(self, strict=False):
        """Open pull requests. `strict`: an answer that cannot be read is an error, never "no open PRs" (an empty
        list is a real answer)."""
        rows = self.api(self.r('pulls?state=open&per_page=100'), paginate=True)
        if strict and not isinstance(rows, list):
            raise FactoryError('the open pull requests could not be read')
        return rows or []

    def merged_prs(self):
        """Closed pull requests that GitHub merged. An empty or unreadable answer, or a row missing any fact the
        merged-branch reading needs, is an error: a row is never dropped because it could not be read."""
        rows = self.api(self.r('pulls?state=closed&per_page=100'), paginate=True)
        if not isinstance(rows, list) or not all(closed_pr_row(p) for p in rows):
            raise FactoryError('the closed pull requests could not be read')
        return [p for p in rows if p['merged_at'] is not None]  # null: closed without a merge

    def pr_heads(self):
        """Every branch name that has, or had, a pull request in this repository."""
        rows = self.api(self.r('pulls?state=all&per_page=100'), paginate=True) or []
        return {(x.get('head') or {}).get('ref') for x in rows if (x.get('head') or {}).get('repo')} - {None}

    def pr(self, n):
        return self.api(self.r('pulls/%d' % n))

    def graphql(self, query, **variables):
        cmd = ['gh', 'api', 'graphql', '-f', 'query=' + query]
        for k, v in leaks.withhold(variables).items():
            cmd += ['-F' if isinstance(v, int) else '-f', '%s=%s' % (k, v)]
        r = run(cmd, env=self.env(), timeout=120)
        if r.returncode != 0:
            raise refused((r.stderr or r.stdout).strip())
        return json.loads(r.stdout)['data']

    def issue_writers(self, n):
        """Who wrote the issue's title and body, and when: the author, every body edit, every title change.
        Returns [(login, iso_time)]; a deleted account is ''. Past 100 edits it adds ('', None): unknown, untrusted."""
        owner, name = self.repo.split('/', 1)
        d = self.graphql(WRITERS_QUERY, owner=owner, name=name, n=n)['repository']['issue']
        login = lambda a: ((a or {}).get('login') or '').lower()  # noqa: E731
        out = [(login(d['author']), d['createdAt'])]
        edits, renames = d['userContentEdits'], d['timelineItems']
        out += [(login(e['editor']), e['editedAt']) for e in edits['nodes']]
        out += [(login(e['actor']), e['createdAt']) for e in renames['nodes']]
        if edits['totalCount'] > len(edits['nodes']) or renames['totalCount'] > len(renames['nodes']):
            out.append(('', None))
        return out

    def permission(self, login):
        """admin, write, read or none: this account's permission on the repository (cached per instance)."""
        cache = self.__dict__.setdefault('_perm', {})
        if login not in cache:
            r = self.api(self.r('collaborators/%s/permission' % quote(login, safe='')), ok404=True) if login else None
            cache[login] = (r or {}).get('permission') or 'none'
        return cache[login]

    def reviews(self, n):
        return self.api(self.r('pulls/%d/reviews?per_page=100' % n), paginate=True)

    def review_comments(self, n):
        """Every inline review comment on the PR (path, line, commit_id, body, user)."""
        return self.api(self.r('pulls/%d/comments?per_page=100' % n), paginate=True) or []

    def job_log_tail(self, job_id, lines=60):
        """The last `lines` lines of a GitHub Actions job's log, or '' when it cannot be read (never raises)."""
        r = run(['gh', 'api', self.r('actions/jobs/%d/logs' % int(job_id))], env=self.env(), timeout=120)
        if r.returncode != 0:
            return ''
        return '\n'.join(r.stdout.rstrip('\n').splitlines()[-lines:])

    def check_runs(self, sha):
        """Every check run on the commit (all pages; each page is an object holding `check_runs`)."""
        pages = self.api(self.r('commits/%s/check-runs?per_page=100' % sha), paginate=True) or []
        return [r for p in pages for r in (p.get('check_runs') or [])]

    def workflow_runs(self, sha):
        """Every GitHub Actions run on the commit (all pages), or None when they cannot be read: the checks are then
        read without knowing which runs were replaced. With no commit: the runs still going on any commit."""
        asked = ['head_sha=' + sha] if sha else ['status=' + x for x in LIVE_RUNS]
        try:
            pages = [
                x for q in asked for x in self.api(self.r('actions/runs?%s&per_page=100' % q), paginate=True) or []
            ]
        except FactoryError:
            return None
        return [w for p in pages for w in (p.get('workflow_runs') or [])]

    def statuses(self, sha):
        """Every status on the commit, newest first, each with its `creator` (the combined endpoint omits it)."""
        return self.api(self.r('commits/%s/statuses?per_page=100' % sha), paginate=True) or []

    def post_status(self, sha, context, state, description):
        body = {'state': state, 'context': context, 'description': description[:140]}
        return self.api(self.r('statuses/%s' % sha), 'POST', body)

    def protect(self, branch, body):
        return self.api(self.r('branches/%s/protection' % quote(branch, safe='')), 'PUT', body)

    def protection(self, branch):
        """Branch protection on `branch`, or None when it is not protected."""
        return self.api(self.r('branches/%s/protection' % quote(branch, safe='')), ok404=True)

    def squash_allowed(self):
        """Whether the repository allows squash merging, which is how the factory lands work."""
        return (self.api('repos/%s' % self.repo) or {}).get('allow_squash_merge', True)

    def branch_rules(self, branch):
        """The rules repository rulesets put on `branch`: a list, each with a `type` (the shape is to be confirmed)."""
        got = self.api(self.r('rules/branches/%s' % quote(branch, safe='')), ok404=True)
        return got if isinstance(got, list) else []

    def file_on(self, branch, path, bom=False):
        """(text, blob sha) of `path` on `branch`, or (None, None); a byte-order mark is dropped unless `bom`."""
        got = self.api(self.r('contents/%s?ref=%s' % (quote(path), quote(branch, safe=''))), ok404=True)
        if not isinstance(got, dict) or got.get('type') != 'file':
            return None, None
        try:
            return base64.b64decode(got.get('content') or '').decode('utf-8' if bom else 'utf-8-sig'), got.get('sha')
        except (ValueError, UnicodeDecodeError):
            raise FactoryError('%s on %s is not readable text' % (path, branch)) from None

    def put_file(self, branch, path, text, message, sha=None):
        """Create or replace `path` on `branch` in one commit (refused by GitHub once the branch is protected)."""
        body = {'message': message, 'content': base64.b64encode(text.encode('utf-8')).decode(), 'branch': branch}
        if sha:
            body['sha'] = sha
        return self.api(self.r('contents/%s' % quote(path)), 'PUT', body)

    def git_commit(self, sha):
        """{'tree', 'parents'} of commit `sha` as GitHub records it, or None when GitHub has no such commit."""
        got = self.api(self.r('git/commits/%s' % sha), ok404=True)
        if not isinstance(got, dict):
            return None
        return {
            'tree': (got.get('tree') or {}).get('sha'),
            'parents': [p.get('sha') for p in got.get('parents') or []],
        }

    def compare(self, base, head):
        """{'status', 'merge_base'} of GitHub's comparison `base...head` (status 'ahead' or 'identical' means
        `base` is in `head`'s history), or None when GitHub cannot compare them."""
        got = self.api(self.r('compare/%s...%s?per_page=1' % (quote(base, safe=''), quote(head, safe=''))), ok404=True)
        if not isinstance(got, dict):
            return None
        return {'status': got.get('status'), 'merge_base': (got.get('merge_base_commit') or {}).get('sha')}

    def changed_files(self, base, head):
        """The paths `head` changes against `base`, a rename's old path too, or None when it cannot be told (GitHub
        lists no more than 300 files)."""
        got = self.api(self.r('compare/%s...%s' % (quote(base, safe=''), quote(head, safe=''))), ok404=True)
        rows = got.get('files') or [] if isinstance(got, dict) else [None] * 300
        return (
            None
            if len(rows) >= 300
            else [n for f in rows for n in (f.get('filename'), f.get('previous_filename')) if n]
        )

    def changed_patches(self, base, head):
        """{path: its patch} for the files `head` changes against `base` that GitHub shows a patch of."""
        got = self.api(self.r('compare/%s...%s' % (quote(base, safe=''), quote(head, safe=''))), ok404=True)
        rows = got.get('files') or [] if isinstance(got, dict) else []
        return {f['filename']: f['patch'] for f in rows if f.get('filename') and f.get('patch')}

    def merge_pr(self, n, sha, title, message):
        """Squash-merge PR n only if its head is still `sha` (GitHub refuses otherwise)."""
        body = {'sha': sha, 'merge_method': 'squash', 'commit_title': title, 'commit_message': message}
        return self.api(self.r('pulls/%d/merge' % n), 'PUT', body)

    def update_branch(self, n, sha):
        """Merge the base branch into PR n's branch (a new head), only if its head is still `sha`."""
        return self.api(self.r('pulls/%d/update-branch' % n), 'PUT', {'expected_head_sha': sha})

    def branch_sha(self, name):
        """The commit a branch points at, or None when there is no such branch."""
        got = self.api(self.r('git/ref/heads/%s' % quote(name, safe='/')), ok404=True)
        return ((got or {}).get('object') or {}).get('sha') if isinstance(got, dict) else None

    def create_branch(self, name, sha):
        return self.api(self.r('git/refs'), 'POST', {'ref': 'refs/heads/%s' % name, 'sha': sha})

    def delete_branch(self, name):
        return self.api(self.r('git/refs/heads/%s' % quote(name, safe='/')), 'DELETE')

    def delete_comment(self, cid):
        return self.api(self.r('issues/comments/%d' % cid), 'DELETE')

    def approve_pr(self, n, sha, body):
        """One approving review of exactly `sha`, as the account the call is made with."""
        return self.api(self.r('pulls/%d/reviews' % n), 'POST', {'commit_id': sha, 'event': 'APPROVE', 'body': body})

    def dismiss_reviews(self, n, message, who=None, states=('APPROVED',)):
        """Dismiss every standing review of a state in `states` (approvals, unless asked otherwise) on pull request #n
        (those of the account `who`, when it is named: an empty name is refused), with `message` as the reason."""
        if who == '':
            raise FactoryError('dismiss_reviews: the account is named')
        for r in self.reviews(n):
            if r.get('state') in states and (
                who is None or ((r.get('user') or {}).get('login') or '').lower() == who.lower()
            ):
                self.api(
                    self.r('pulls/%d/reviews/%d/dismissals' % (n, r['id'])),
                    'PUT',
                    {'message': 'Factory: ' + message[:200]},
                )

    def repo_named(self, name):
        """The repository `owner/name` as GitHub shows it, or None when there is none."""
        return self.api('repos/%s' % name, ok404=True)

    def repo_empty(self, name):
        """True when the repository `owner/name` has no branch yet."""
        return not self.api('repos/%s/branches' % name)

    def create_private_repo(self, name):
        """A new PRIVATE repository `owner/name` (under the account's own login or an organisation); a repository that
        GitHub does not say is private is a refusal."""
        owner, short = name.split('/', 1)
        mine = owner.lower() == (self.login() or '').lower()
        got = self.api('user/repos' if mine else 'orgs/%s/repos' % owner, 'POST', {'name': short, 'private': True})
        if not isinstance(got, dict) or got.get('private') is not True:
            raise FactoryError(FRESH['not_private'] % name)
        return got

    def create_pr(self, head, base, title, body):
        return self.api(self.r('pulls'), 'POST', {'head': head, 'base': base, 'title': title, 'body': body})

    def create_issue(self, title, body, labels=()):
        return self.api(self.r('issues'), 'POST', {'title': title, 'body': body, 'labels': list(labels)})
