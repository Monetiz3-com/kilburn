"""One card end to end on the joined path, with no network: an issue goes in, the runner runs the spec writer,
the merge job lands the spec task (manifest, contract, failing acceptance test), the runner runs the builder, and
the merge job lands the behaviour task. Agents are fakes that do in git and on GitHub what their prompt says; the
git side is real (a local bare origin), and GitHub is the in-memory RepoGitHub shared by the runner and the job."""

import copy
import os
import re
import unittest
from pathlib import Path
from unittest import mock

from helpers import dictated_first_line, sh
from repo_helpers import Project, git_
from sfk import mergejob, runner, tasks

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- src/export.txt exists\n'
ACCEPT = 'sh tests/acceptance/1/test_export.sh'
# a test command that discovers every test file, acceptance tests included: the gate and the grade run it without
# them, since an open task's acceptance test fails on purpose
TEST_CMD = 'for f in $(find tests -name "test_*.sh"); do sh "$f" || exit 1; done'


class Agents:
    """Each role does what its prompt asks: commits in its worktree, pushes, opens the PR with the body the prompt
    gives, or submits a GitHub review. Anything the prompt does not say, the fake does not know."""

    def __init__(self, gh, root):
        self.gh, self.root, self.ran = gh, Path(root), []
        self.build = {'src/export.txt': 'rows\n'}

    def launch(self, cfg, role, text, cwd, log_dir):
        self.ran.append(role)
        getattr(self, role.rstrip('2'))(text, Path(cwd))
        return True, None

    def _commit_push_open(self, text, cwd, files):
        br = sh('git', '-C', str(cwd), 'branch', '--show-current')
        assert ('on branch %s.' % br) in text, (br, text)
        for name, body in files.items():
            p = cwd / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        sh('git', '-C', str(cwd), 'add', '-A')
        sh('git', '-C', str(cwd), 'commit', '-q', '-m', 'work')
        sh('git', '-C', str(cwd), 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + br)
        head = sh('git', '-C', str(cwd), 'rev-parse', 'HEAD')
        open_ = [p for p in self.gh.prs_for_branch(br) if p['state'] == 'open']
        if open_:
            self.gh.stored(open_[-1]['number'])['head']['sha'] = head  # a push moves the head GitHub keeps
        else:
            body = re.search(r'exactly these lines:\n\n(.*?)\nand open one', text, re.S).group(1)
            if (
                not br.endswith(('.s', '.r', '.p', '.l')) and 'Unproven:' not in body
            ):  # a builder says what it did not prove
                body += '\n\nUnproven: nothing beyond the acceptance tests.'
            self.gh.open_task_pr(br, head, body)

    def spec_writer(self, text, cwd):
        manifest = (
            '{"id": "1", "parent": "", "kind": "behaviour", "paths": ["src/**"], "accept": "%s", "risk": [], '
            '"depends": []}\n' % ACCEPT
        )
        self._commit_push_open(
            text,
            cwd,
            {
                'docs/tasks/1/task.json': manifest,
                'docs/tasks/1/contract.md': '# 1\n\nsrc/export.txt exists.\n',
                'tests/acceptance/1/test_export.sh': 'test -f src/export.txt\n',
            },
        )

    def builder(self, text, cwd):
        self._commit_push_open(text, cwd, self.build)

    def spec_reviewer(self, text, cwd):
        self.reviewer(text, cwd, dictated_first_line(text) + '\nok')

    def spec_checker(self, text, cwd):
        self.reviewer(text, cwd, dictated_first_line(text) + '\nok')

    def build_checker(self, text, cwd):
        self.reviewer(text, cwd, dictated_first_line(text) + '\nok')

    def reviewer(self, text, cwd, body=''):
        # the review is submitted on the commit the prompt names, never on whatever the head is by then
        m = re.search(r'pulls/(\d+)/reviews -f commit_id=([0-9a-f]{40}) -f event=APPROVE', text)
        self.gh.review_at(self.gh.pr(int(m.group(1))), 'bot-review', 'APPROVED', m.group(2))
        self.gh.reviews_[int(m.group(1))][-1]['body'] = body


class Defaults(unittest.TestCase):
    def test_a_plain_code_change_needs_one_review_by_default(self):
        from sfk.common import DEFAULTS

        self.assertEqual(DEFAULTS['risk_policy']['none'], 'reviewer')
        self.assertEqual(mergejob.missing_approvals({'none'}, set(), dict(DEFAULTS)), ['none: one reviewer'])


