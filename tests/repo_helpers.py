"""A real project with a local bare origin, plus a fake GitHub whose merges land real squash commits on that origin.
Used by the merge-job tests."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path, before anything of the kit is imported)

import gh_shapes
from planning.idpattern import kept

from fake import FakeGitHub
from helpers import ID, repo_with_origin, sh
from sfk.common import FactoryError

RULES = {
    'repo': 'acme/widgets',
    'local_origin': True,  # the tests' origin is a folder
    'merge_mode': 'job',
    'readback': 'off',  # the read-back before a build has its own tests
    'spec_design': 'off',  # tests of other rules grade plain contracts; the design part's own tests turn it on
    'accounts': {
        'builder': 'bot-build',
        'reviewer': 'bot-review',
        'reviewer2': 'bot-review2',
        'merger': 'bot-merge',
        'runner': 'runner-person',
    },
    'owners': ['the-owner'],
    'acceptance_tests': ['tests/acceptance/**/test_*.sh'],
    'acceptance_test_cmd': 'sh {path}',
    'acceptance_ran_patterns': [],
    'acceptance_passed_patterns': [],
    'acceptance_failed_patterns': [],
    'kit_paths': ['kit/**'],
    'risk_policy': {'none': 'none'},  # these tests are about grading; the shipped default asks one review
    'owner_approval': 'risk',  # and the owner's approval of every card has its own tests
}


def git_(root, *args):
    return sh('git', '-C', str(root), *args)


def commit_all(root, msg):
    git_(root, 'add', '-A')
    git_(root, 'commit', '-q', '--allow-empty', '-m', msg)
    return git_(root, 'rev-parse', 'HEAD')


def commit_files(root, msg, files):
    """Write `files` and commit them. A name that differs from another name of the tree (or of `files`) only by case or
    accent form goes into the commit through git's index and never through the folder: on a disk that folds case the
    two are one file there, and a write of one would change the other."""
    import unicodedata

    fold = lambda n: unicodedata.normalize('NFD', n).casefold()  # noqa: E731
    names = git_(root, 'ls-files', '-z').split('\0') + list(files)
    twins = {n for n in files if any(m != n and fold(m) == fold(n) for m in names)}
    write(root, {n: t for n, t in files.items() if n not in twins})
    git_(root, 'add', '-A')
    for name in sorted(twins):
        text = files[name]
        if text is None:
            git_(root, 'update-index', '--force-remove', '--', name)
            continue
        data = text if isinstance(text, str) else json.dumps(text, indent=2) + '\n'
        blob = subprocess.run(
            ['git', '-C', str(root), 'hash-object', '-w', '--stdin'],
            input=data,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        git_(root, 'update-index', '--add', '--cacheinfo', '100644,%s,%s' % (blob, name))
    git_(root, 'commit', '-q', '--allow-empty', '-m', msg)
    return git_(root, 'rev-parse', 'HEAD')


def write(root, files):
    for name, text in files.items():
        p = Path(root) / name
        if text is None:
            if p.exists():
                p.unlink()
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if isinstance(text, str) else json.dumps(text, indent=2) + '\n')


def manifest(tid, paths, accept, kind='behaviour', parent='', risk=(), depends=()):
    return {
        'docs/tasks/%s/task.json' % tid: {
            'id': tid,
            'parent': parent,
            'kind': kind,
            'paths': list(paths),
            'accept': accept,
            'risk': list(risk),
            'depends': list(depends),
        },
        'docs/tasks/%s/contract.md' % tid: '# %s\n\nWhat %s promises.\n' % (tid, tid),
    }


def gh_error(message, code):
    """What `gh api` prints for a refusal and the real client turns into its plain sentence (with the raw text kept as
    `detail`): `gh: <message> (HTTP <code>)`."""
    from sfk.github import refused

    return refused('gh: %s (HTTP %d)' % (message, code))


class Project:
    """A project whose main holds the rules, and helpers to push task branches."""

    def __init__(self, rules=None, files=None):
        rules = dict(rules or {})
        recipes = rules.pop('_servers', None)  # {name: recipe}: the servers of the project's pack, on main
        files = dict(files or {}, **{'.factory/packs/team/servers/%s.json' % n: r for n, r in (recipes or {}).items()})
        self.tmp, self.root = repo_with_origin()
        self.rules = dict(RULES, **rules)
        write(self.root, {'.factory/config.json': dict(RULES, **rules)})
        write(self.root, files)
        commit_all(self.root, 'rules')  # the copy is already on main at origin's tip: no fetch, no checkout
        git_(self.root, 'push', '-q', 'origin', 'main')
        self.gh = RepoGitHub(self.root)

    def main_commit(self, msg, files=None):
        """A direct commit on main (test setup only: stands for earlier landings)."""
        git_(self.root, 'fetch', '-q', 'origin')
        git_(self.root, 'checkout', '-q', '-B', 'main', 'origin/main')
        sha = commit_files(self.root, msg, files or {})
        git_(self.root, 'push', '-q', 'origin', 'main')
        return sha

    def branch(self, name, files, base='main', msg='work', orphan=False):
        git_(self.root, 'fetch', '-q', 'origin')
        if orphan:
            git_(self.root, 'checkout', '-q', '--orphan', name)
            git_(self.root, 'rm', '-rqf', '.')
        else:
            git_(self.root, 'checkout', '-q', '-B', name, 'origin/' + base if base == 'main' else base)
        sha = commit_files(self.root, msg, files)
        git_(self.root, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + name)
        git_(self.root, 'checkout', '-q', '-f', 'main')
        if orphan:
            git_(self.root, 'clean', '-qfd')
        return sha

    def pr(self, task, files, branch=None, body=None, **kw):
        branch = branch or 'task/' + task
        head = self.branch(branch, files, **kw)
        pr = self.gh.open_task_pr(
            branch,
            head,
            body
            if body is not None
            else 'Change.\n\nTask: %s\n\nUnproven: nothing beyond the acceptance tests.\n' % task,
        )
        m = re.match(r'task/(\d+)', branch)
        if (
            m and self.rules.get('project') == 'existing'
        ):  # the runner records opening a pull request on a project adopted
            from adoption import adopt

            n = int(m.group(1))
            self.gh.comments_.setdefault(n, [])
            self.gh.say(
                n,
                self.rules['accounts']['runner'],
                'Factory: opened #%d.\n\n%s%d -->' % (pr['number'], adopt.OPENED, pr['number']),
            )
        return pr

    @kept
    def cfg(self):
        from sfk import mergejob
        from sfk.common import load_config

        git_(self.root, 'fetch', '-q', 'origin')
        return mergejob.rules_config(self.root, 'origin/main', load_config(self.root))

    def run(self, dry=False, gates='success', wrapper='["env"]'):
        from unittest import mock

        from sfk import mergejob

        for pr in self.gh.open_prs() if gates else []:  # the runner's tick: its gates on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.gh.status_of(pr['head']['sha'], ctx):
                    self.gh.post_status(pr['head']['sha'], ctx, gates, 'runner gate')
        out = []
        with mock.patch.dict(
            os.environ, {mergejob.WRAPPER_ENV: wrapper}
        ):  # throwaway repo: no isolation needed, unless a test brings one
            lines = mergejob.pass_once(self.gh, self.cfg(), self.root, dry=dry, out=out.append)
        return lines, out

    def landed(self):
        from sfk import tasks

        git_(self.root, 'fetch', '-q', 'origin')
        return tasks.landed(self.root, 'origin/main')


class RepoGitHub(FakeGitHub):
    """FakeGitHub plus what the merge job needs: statuses with their creator, protection, squash merges that land
    on the local origin, and issue creation."""

    def __init__(self, root, login='bot-merge'):
        super().__init__(login=login)
        self.root = Path(root)
        self.protected = True
        self.created = []
        self.merges = []
        self.updates = []
        self.number = 0
        self.origin_url = git_(self.root, 'remote', 'get-url', 'origin')  # GitHub's side, whatever the checkout says

    def create_pr(self, head, base, title, body):
        """What `factory plan open` calls: a pull request for a branch that is already on origin, as the builder."""
        git_(self.root, 'fetch', '-q', 'origin', head)
        return self.open_task_pr(head, git_(self.root, 'rev-parse', 'FETCH_HEAD'), body, title=title)

    def open_task_pr(self, branch, head, body, author='bot-build', title='Task change'):
        self.number += 1
        base = git_(self.root, 'rev-parse', 'origin/main')
        pr = {
            'number': self.number,
            'title': title,
            'body': body,
            'state': 'open',
            'merged_at': None,
            'merged_by': None,
            'user': {'login': author},
            'head': {'sha': head, 'ref': branch},
            'base': {'ref': 'main', 'sha': base},
            'draft': False,
        }
        self.prs.append(pr)
        self.reviews_.setdefault(pr['number'], [])
        self.comments_.setdefault(pr['number'], [])
        return pr

    @gh_shapes.read
    def changed_files(self, base, head):
        """The paths `head` changes against `base`, as GitHub's comparison lists them: from the real origin here."""
        try:
            git_(self.root, 'fetch', '-q', 'origin')
            got = git_(self.root, 'diff', '--no-renames', '--name-only', '-z', 'origin/' + base, head)
        except (
            subprocess.CalledProcessError
        ):  # a head the origin never had (a made-up one): what was pushed in the fake
            return super().changed_files(base, head)
        return sorted(p for p in got.split('\0') if p)

    def stamp(self):
        """GitHub's clock: each write a second later."""
        self.t = getattr(self, 't', 0) + 1
        return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(1_800_000_000 + self.t))

    def post_status(self, sha, context, state, description, creator=None):
        row = {
            'context': context,
            'state': state,
            'description': description[:140],
            'creator': {'login': creator or self.me},
        }
        row['created_at'] = self.stamp()
        self.statuses_.setdefault(sha, []).insert(0, row)

    @gh_shapes.read
    def status_of(self, sha, context):
        return next((s for s in self.statuses_.get(sha, []) if s['context'] == context), None)

    def comment(self, n, body):
        self.comments_.setdefault(n, [])
        self.say(n, self.me, body)

    def protect(self, branch, body):
        """What `factory protect --apply` sends, kept and read back the way GitHub reads it: the nested form (a switch
        is `{"enabled": ...}`, a user is an object, a required check is also listed under `checks`)."""
        read = dict(body)
        for key in ('enforce_admins', 'allow_force_pushes', 'allow_deletions'):
            if key in read and not isinstance(read[key], dict):
                read[key] = {'enabled': bool(read[key])}
        checks = body.get('required_status_checks')
        if checks:
            sent = checks.get('checks') or [{'context': c, 'app_id': -1} for c in checks.get('contexts') or []]
            read['required_status_checks'] = dict(  # a write names its checks with app ids (-1: any app)
                checks,
                contexts=[c['context'] for c in sent],
                checks=[{'context': c['context'], 'app_id': None if c['app_id'] == -1 else c['app_id']} for c in sent],
            )
        if body.get('restrictions'):
            read['restrictions'] = dict(
                body['restrictions'], users=[{'login': u} for u in body['restrictions'].get('users') or []]
            )
        self.protected = read

    @gh_shapes.read
    def protection(self, branch):
        """GitHub's reading of a complete protection for merge_mode job (None when unprotected)."""
        if not self.protected:
            return None
        if isinstance(self.protected, dict):
            return self.protected
        ctx = ['factory/scan', 'factory/test', 'factory/grader', 'factory/review']
        return {
            'required_status_checks': {'strict': True, 'contexts': ctx},
            'required_pull_request_reviews': {'dismiss_stale_reviews': True, 'require_last_push_approval': True},
            'allow_force_pushes': {'enabled': False},
            'allow_deletions': {'enabled': False},
            'enforce_admins': {'enabled': True},
            'restrictions': {'users': [{'login': 'bot-merge'}], 'teams': [], 'apps': []},
        }

    def origin(self):
        return self.origin_url

    @gh_shapes.read
    def git_commit(self, sha):
        """GitHub's record of a commit: read from the origin repository, never from the project checkout."""
        r = subprocess.run(['git', '-C', self.origin(), 'rev-list', '--parents', '-n', '1', sha], capture_output=True)
        if r.returncode != 0:
            return None
        tree = sh('git', '-C', self.origin(), 'rev-parse', sha + '^{tree}')
        return {'tree': tree, 'parents': r.stdout.decode().split()[1:]}

    @gh_shapes.read
    def compare(self, base, head):
        """GitHub's compare base...head on the origin repository: its merge base and how the two relate."""
        o = self.origin()
        mb = subprocess.run(['git', '-C', o, 'merge-base', base, head], capture_output=True, text=True)
        if mb.returncode != 0:
            return None
        b, h, m = (sh('git', '-C', o, 'rev-parse', x) for x in (base, head, mb.stdout.strip()))
        status = 'identical' if b == h else 'ahead' if m == b else 'behind' if m == h else 'diverged'
        return {'status': status, 'merge_base': m}

    def review_at(self, pr, who, state, sha):
        spec = pr['head']['ref'].endswith(('.s', '.r'))  # a spec PR is approved by the planning side
        body = {
            'bot-review': 'Factory %s\n(test)' % ('review: spec_reviewer' if spec else 'check: build_checker'),
            'bot-review2': 'Factory review: reviewer2\n(test)',
        }.get(who, '')
        self.reviews_[pr['number']].append({'user': {'login': who}, 'state': state, 'commit_id': sha, 'body': body})

    def merge_pr(self, n, sha, title, message):
        pr = self.stored(n)
        restricted = ((self.protection('main') or {}).get('restrictions') or {}).get('users')
        if restricted is not None and self.me not in [u.get('login') for u in restricted]:
            self.refused_for = getattr(self, 'refused_for', []) + [self.me]  # GitHub's own rule for who may merge
            raise gh_error('Pushes to main are restricted: %s may not merge' % self.me, 403)
        if getattr(self, 'refuse', ''):  # GitHub's own rules refuse it (a review it dismissed, say)
            self.refused = getattr(self, 'refused', 0) + 1
            raise gh_error(self.refuse, 405)
        if pr['head']['sha'] != sha:
            raise gh_error('Head branch was modified. Review and try the merge again.', 409)
        checks = (self.protection('main') or {}).get('required_status_checks') or {}
        strict = checks.get('strict')
        unmet = [c for c in checks.get('contexts') or [] if (self.status_of(sha, c) or {}).get('state') != 'success']
        if unmet:  # GitHub refuses a merge while a required status is missing, pending or failed
            raise gh_error('Required status check %s is expected.' % ', '.join(unmet), 405)
        git_(self.root, 'fetch', '-q', 'origin')
        if (
            strict
            and subprocess.run(
                ['git', '-C', str(self.root), 'merge-base', '--is-ancestor', 'origin/main', sha]
            ).returncode
        ):
            raise gh_error('Head branch is not up to date with the base branch', 405)
        work = Path(tempfile.mkdtemp())
        try:
            origin = git_(self.root, 'remote', 'get-url', 'origin')
            sh('git', 'clone', '-q', origin, str(work / 'c'))
            c = str(work / 'c')
            r = subprocess.run(
                ['git', '-C', c, 'merge', '--squash', sha], capture_output=True, text=True, env=dict(os.environ, **ID)
            )
            if r.returncode != 0:
                raise gh_error('Pull Request is not mergeable', 405)
            sh('git', '-C', c, 'commit', '-q', '--allow-empty', '-m', title, '-m', message)
            sh('git', '-C', c, 'push', '-q', 'origin', 'HEAD:main')
        finally:
            shutil.rmtree(str(work), ignore_errors=True)
        git_(self.root, 'fetch', '-q', 'origin')
        pr.update(state='closed', merged_at='2026-11-22T00:00:00Z', merged_by={'login': self.me})
        pr['merge_commit_sha'] = git_(self.root, 'rev-parse', 'origin/main')
        self.merges.append((n, sha, title, message))
        return {'merged': True, 'sha': git_(self.root, 'rev-parse', 'origin/main')}

    def update_branch(self, n, sha):
        """GitHub's update-branch: merge main into the PR's branch, a new head."""
        pr = self.stored(n)
        if pr['head']['sha'] != sha:
            raise FactoryError('expected head sha differs')
        work = Path(tempfile.mkdtemp())
        try:
            sh('git', 'clone', '-q', git_(self.root, 'remote', 'get-url', 'origin'), str(work / 'c'))
            c = str(work / 'c')
            sh('git', '-C', c, 'fetch', '-q', 'origin', sha)
            sh('git', '-C', c, 'checkout', '-q', '--detach', sha)
            r = subprocess.run(
                ['git', '-C', c, 'merge', '-q', '--no-edit', 'origin/main'],
                capture_output=True,
                text=True,
                env=dict(os.environ, **ID),
            )
            if r.returncode != 0:
                raise FactoryError('merge conflict')
            sh('git', '-C', c, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + pr['head']['ref'])
            pr['head']['sha'] = sh('git', '-C', c, 'rev-parse', 'HEAD')
        finally:
            shutil.rmtree(str(work), ignore_errors=True)
        self.updates.append((n, sha, pr['head']['sha']))
        return {}

    def create_issue(self, title, body, labels=()):
        n = 500 + len(self.created)
        self.add_issue(n, body, labels=tuple(labels), title=title)
        self.created.append((n, title, body))
        return {'number': n}


def server(start, stop='', ready='true', limit=20):
    """A server recipe for a pack on main (`Project(rules, _servers={name: ...})`): the commands are shell text."""
    return {k: v for k, v in dict(start=start, ready=ready, stop=stop, limit_seconds=limit).items() if v}


def failing_server(start, name='db'):
    """Rules and recipe for a server that never comes up: its start command is `start` and nothing is ever ready."""
    return {'gate_servers': [name], '_servers': {name: server(start, ready='false')}}
