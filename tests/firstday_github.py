"""GitHub for the first-day walk: the tests' in-memory `RepoGitHub`, made to act on a REAL bare repository where the
kit's calls write to a branch. (`fake.FakeGitHub` keeps a branch the kit makes through GitHub's contents API in a
dictionary, which no `git fetch` can read: a walk needs the branch to be a real branch of the bare origin, so that the
owner's merge of the settings pull request puts real files on a real `main`, and the project's `git pull` gets them.)

Imported only by `firstday_launcher.py`, after its inert `_paths` module is in place."""

import os
import subprocess
import tempfile

from repo_helpers import RepoGitHub
from sfk.common import FactoryError

ID = {
    'GIT_AUTHOR_NAME': 'GitHub',
    'GIT_AUTHOR_EMAIL': 'noreply@users.noreply.github.com',
    'GIT_COMMITTER_NAME': 'GitHub',
    'GIT_COMMITTER_EMAIL': 'noreply@users.noreply.github.com',
}


class DayGitHub(RepoGitHub):
    """What the kit writes through the contents and references calls lands on the bare origin as real commits."""

    def bare(self, *args, stdin=None, env=None):
        done = subprocess.run(
            ['git', '--git-dir', str(self.origin_url), *args],
            input=stdin,
            capture_output=True,
            text=True,
            env=dict(os.environ, **ID, **(env or {})),
        )
        if done.returncode:
            raise FactoryError('git %s: %s' % (' '.join(args[:2]), done.stderr.strip()[-300:]))
        return done.stdout.strip()

    def tip(self, branch):
        got = subprocess.run(
            ['git', '--git-dir', str(self.origin_url), 'rev-parse', '-q', '--verify', 'refs/heads/' + branch],
            capture_output=True,
            text=True,
        )
        return got.stdout.strip() or None

    def branch_sha(self, name):
        return self.tip(name)

    def create_branch(self, name, sha):
        if self.tip(name):
            raise FactoryError('git/refs: HTTP 422 Reference already exists')
        self.bare('update-ref', 'refs/heads/' + name, sha)

    def file_on(self, branch, path, bom=False):
        tip = self.tip(branch)
        if not tip:
            return None, None
        done = subprocess.run(
            ['git', '--git-dir', str(self.origin_url), 'show', '%s:%s' % (tip, path)], capture_output=True, text=True
        )
        if done.returncode:
            return None, None
        text = (
            done.stdout if bom else done.stdout.lstrip('\ufeff')
        )  # as the real reader: a mark is dropped unless asked
        return text, self.bare('rev-parse', '%s:%s' % (tip, path))

    def put_file(self, branch, path, text, message, sha=None):
        tip = self.tip(branch)
        if not tip:
            raise FactoryError('contents/%s: HTTP 404 Not Found' % path)
        with tempfile.TemporaryDirectory() as folder:
            env = {'GIT_INDEX_FILE': os.path.join(folder, 'index')}
            self.bare('read-tree', tip, env=env)
            blob = self.bare('hash-object', '-w', '--stdin', stdin=text)
            self.bare('update-index', '--add', '--cacheinfo', '100644,%s,%s' % (blob, path), env=env)
            tree = self.bare('write-tree', env=env)
        commit = self.bare('commit-tree', tree, '-p', tip, '-m', message)
        self.bare('update-ref', 'refs/heads/' + branch, commit)

    def create_pr(self, head, base, title, body):
        pr = self.open_task_pr(head, self.tip(head), body, author=self.me, title=title)
        pr['base']['sha'] = self.tip(base)
        return {'number': pr['number']}

    def owner_merges(self, number):
        """The owner's press of GitHub's merge button on a pull request (an administrator: no required check stops
        it): a squash merge on the bare origin, the pull request closed and merged."""
        pr = self.stored(number)
        protected, self.protected = self.protected, False
        me, self.me = self.me, 'the-owner'
        try:
            self.merge_pr(
                number,
                pr['head']['sha'] if not self.tip(pr['head']['ref']) else self.tip(pr['head']['ref']),
                pr['title'],
                pr['body'] or '',
            )
        finally:
            self.protected, self.me = protected, me
        return self.tip('main')

    # ---- the raw client: the few REST reads the kit makes outside the methods the double already has
    repo = 'acme/widgets'

    def r(self, tail):
        return 'repos/%s/%s' % (self.repo, tail)

    def env(self, *args, **kwargs):
        return {}

    def graphql(self, *args, **kwargs):
        raise FactoryError('the first-day walk answers no GraphQL read')

    def api(self, path, method='GET', body=None, paginate=False, ok404=False):
        """GitHub's REST answers for the reads the kit makes with its own path (`gh api PATH`): the signed-in
        account, the repository, its newest commit on a branch, its branches, pull requests and issues. A path the
        walk has no answer for is refused loudly, so a new kind of read shows as a gap of the harness, never as an
        empty answer."""
        base = path.split('?')[0]
        mine = 'repos/%s' % self.repo
        if base == 'user':
            return {'login': self.me}
        if base == mine:
            return {
                'full_name': self.repo,
                'private': True,
                'default_branch': 'main',
                'owner': {'type': 'User', 'login': self.repo.split('/')[0]},
                'permissions': {'admin': True, 'push': True, 'pull': True},
            }
        if base.startswith(mine + '/commits/'):
            sha = self.tip(base.rsplit('/', 1)[1])
            return {'sha': sha} if sha else None
        if base == mine + '/branches':
            names = self.bare('for-each-ref', '--format=%(refname:short)', 'refs/heads').split()
            return [{'name': n} for n in names][: 1 if 'per_page=1' in path else 100]
        if base == mine + '/collaborators':
            logins = ('the-owner', 'bot-build', 'bot-review', 'bot-merge')
            return [
                {'login': n, 'permissions': {'admin': n == 'the-owner', 'push': True, 'pull': True}} for n in logins
            ]
        if base == mine + '/pulls':
            return self.open_prs()[:1] if 'per_page=1' in path else self.open_prs()
        if base == mine + '/issues':
            return [self.issue(n) for n in sorted(self.issues_)][:1] if 'per_page=1' in path else []
        raise FactoryError('the first-day walk has no answer for GitHub read %s %s' % (method, path))

    # ---- a new private repository (the owner's `fresh --yes` in a new home): a bare repository on GitHub's side
    def create_private_repo(self, name):
        done = super().create_private_repo(name)
        folder = os.path.join(os.path.dirname(os.path.dirname(str(self.origin_url))), name.lower() + '.git')
        os.makedirs(os.path.dirname(folder), exist_ok=True)
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', folder], check=True)
        return done

    # ---- what an agent does through `gh` (the walk's `gh` shim calls these through the launcher's `@op`)
    def agent_pr(self, login, head, base, title, body):
        """`gh pr create`: the pull request of a branch the agent pushed to the bare origin, opened as `login`."""
        me, self.me = self.me, login
        try:
            return self.create_pr(head, base, title, body)
        finally:
            self.me = me

    def agent_review(self, login, number, commit_id, event, body):
        """`gh api repos/.../pulls/N/reviews -f commit_id=.. -f event=.. -f body=..`: a review of that head, by
        `login`."""
        state = {'APPROVE': 'APPROVED', 'REQUEST_CHANGES': 'CHANGES_REQUESTED', 'COMMENT': 'COMMENTED'}[event]
        self.stored(int(number))
        self.reviews_.setdefault(int(number), []).append(
            {'user': {'login': login}, 'state': state, 'commit_id': commit_id, 'body': body}
        )
        return {'state': state}

    def reviews_of(self, number):
        """The reviews on a pull request, as the double holds them (for the walk to look at)."""
        return self.reviews_.get(int(number), [])

    def page_body(self):
        """The text of the status page issue, where the page prints the owner's line to type."""
        page = next(i for i in self.issues_.values() if 'factory-page' in [x['name'] for x in i['labels']])
        return page['body']

    def comments_of(self, number):
        """The comments on an issue or pull request, as the double holds them: [(who, text)]."""
        return [(c['user']['login'], c['body']) for c in self.comments_.get(int(number), [])]

    def statuses_of(self, number):
        """[(context, state, description)] of the head of a pull request (for the walk to say why a change waits)."""
        sha = self.stored(int(number))['head']['sha']
        return [(x['context'], x['state'], x['description']) for x in self.statuses_.get(sha, [])]

    def label(self, number, name):
        """The old process puts its queue's label on a pull request (a person or the old agent, not the kit)."""
        self.stored(int(number)).setdefault('labels', []).append({'name': name})

    def unlabel(self, number, name):
        """The owner takes the old queue's label off a pull request."""
        pr = self.stored(int(number))
        pr['labels'] = [x for x in pr.get('labels', []) if x.get('name') != name]

    def prs_state(self):
        """[(number, head branch, author, state, merged by, who reviewed it)] of every pull request the double holds."""
        return [
            (
                p['number'],
                p['head']['ref'],
                p['user']['login'],
                p['state'],
                (p.get('merged_by') or {}).get('login', ''),
                sorted({r['user']['login'] for r in self.reviews_.get(p['number'], [])}),
            )
            for p in self.prs
        ]

    def permission(self, login):
        """What each account may do: the owner of the repository is its administrator, the bots have write."""
        who = str(login).lower()
        return 'admin' if who == 'the-owner' else 'write' if who.startswith('bot-') else 'none'
