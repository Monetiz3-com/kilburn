"""The example project, intake to landed, in solo mode, with no network. `examples/hello` is set
up as its quick start says: `factory init`, then the example's config. One issue is filed; the runner and the merge
job run in one process as one user (solo); every agent is a real process started by the runner's launch path,
running the example's scripted agent, which works through `git` (a local bare origin) and `gh` (a stand-in that
records its writes for the in-memory GitHub). The issue ends at stage/done with the spec and the build landed."""

import copy
import json
import os
import shutil
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from helpers import ID, repo_with_origin, sh
from repo_helpers import RepoGitHub, git_
from sfk import agents, mergejob, runner, tasks
from sfk.common import load_config

KIT = Path(__file__).resolve().parent.parent
EXAMPLE = KIT / 'examples' / 'hello'
STANDIN = Path(__file__).resolve().parent / 'gh_standin.py'
LOGINS = {'tok-build': 'bot-build', 'tok-review': 'bot-review'}


TITLE = 'Greet someone by name'  # as the quick start files it


class Example(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        git_(self.root, 'config', 'user.name', ID['GIT_AUTHOR_NAME'])  # agents commit in worktrees of this clone
        git_(self.root, 'config', 'user.email', ID['GIT_AUTHOR_EMAIL'])
        import factory

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}), redirect_stdout(StringIO()) as buf:
            self.assertEqual(factory.main(['init', '--apply']), 0, buf.getvalue())
        cfg = json.loads((EXAMPLE / 'factory.json').read_text())
        cfg.update(repo='acme/hello', owners=['the-owner'], readback='off')  # the example's agent plays no read-back
        cfg['accounts'].update(builder='bot-build', reviewer='bot-review', merger='bot-merge', runner='the-owner')
        for side in ('primary', 'secondary'):
            cfg['models'][side]['command'] = [sys.executable, str(EXAMPLE / 'agent.py')]
        (self.root / '.factory' / 'config.json').write_text(json.dumps(cfg, indent=2) + '\n')
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', 'factory init and the example config')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')

        self.job = RepoGitHub(self.root)  # the merge job's account (solo: the same person runs it)
        self.gh = copy.copy(self.job)  # the runner's view of the same GitHub
        self.gh.me = 'the-owner'
        self.gh.add_issue(1, (EXAMPLE / 'ISSUE.md').read_text(), title=TITLE)
        # the example's stand-in tool has no hook to leave a record of its calls: the runner is told it was guarded, as
        # a real tool's run is by the record of the guard's decisions (what an unrecorded run does is held in
        # test_the_work_area_and_the_guard_in_daily_use)
        guard = mock.patch.object(agents.hookcanary, 'guarded', return_value=True)
        guard.start()
        self.addCleanup(guard.stop)

        self.bin = self.tmp / 'bin'
        self.bin.mkdir()
        self.log = self.tmp / 'gh-calls.jsonl'
        gh = self.bin / 'gh'
        gh.write_text('#!/bin/sh\nexec "%s" "%s" "%s" "$@"\n' % (sys.executable, STANDIN, self.log))
        gh.chmod(0o755)
        self.ran = []

    def launch(self, cfg, role, text, cwd, log_dir):
        """The runner's real launch path (agents.launch), then GitHub catches up with what the agent did."""
        self.ran.append(role)
        env = {
            'PATH': '%s%s%s' % (self.bin, os.pathsep, os.environ['PATH']),
            'FACTORY_BUILDER_TOKEN': 'tok-build',
            'FACTORY_REVIEWER_TOKEN': 'tok-review',
        }
        with mock.patch.dict(os.environ, env):
            ok, log = agents.launch(cfg, role, text, cwd, log_dir)
        self.apply_gh_calls()
        return ok, log

    def apply_gh_calls(self):
        git_(self.root, 'fetch', '-q', 'origin')
        for pr in self.job.open_prs():  # a push to a PR's branch moves its head, as on GitHub
            self.job.stored(pr['number'])['head']['sha'] = git_(self.root, 'rev-parse', 'origin/' + pr['head']['ref'])
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        self.log.write_text('')
        for rec in map(json.loads, lines):
            who = LOGINS[rec['token']]
            if rec['cmd'] == 'pr_create':
                if not [p for p in self.job.prs_for_branch(rec['head']) if p['state'] == 'open']:
                    head = git_(self.root, 'rev-parse', 'origin/' + rec['head'])
                    body = rec['body']
                    if not rec['head'].endswith(('.s', '.r', '.p', '.l')) and 'Unproven:' not in body:
                        body += '\n\nUnproven: nothing beyond the acceptance tests.'  # what a builder adds
                    self.job.open_task_pr(rec['head'], head, body, author=who, title=rec['title'])
            elif rec['cmd'] == 'review':
                state = {'APPROVE': 'APPROVED', 'REQUEST_CHANGES': 'CHANGES_REQUESTED'}[rec['event']]
                self.job.review_at(self.job.pr(rec['pr']), who, state, rec['commit_id'])
                self.job.reviews_[rec['pr']][-1]['body'] = rec.get('body', '')

    def test_one_issue_from_intake_to_landed_in_solo_mode(self):
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        out = []
        for _ in range(12):
            with mock.patch.dict(os.environ, env):
                git_(self.root, 'fetch', '-q', 'origin')
                cfg = mergejob.rules_config(self.root, 'origin/main', load_config(self.root))
                out += runner.tick(
                    self.gh, dict(cfg, approval_applied=str(self.tmp / 'runner-applied')), self.root, launch=self.launch
                )
                for pr in self.job.open_prs():  # the owner approves the build on GitHub (owner_approval: every)
                    if pr['head']['ref'] == 'task/1' and not any(
                        r['user']['login'] == 'the-owner' and r['commit_id'] == pr['head']['sha']
                        for r in self.job.reviews(pr['number'])
                    ):
                        self.job.review_at(pr, 'the-owner', 'APPROVED', pr['head']['sha'])
                out += mergejob.pass_once(self.job, cfg, self.root, out=lambda s: None)
            if self.gh.stage(1) in (['stage/done'], ['stage/human']):
                break
        self.assertEqual(self.gh.stage(1), ['stage/done'], '\n'.join(out))
        self.assertEqual(self.ran, ['spec_writer', 'spec_checker', 'spec_reviewer', 'builder', 'build_checker'])
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertEqual(sorted(tasks.landed(self.root, 'origin/main')), ['1', '1.s'])
        self.assertIn("'Hello, %s!'", tasks.show(self.root, 'origin/main', 'src/greet.py'))
        self.assertEqual({p['merged_by']['login'] for p in self.job.prs}, {'bot-merge'})
        self.assertEqual(self.gh.issues_[1]['state'], 'closed')
        # the landed code passes the example's acceptance test on a clean checkout of main
        check = self.tmp / 'check'
        sh('git', 'clone', '-q', str(self.tmp / 'origin.git'), str(check))
        sh('sh', 'tests/acceptance/1/test_greet.sh', cwd=str(check))

    def test_the_example_agent_refuses_another_issue(self):
        import subprocess

        prompt = (
            'You are the builder of Kilburn, a software factory. Build task 7 on branch task/7.\n\n'
            '## Goal\nWrite a poem.\n\n## Acceptance\n- `poem()` rhymes\n'
        )
        for text in ('Write a poem.', prompt, prompt.replace('builder', 'reviewer')):
            r = subprocess.run([sys.executable, str(EXAMPLE / 'agent.py')], input=text, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, text)
            self.assertIn('only knows the hello example', r.stderr)


if __name__ == '__main__':
    unittest.main()