class EndToEnd(unittest.TestCase):
    def setUp(self):
        # shipped defaults for which statuses count: the merger's grade counts in job mode with no allowlist
        self.p = Project(rules={'risk_policy': {'none': 'reviewer'}, 'test_cmd': TEST_CMD})
        self.job = self.p.gh  # the merge job's account
        self.gh = copy.copy(self.job)  # the runner's view of the same GitHub, as a person's account
        self.cfg = self.p.cfg()
        self.gh.me = self.cfg['accounts']['runner']  # the runner acts as the account the settings name for it
        self.gh.add_issue(1, CARD)
        self.runner_root = self.p.tmp / 'runner-computer'  # the runner is on another computer: its own clone and ledger
        git_(self.p.tmp, 'clone', '-q', git_(self.p.root, 'remote', 'get-url', 'origin'), str(self.runner_root))
        self.agents = Agents(self.job, self.p.root)

    def runner_cfg(self):
        return dict(self.cfg, approval_applied=str(self.p.tmp / 'runner-applied'))

    def cycle(self, k=12):
        out = []
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        for _ in range(k):
            with mock.patch.dict(os.environ, env):
                out += runner.tick(self.gh, self.runner_cfg(), self.runner_root, launch=self.agents.launch)
                out += mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)
            if self.gh.stage(1) in (['stage/done'], ['stage/human']):
                break
        return out

    def test_issue_in_spec_landed_then_behaviour_landed_by_the_merge_job(self):
        out = self.cycle()
        self.assertEqual(self.gh.stage(1), ['stage/done'], '\n'.join(out))
        self.assertEqual(self.agents.ran, ['spec_writer', 'spec_checker', 'spec_reviewer', 'builder', 'build_checker'])
        landed = self.p.landed()
        self.assertEqual(sorted(landed), ['1', '1.s'])
        spec_pr, build_pr = self.job.prs
        self.assertEqual((spec_pr['head']['ref'], build_pr['head']['ref']), ('task/1.s', 'task/1'))
        self.assertEqual({p['merged_by']['login'] for p in self.job.prs}, {'bot-merge'})
        # every approval is a GitHub review on the exact head that landed
        for pr, count in ((spec_pr, 2), (build_pr, 1)):  # the spec: a check and the planning side's review
            self.assertEqual(
                [(r['user']['login'], r['commit_id']) for r in self.job.reviews(pr['number'])],
                [('bot-review', pr['head']['sha'])] * count,
            )
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.assertEqual(tasks.show(self.p.root, 'origin/main', 'src/export.txt'), 'rows\n')
        self.assertEqual(tasks.manifests_at(self.p.root, 'origin/main')['1']['accept'], ACCEPT)
        self.assertEqual(build_pr['body'], 'Task: 1\n\nPart of #1\n\nUnproven: nothing beyond the acceptance tests.')
        self.assertEqual(self.gh.issues_[1]['state'], 'closed')  # the runner closed the card at done
        # both gates ran on every head: the runner's tests passed on the spec head without the new failing test
        for pr in self.job.prs:
            got = {s['context']: s['state'] for s in self.job.statuses(pr['head']['sha'])}
            self.assertEqual((got['factory/test'], got['factory/grader']), ('success', 'success'), got)

    def test_out_of_scope_build_is_refused_and_the_builder_tries_again(self):
        tries = iter([{'src/export.txt': 'rows\n', 'tests/acceptance/1/test_export.sh': 'true\n'}])
        real = self.agents.builder

        def builder(text, cwd):
            self.agents.build = next(tries, {'src/export.txt': 'rows\n', 'tests/acceptance/1/test_export.sh': None})
            if self.agents.build.get('tests/acceptance/1/test_export.sh', '') is None:  # restore the test
                git_(cwd, 'checkout', '-q', 'origin/main', '--', 'tests/acceptance/1/test_export.sh')
                self.agents.build = {'src/export.txt': 'rows\n'}
            assert 'Fix this first' not in text or 'refused' in text or 'checks still fail' in text, text
            real(text, cwd)

        self.agents.builder = builder
        out = self.cycle(16)
        self.assertEqual(self.gh.stage(1), ['stage/done'], '\n'.join(out))
        self.assertEqual(self.agents.ran.count('builder'), 2)
        self.assertTrue(any('refused' in line and 'not changeable' in line for line in out), '\n'.join(out))
        self.assertEqual(sorted(self.p.landed()), ['1', '1.s'])

    def test_a_review_is_bound_to_the_head_it_read(self):
        real = self.agents.build_checker

        def reviewer(text, cwd):
            pr = self.job.prs[-1]
            if pr['head']['ref'] == 'task/1':
                read = pr['head']['sha']
                self.job.push(pr, 'f' * 40)  # a new head arrives while the reviewer reads the old one
                real(text, cwd)
                self.assertEqual([r['commit_id'] for r in self.job.reviews(pr['number'])], [read])
                self.done = True
                return
            real(text, cwd)

        self.agents.build_checker = reviewer
        self.done = False
        for _ in range(12):
            self.cycle(1)
            if self.done:
                break
        self.assertTrue(self.done)
        self.cycle(2)
        self.assertFalse(self.job.prs[-1]['merged_at'])  # the approval of the older head does not land the new one

    def test_person_mode_stops_for_a_person_at_each_merge(self):
        self.p.main_commit('person mode', {'.factory/config.json': dict(mergejob_rules(self.p), merge_mode='person')})
        self.cfg = self.p.cfg()
        self.cycle()
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.assertIn('waiting for a person to merge PR #1', self.gh.comments_[1][-1]['body'])
        self.assertEqual(self.job.merges, [])


def mergejob_rules(project):
    import json

    return json.loads((project.root / '.factory' / 'config.json').read_text())


if __name__ == '__main__':
    unittest.main()
