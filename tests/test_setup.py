"""init, doctor, protect, gates, agents and the gh wrapper, against real git and stand-in binaries."""

import copy
import json
import os
import subprocess
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG, FakeGitHub
from helpers import fake_bin, no_fetch, not_a_mac, repo_with_origin, sh
from sfk import agents, flow, gates, mergejob, plan
from sfk.common import FactoryError
from sfk.github import GitHub


class Init(unittest.TestCase):
    def test_init_under_umask_002_writes_once(self):
        old = os.umask(0o002)
        try:
            tmp, root = repo_with_origin()
            (root / '.gitignore').write_text('node_modules/')  # no trailing newline
            setup.init(root, apply=True, out=lambda *_: None)
            setup.init(root, apply=True, out=lambda *_: None)
        finally:
            os.umask(old)
        gi = (root / '.gitignore').read_text().splitlines()
        self.assertEqual(gi[0], 'node_modules/')
        for line in plan.IGNORE:
            self.assertEqual(gi.count(line), 1)
        self.assertTrue((root / '.github' / 'ISSUE_TEMPLATE' / 'factory-card.md').exists())
        cfg = json.loads((root / '.factory' / 'config.json').read_text())
        self.assertIn('accounts', cfg)

    def test_what_the_runner_writes_under_records_is_ignored_after_init(self):
        tmp, root = repo_with_origin()
        setup.init(root, apply=True, out=lambda *_: None)
        (root / '.factory' / 'records').mkdir(parents=True)
        (root / '.factory' / 'records' / 'records.jsonl').write_text('{}\n')
        status = sh('git', '-C', str(root), 'status', '--porcelain', '--untracked-files=all')
        self.assertNotIn('.factory/records', status)  # a record is the machine's own file, never a change to commit

    def test_dry_run_writes_nothing(self):
        tmp, root = repo_with_origin()
        lines = []
        setup.init(root, apply=False, out=lines.append)
        self.assertFalse((root / '.factory' / 'config.json').exists())
        self.assertIn('dry run', lines[-1])

    def test_repo_detected_from_remote(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        self.assertEqual(setup.detect_repo(root), 'acme/widgets')


class Protect(unittest.TestCase):
    def test_protection_requires_checks_and_a_review_of_the_last_push(self):
        body = mergejob.protection(CFG)
        self.assertEqual(body['required_status_checks']['contexts'], ['factory/scan', 'factory/test'])
        r = body['required_pull_request_reviews']
        self.assertTrue(r['require_last_push_approval'] and r['dismiss_stale_reviews'])
        cfg = dict(CFG, required_checks=['ci / test'])
        self.assertEqual(
            mergejob.protection(cfg)['required_status_checks']['contexts'],
            ['factory/scan', 'factory/test', 'ci / test'],
        )

    def test_doctor_names_ci_whose_statuses_the_flow_ignores(self):
        gh = FakeGitHub()
        gh.api = lambda path, **k: {'sha': 'c' * 40}
        gh.r = lambda p: p
        gh.post_status('c' * 40, 'jenkins', 'failure', 'red', creator='ci-bot')
        gh.post_status('c' * 40, 'factory/test', 'success', 'forged', creator='bot-build')
        cfg = dict(CFG, accounts=dict(CFG['accounts'], runner=gh.login()))
        got = setup.ignored_status_creators(cfg, gh)
        self.assertEqual(len(got), 1)
        self.assertIn('ci-bot (jenkins)', got[0])
        self.assertEqual(setup.ignored_status_creators(dict(cfg, status_creators=['CI-Bot']), gh), [])


GH = r"""
case "$*" in
  *"api -X GET user"*) case "$GH_TOKEN" in b*) echo '{"login":"bot-build"}';; r*) echo '{"login":"bot-review"}';;
                       '') echo '{"login":"runner-person"}';; *) echo '{"login":"wrong"}';; esac ;;
  *"/protection"*) echo 'PROTECTION' ;;
  *"page=1"*) printf '[{"number":1},{"number":2,"pull_request":{"url":"https://h.io/repos/a/w/pulls/2"}}]\n' ;;
  *) echo "unexpected $*" >&2; exit 1 ;;
esac
""".replace(
    'PROTECTION',
    json.dumps(
        {
            'required_pull_request_reviews': {'dismiss_stale_reviews': True, 'require_last_push_approval': True},
            'required_status_checks': {'strict': True, 'contexts': ['factory/scan', 'factory/test']},
        }
    ),
)


# an acceptance test that is a unittest module and also runs as a script, so the task's own `accept` and the grade's
# test command both run it
TEST_NEEDING_SRC_ONE = (
    'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        open("src/one")\n\n\n'
    'if __name__ == "__main__":\n    unittest.main()\n'
)


class Doctor(unittest.TestCase):
    def setUp(self):
        not_a_mac(self)
        self.tmp, self.root = repo_with_origin()
        sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        bins = fake_bin(self.tmp, 'gh', GH)
        fake_bin(self.tmp, 'codex', 'echo ok')
        fake_bin(self.tmp, 'claude', 'echo ok')
        p = mock.patch.dict(
            os.environ,
            {
                'PATH': bins + ':/usr/bin:/bin',
                'FACTORY_BUILDER_TOKEN': 'b1',
                'FACTORY_REVIEWER_TOKEN': 'r1',
                'FACTORY_REVIEWER2_TOKEN': 'x',
                'GH_TOKEN': '',  # gh's own sign-in, as on a computer signed in as the runner
            },
        )
        p.start()
        self.addCleanup(p.stop)

    def test_each_token_must_log_in_as_its_account(self):
        no_fetch(self)
        lines = []
        bad = setup.doctor(
            dict(CFG, mode='practice', chat_family='claude'), out=lines.append, root=self.root
        )  # a practice project: its
        self.assertEqual(bad, 1, lines)  # approvals may be of practice strength; reviewer2's token is someone else's
        self.assertTrue(any('reviewer2 account' in ln and 'not bot-review2' in ln for ln in lines))
        self.assertFalse(any('command line tool is signed in as' in ln for ln in lines))  # gh is the runner's
        self.assertTrue(any('ok      builder acts as bot-build' in ln for ln in lines))

    def test_doctor_says_which_rule_gives_a_risky_card_its_two_looks(self):
        import copy

        cfg = copy.deepcopy(CFG)
        self.assertIn('two reviewer accounts', setup.risky_review_rule(cfg))
        cfg['accounts']['reviewer2'] = ''
        cfg['models']['primary']['family'], cfg['models']['secondary']['family'] = 'gpt', 'claude'
        self.assertIn('two different model families', setup.risky_review_rule(cfg))
        cfg['models']['secondary']['family'] = 'gpt'
        self.assertTrue(setup.risky_review_rule(cfg).startswith('NOTE    risky cards are refused'))
        lines = []
        setup.doctor(CFG, out=lines.append)
        self.assertTrue(any('risky cards' in ln for ln in lines))

    def test_doctor_warns_that_hidden_checks_are_only_hidden_when_the_machine_runs_the_checks(self):
        import copy

        cfg = copy.deepcopy(CFG)
        self.assertEqual(setup.hidden_checks_warnings(cfg), [])
        cfg['hidden_checks_dir'] = '/srv/hidden'
        self.assertIn(
            'hidden checks are only hidden when the checks run on the machine', setup.hidden_checks_warnings(cfg)[0]
        )
        cfg['checks_on'] = 'machine'
        self.assertEqual(setup.hidden_checks_warnings(cfg), [])
        cfg['checks_on'] = 'runner'
        lines = []
        setup.doctor(cfg, out=lines.append)
        self.assertTrue(any('hidden checks are only hidden' in ln for ln in lines))

    def test_gh_wrapper_uses_the_role_token_and_reads_a_list_by_pages(self):
        self.assertEqual(GitHub('acme/widgets', 'FACTORY_REVIEWER_TOKEN').login(), 'bot-review')
        self.assertEqual([i['number'] for i in GitHub('acme/widgets').issues('factory')], [1])
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': ''}):
            with self.assertRaises(FactoryError):
                GitHub('acme/widgets', 'FACTORY_BUILDER_TOKEN').login()


def task_repo(accept='true', change=None, test_cmd=''):
    """A project whose main holds its rules (`test_cmd`), task 1's manifest (spec landed) and a branch task/1 with
    `change` (path: text). The gate reads its rules from main, as the merge job does."""
    tmp, root = repo_with_origin()
    m = {'id': '1', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': accept}
    rules = json.dumps({'test_cmd': test_cmd})
    files = {
        'docs/tasks/1/task.json': json.dumps(m),
        'docs/tasks/1/contract.md': '# 1\n',
        '.factory/config.json': rules,
    }
    commit(root, files, 'spec\n\nTask: 1.s')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    sh('git', '-C', str(root), 'checkout', '-q', '-b', 'task/1')
    head = commit(root, change or {'src/notes.txt': 'ok\n'}, 'work')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'task/1')
    return tmp, root, head


def commit(root, files, msg):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', msg)
    return sh('git', '-C', str(root), 'rev-parse', 'HEAD')


def build(head):
    return {'pr': {'head': head}, 'active': {'head': head}, 'number': 1, 'task': '1', 'spec_landed': True}


class Gates(unittest.TestCase):
    def test_scan_and_test_statuses_posted_once_on_the_head(self):
        tmp, root, head = task_repo(accept='test -f src/notes.txt')
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            self.assertTrue(gates.run_gates(gh, CFG, root, build(head)))
            self.assertFalse(gates.run_gates(gh, CFG, root, build(head)))
        self.assertEqual(
            {s['context']: s['state'] for s in gh.statuses(head)},
            {'factory/scan': 'success', 'factory/test': 'success'},
        )

    def test_a_builder_cannot_skip_the_tests_by_posting_the_status_itself(self):
        tmp, root, head = task_repo(test_cmd='test ! -f src/notes.txt')  # main passes; the tests fail on this head
        gh, cfg = FakeGitHub(), CFG
        for ctx in ('factory/test', 'factory/scan'):
            gh.post_status(head, ctx, 'success', 'forged', creator='bot-build')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            self.assertTrue(gates.run_gates(gh, cfg, root, build(head)))
        mine = {s['context']: s['state'] for s in gh.statuses(head) if s['creator']['login'] == gh.login()}
        self.assertEqual(mine['factory/test'], 'failure')
        self.assertEqual(flow.checks_state([], gh.statuses(head), [], gh.login(), (), flow.gate_names(cfg)), 'fail')

    def test_the_test_gate_grades_as_the_merge_job_does(self):
        discover = 'for f in $(find tests -name "test_*.py"); do python3 "$f" || exit 1; done'
        tmp, root, head = task_repo(accept='python3 tests/acceptance/1/test_a.py', test_cmd=discover)
        # the acceptance test lands with the spec; main moves on after the branch left it
        sh('git', '-C', str(root), 'checkout', '-q', 'main')
        commit(root, {'tests/acceptance/1/test_a.py': TEST_NEEDING_SRC_ONE}, 'acceptance\n\nTask: 1.0')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(root), 'checkout', '-q', 'task/1')
        cfg = dict(CFG, test_cmd='false')  # the runner's local value is ignored: rules come from main
        ok, desc = gates.test_head(root, cfg, head, '1')
        self.assertEqual((ok, desc), (False, 'accept of task 1 failed'))  # test_cmd ran without the acceptance test
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            gates.run_gates(gh, cfg, root, build(head))
        self.assertEqual({s['context']: s['state'] for s in gh.statuses(head)}['factory/test'], 'failure')
        done = commit(root, {'src/one': ''}, 'done')
        ok, desc = gates.test_head(root, cfg, done, '1')
        self.assertTrue(ok, desc)  # graded on main (which has the newer test) with the head merged in
        self.assertEqual(desc[:15], 'passed on main ')
        self.assertEqual(
            gates.test_head(root, cfg, commit(root, {'app.py': 'y = 2\n'}, 'outside'), '1')[1][:13], 'out of scope:'
        )
        job = dict(cfg, merge_mode='job')
        self.assertEqual(gates.test_head(root, job, head, '1'), (True, 'graded by the merge job: see factory/grader'))

    def test_a_landed_tasks_accept_and_a_conflict_fail_the_gate(self):
        tmp, root, head = task_repo(change={'src/x': 'branch\n'})
        sh('git', '-C', str(root), 'checkout', '-q', 'main')
        m2 = {'id': '2', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'test ! -f src/bad'}
        commit(root, {'docs/tasks/2/task.json': json.dumps(m2), 'docs/tasks/2/contract.md': '# 2\n'}, 's\n\nTask: 2.s')
        commit(root, {'src/two': ''}, 'two\n\nTask: 2')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(root), 'checkout', '-q', 'task/1')
        self.assertTrue(gates.test_head(root, CFG, head, '1')[0])
        breaks = commit(root, {'src/bad': ''}, 'breaks task 2')
        self.assertEqual(gates.test_head(root, CFG, breaks, '1'), (False, 'accept of landed task 2 failed'))
        sh('git', '-C', str(root), 'checkout', '-q', 'main')
        commit(root, {'src/x': 'main\n'}, 'conflicting')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        ok, desc = gates.test_head(root, CFG, head, '1')
        self.assertEqual((ok, desc[:19]), (False, 'conflict with main '))

    def test_a_spec_pr_is_graded_as_a_spec(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'checkout', '-q', '-b', 'task/1.s')
        m = {
            'id': '1',
            'kind': 'behaviour',
            'paths': ['src/**'],
            'accept': 'python3 -m unittest tests/acceptance/1/test_a.py',
        }
        head = commit(root, {'docs/tasks/1/task.json': json.dumps(m), 'docs/tasks/1/contract.md': '# 1\n'}, 'spec')
        self.assertEqual(gates.test_head(root, CFG, head, '1.s'), (False, 'spec task 1.s adds no acceptance test'))
        head = commit(
            root,
            {
                'tests/acceptance/1/test_a.py': 'import unittest\n\n\nclass T(unittest.TestCase):\n'
                '    def test_x(self):\n        self.assertTrue(False)\n'
            },
            'failing test',
        )
        self.assertEqual(gates.test_head(root, CFG, head, '1.s')[0], True)

    def test_leak_in_the_change_fails_the_scan_gate(self):
        tmp, root, head = task_repo(change={'src/x.txt': 'see /' + 'Users/somebody/file\n'})
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            gates.run_gates(gh, CFG, root, build(head))
        self.assertEqual({s['context']: s['state'] for s in gh.statuses(head)}['factory/scan'], 'failure')


class Agents(unittest.TestCase):
    def test_worktree_on_the_card_branch_and_role_token(self):
        tmp, root = repo_with_origin()
        path = agents.worktree(root, CFG, 'task/7')
        self.assertEqual(sh('git', '-C', str(path), 'branch', '--show-current'), 'task/7')
        self.assertEqual(agents.worktree(root, CFG, 'task/7'), path)  # reused
        with mock.patch.dict(os.environ, {'FACTORY_REVIEWER_TOKEN': 'r-tok'}):
            env = agents.role_env(CFG, 'reviewer')
        self.assertEqual(env['GH_TOKEN'], 'r-tok')

    def test_a_reviewer_gets_a_clean_detached_worktree_at_the_pr_head_not_the_live_checkout(self):
        tmp, root = repo_with_origin()
        (root / 'wip.txt').write_text('a person is editing here\n')  # the live checkout, mid-edit
        other = tmp / 'builder'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(other))
        (other / 'app.py').write_text('x = 2\n')
        sh('git', '-C', str(other), 'commit', '-q', '-am', 'build')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:refs/pull/12/head')  # only GitHub's PR ref has it
        head = sh('git', '-C', str(other), 'rev-parse', 'HEAD')
        path = agents.review_worktree(root, CFG, 12, head)
        self.assertNotEqual(path, root)
        self.assertEqual(sh('git', '-C', str(path), 'rev-parse', 'HEAD'), head)
        self.assertEqual(sh('git', '-C', str(path), 'branch', '--show-current'), '')  # detached: nothing to push
        self.assertEqual((path / 'app.py').read_text(), 'x = 2\n')
        self.assertFalse((path / 'wip.txt').exists())
        # what the last review left behind is gone when the next head is reviewed in the same place
        (path / 'app.py').write_text('edited by a reviewer\n')
        (path / 'scratch.log').write_text('x\n')
        (other / 'app.py').write_text('x = 3\n')
        sh('git', '-C', str(other), 'commit', '-q', '-am', 'fix')
        sh('git', '-C', str(other), 'push', '-q', '-f', 'origin', 'HEAD:refs/pull/12/head')
        head2 = sh('git', '-C', str(other), 'rev-parse', 'HEAD')
        self.assertEqual(agents.review_worktree(root, CFG, 12, head2), path)
        self.assertEqual(sh('git', '-C', str(path), 'rev-parse', 'HEAD'), head2)
        self.assertEqual((path / 'app.py').read_text(), 'x = 3\n')
        self.assertFalse((path / 'scratch.log').exists())
        # the live checkout is untouched
        self.assertEqual(sh('git', '-C', str(root), 'branch', '--show-current'), 'main')
        self.assertEqual((root / 'app.py').read_text(), 'x = 1\n')
        self.assertTrue((root / 'wip.txt').exists())

    def test_launch_sends_the_prompt_on_stdin_to_the_side_command(self):
        tmp, root = repo_with_origin()
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary']['command'] = ['sh', '-c', 'cat > got.txt']
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            ok, log = agents.launch(cfg, 'builder', 'hello', root, tmp / 'logs')
        self.assertTrue(ok)
        self.assertEqual((root / 'got.txt').read_text(), 'hello')
        self.assertIn('exit 0', log.read_text())

    def test_a_child_never_waits_on_stdin(self):
        from sfk.common import run

        r = run(['sh', '-c', 'cat; echo done'], timeout=5)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'done'))

    def test_prompts_name_the_account_and_the_finishing_command(self):
        issue = {'number': 3, 'title': 't', 'body': '## Goal\ng\n<!-- hidden -->'}
        p = agents.prompt('reviewer', CFG, issue, {'pr': {'number': 9, 'head': 'abc'}})
        self.assertIn('acting on GitHub as bot-review', p)
        self.assertIn('gh api repos/acme/widgets/pulls/9/reviews -f commit_id=abc -f event=APPROVE', p)
        self.assertNotIn('hidden', p)

    def test_the_builder_runs_the_checks_before_pushing(self):
        cfg = dict(copy.deepcopy(CFG), test_cmd='make check')
        p = agents.prompt('builder', cfg, {'number': 3, 'title': 't'}, {})
        self.assertIn('`accept` command', p)
        self.assertIn('`make check`', p)
        self.assertIn('before you commit and push', p)
        self.assertIn('Keep that body', p)  # the pull request body stays exactly the given lines

    def test_the_spec_writer_runs_the_new_tests_before_pushing(self):
        p = agents.prompt('spec_writer', CFG, {'number': 3, 'title': 't'}, {})
        self.assertIn('run each new acceptance test', p)
        self.assertIn('load error does not count', p)


class Lessons(unittest.TestCase):
    """The project's .factory/lessons.md, read from main, one section per role."""

    ISSUE = {'number': 3, 'title': 't', 'body': 'b'}
    FILE = '## Spec\nSPEC-LESSON\n## Build\nBUILD-LESSON\n## Review\nREVIEW-LESSON\n'

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.f = {'pr': {'number': 9, 'head': 'abc'}}

    def land(self, text):
        d = self.root / '.factory'
        d.mkdir(exist_ok=True)
        (d / 'lessons.md').write_text(text)
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'lessons')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')

    def prompt(self, role):
        lessons = agents.lessons(self.root, CFG, role)
        return agents.prompt(role, CFG, self.ISSUE, self.f, lessons=lessons)

    def test_each_role_gets_only_its_section(self):
        self.land(self.FILE)
        want = {
            'spec_writer': 'SPEC',
            'builder': 'BUILD',
            'reviewer': 'REVIEW',
            'reviewer2': 'REVIEW',
            'spec_reviewer': 'REVIEW',
            'spec_reviewer2': 'REVIEW',
        }
        for role, kind in want.items():
            p = self.prompt(role)
            self.assertIn('Lessons from this project (read from main)', p, role)
            for other in ('SPEC', 'BUILD', 'REVIEW'):
                self.assertEqual(other + '-LESSON' in p, other == kind, (role, other))

    def test_the_lessons_come_before_the_fixed_rules(self):
        self.land(self.FILE)
        p = self.prompt('builder')
        self.assertLess(p.index('BUILD-LESSON'), p.index('Never merge.'))

    def test_no_file_changes_nothing_else(self):
        self.assertEqual(agents.lessons(self.root, CFG, 'builder'), '')
        self.assertEqual(self.prompt('builder'), agents.prompt('builder', CFG, self.ISSUE, self.f))
        self.assertNotIn('Lessons from this project', self.prompt('builder'))

    def test_a_missing_section_is_empty(self):
        self.land('## Spec\nonly this\n')
        self.assertEqual(agents.lessons(self.root, CFG, 'builder'), '')

    def test_a_file_changed_only_in_the_working_tree_is_not_read(self):
        self.land(self.FILE)
        (self.root / '.factory' / 'lessons.md').write_text('## Build\nSNEAKY\n')
        self.assertIn('BUILD-LESSON', agents.lessons(self.root, CFG, 'builder'))
        self.assertNotIn('SNEAKY', agents.lessons(self.root, CFG, 'builder'))
        sh('git', '-C', str(self.root), 'add', '-A')  # a local commit that was never pushed is not main either
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'sneaky')
        self.assertIn('BUILD-LESSON', agents.lessons(self.root, CFG, 'builder'))
        self.assertNotIn('SNEAKY', agents.lessons(self.root, CFG, 'builder'))

    def test_a_heading_inside_a_code_fence_is_not_a_section(self):
        self.land('## Spec\nUse fences like:\n```\n## Build\nexample\n```\nSPEC-TAIL\n## Build\nBUILD-REAL\n')
        spec = agents.lessons(self.root, CFG, 'spec_writer')
        self.assertIn('SPEC-TAIL', spec)
        self.assertEqual(spec.count('```'), 2)
        self.assertEqual(agents.lessons(self.root, CFG, 'builder'), 'BUILD-REAL')

    def test_a_long_section_is_cut_and_the_prompt_says_so(self):
        self.land('## Build\n' + ''.join('line %d\n' % i for i in range(150)))
        p = self.prompt('builder')
        self.assertIn('line 99', p)
        self.assertNotIn('line 100', p)
        self.assertIn('cut at 100 lines', p)


if __name__ == '__main__':
    unittest.main()


class Refusals(unittest.TestCase):
    """Bad config, a missing kit file and bad JSON end in one refusal line, never a traceback."""

    def run_cli(self, root):
        import io
        from contextlib import redirect_stderr, redirect_stdout

        import factory

        err, out = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stderr(err), redirect_stdout(out):
            code = factory.main(['doctor'])
        return code, err.getvalue() or out.getvalue()  # a refusal on stderr, or doctor's one problem line

    def write(self, root, text):
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text(text)

    def test_bad_json_and_wrong_shapes_refuse_in_one_line(self):
        tmp, root = repo_with_origin()
        for text in ('{not json', '[1, 2]', '{"models": "gpt"}', '{"accounts": []}'):
            self.write(root, text)
            code, err = self.run_cli(root)
            err = '\n'.join(x for x in err.splitlines() if not x.startswith('info    kit:'))  # which kit this is
            self.assertEqual(code, 1, text)
            self.assertTrue(err.startswith(('refused: ', 'PROBLEM ')), (text, err))
            self.assertEqual(len(err.strip().splitlines()), 1, (text, err))
            self.assertNotIn('Traceback', err)

    def test_bad_family_and_model_shapes_are_problems_not_crashes(self):
        cfg = copy.deepcopy(CFG)
        cfg['models']['primary'] = 'gpt'
        cfg['accounts']['reviewer'] = 7
        lines = []
        with mock.patch('shutil.which', return_value='/bin/gh'):
            with mock.patch.object(GitHub, 'login', return_value=CFG['accounts']['builder']):
                n = setup.doctor(cfg, out=lines.append)
        self.assertGreater(n, 0)
        self.assertTrue(any('GitHub login strings' in ln for ln in lines), lines)
        cfg = copy.deepcopy(CFG)
        cfg['models']['primary'] = 'gpt'
        from sfk.common import config_problems

        self.assertIn('models.primary must be an object with family and command', config_problems(cfg))
        cfg['models']['primary'] = {'family': 'claude', 'command': ['x']}
        cfg['profile'] = 'cross-family'
        self.assertTrue(any('different family' in p for p in config_problems(cfg)))

    def test_a_runtime_that_cannot_launch_is_a_doctor_problem(self):
        for model, msg in (
            ({'runtime': 'nope'}, 'unknown runtime'),
            ({'prompt': 'arg'}, '{prompt}'),
        ):
            cfg = copy.deepcopy(CFG)
            cfg['models']['primary'].update(model)
            clean = copy.deepcopy(CFG)
            lines, base = [], []
            with mock.patch('shutil.which', return_value='/bin/x'):
                with mock.patch.object(GitHub, 'login', return_value=CFG['accounts']['builder']):
                    with (
                        mock.patch.object(setup, 'merge_checks', return_value=[]),
                        mock.patch.object(setup, 'ignored_status_creators', return_value=[]),
                        mock.patch.object(setup, 'signed_in', return_value=True),
                    ):
                        n = setup.doctor(cfg, out=lines.append)
                        n0 = setup.doctor(clean, out=base.append)
            self.assertEqual(n, n0 + 1, lines)
            self.assertTrue(
                any(ln.startswith('PROBLEM The primary model tool cannot be started') and msg in ln for ln in lines),
                lines,
            )

    def test_missing_kit_template_refuses(self):
        tmp, root = repo_with_origin()
        with mock.patch.object(setup, 'KIT', tmp / 'no-kit'):
            with self.assertRaises(FactoryError) as e:
                setup.plan_init(root)
        self.assertIn('reinstall the kit', str(e.exception))

    # one real file for each line of the ignore list, written by hand here so a line dropped from the list fails
    HELD = (
        '.factory/work/x', '.factory/runs/x', '.factory/slots/x', '.factory/records/x', '.factory/relay/x',
        '.factory/boxes/x', '.factory/halt', '.factory/merge-halt', '.factory/a.lock', '.factory/runner-id',
        '.claude/skills/factory-flow-x/SKILL.md', '.factory/local-leak-terms.txt', '.factory/kit',
        '.factory/factory.db-wal',
        '.factory/approvals/x', '.factory/applied/x',
        '.factory/scan-state.json', '.factory/page.json', '.factory/planted.json', '.factory/side_waits.json',
        '.factory/state/map/c/x', 'src/__pycache__/x', 'm.pyc',
    )  # fmt: skip

    def test_init_keeps_every_machine_file_out_of_git_add_all(self):
        tmp, root = repo_with_origin()
        setup.init(root, apply=True, out=lambda *_: None)
        for f in self.HELD:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text('x\n')
        sh('git', '-C', str(root), 'add', '-A')
        staged = sh('git', '-C', str(root), 'diff', '--cached', '--name-only').split()
        self.assertFalse([f for f in staged if f in self.HELD], staged)

    def test_the_held_files_are_one_for_each_line_of_the_list(self):
        tmp, root = repo_with_origin()
        for line in plan.IGNORE:
            (root / '.gitignore').write_text(line + '\n')  # this line alone must ignore one of the held files
            got = subprocess.run(
                ['git', '-C', str(root), 'check-ignore', '--no-index', *self.HELD], stdout=subprocess.PIPE
            ).stdout
            self.assertTrue(got.strip(), line)


class CommitIdentity(unittest.TestCase):
    """An agent's commits carry its role's account, never the machine's git identity."""

    def test_commits_are_made_as_the_role_account(self):
        tmp, root = repo_with_origin()
        path = agents.worktree(root, CFG, 'task/8')
        (path / 'c.py').write_text('z = 3\n')
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            env = agents.role_env(CFG, 'builder')
        import subprocess

        for args in (['add', 'c.py'], ['commit', '-q', '-m', 'work']):
            subprocess.run(['git', '-C', str(path)] + args, env=env, check=True, capture_output=True)
        who = subprocess.run(
            ['git', '-C', str(path), 'log', '-1', '--format=%an <%ae>|%cn <%ce>'], capture_output=True, text=True
        ).stdout.strip()
        mine = 'bot-build <bot-build@users.noreply.github.com>'
        self.assertEqual(who, mine + '|' + mine)

    def test_a_configured_commit_email_wins(self):
        cfg = copy.deepcopy(CFG)
        cfg['commit_emails'] = {'reviewer': '42+bot-review@users.noreply.github.com'}
        with mock.patch.dict(os.environ, {'FACTORY_REVIEWER_TOKEN': 'r'}):
            env = agents.role_env(cfg, 'reviewer')
        self.assertEqual(env['GIT_AUTHOR_EMAIL'], '42+bot-review@users.noreply.github.com')
        self.assertEqual(env['GIT_COMMITTER_NAME'], 'bot-review')


class PushGuard(unittest.TestCase):
    """An agent's git refuses to push the deploy branch or anything outside task/<id>."""

    def test_agent_push_to_main_refused_card_branch_allowed(self):
        tmp, root = repo_with_origin()
        path = agents.worktree(root, CFG, 'task/7')
        (path / 'b.py').write_text('y = 2\n')
        sh('git', '-C', str(path), 'add', '-A')
        sh('git', '-C', str(path), 'commit', '-q', '-m', 'work')
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            env = agents.role_env(CFG, 'builder')
        env.update(GIT_CONFIG_VALUE_0='')  # no gh credential helper against a local origin

        def push(ref):
            import subprocess

            return subprocess.run(
                ['git', '-C', str(path), 'push', '-q', 'origin', ref], env=env, capture_output=True, text=True
            )

        bad = push('HEAD:main')
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn('never push to main', bad.stderr)
        self.assertNotEqual(push('HEAD:release').returncode, 0)
        self.assertNotEqual(push('HEAD:factory/7').returncode, 0)  # the old scheme is refused too
        self.assertEqual(push('HEAD:task/7').returncode, 0, push('HEAD:task/7').stderr)
        self.assertEqual(push('HEAD:task/7.s').returncode, 0, push('HEAD:task/7.s').stderr)
        self.assertEqual(
            sh('git', '-C', str(root), 'ls-remote', 'origin', 'refs/heads/main').split()[0],
            sh('git', '-C', str(root), 'rev-parse', 'main'),
        )


class Environments(unittest.TestCase):
    """Agents and PR code see an allowlisted environment, never another role's token."""

    SECRETS = {
        'FACTORY_BUILDER_TOKEN': 'b-tok',
        'FACTORY_REVIEWER_TOKEN': 'r-tok',
        'FACTORY_REVIEWER2_TOKEN': 'r2-tok',
        'GITHUB_TOKEN': 'runner-tok',
        'GH_TOKEN': 'runner-gh',
        'ANTHROPIC_API_KEY': 'model-key',
        'AWS_SECRET_ACCESS_KEY': 'aws',
    }

    def test_builder_holds_only_its_own_token(self):
        with mock.patch.dict(os.environ, self.SECRETS):
            env = agents.role_env(CFG, 'builder')
        self.assertEqual(env['GH_TOKEN'], 'b-tok')
        for k in ('FACTORY_BUILDER_TOKEN', 'FACTORY_REVIEWER_TOKEN', 'FACTORY_REVIEWER2_TOKEN', 'GITHUB_TOKEN'):
            self.assertNotIn(k, env)
        self.assertNotIn('AWS_SECRET_ACCESS_KEY', env)
        self.assertNotIn('r-tok', env.values())
        self.assertNotIn('ANTHROPIC_API_KEY', env)  # no API key by default: the model CLI uses its own login
        self.assertIn('PATH', env)

    def test_a_token_name_in_agent_env_is_ignored(self):
        cfg = copy.deepcopy(CFG)
        cfg['agent_env'] = ['FACTORY_REVIEWER_TOKEN', 'GITHUB_TOKEN']
        with mock.patch.dict(os.environ, self.SECRETS):
            env = agents.role_env(cfg, 'builder')
        self.assertNotIn('FACTORY_REVIEWER_TOKEN', env)
        self.assertNotIn('GITHUB_TOKEN', env)

    def test_pr_code_under_test_sees_no_token_or_model_key(self):
        tmp, root, head = task_repo(test_cmd='env > "$HOME/seen.env"; true')
        cfg = CFG
        home = tmp / 'home'
        home.mkdir()
        with mock.patch.dict(os.environ, dict(self.SECRETS, HOME=str(home))):
            ok, _ = gates.test_head(root, cfg, head, '1')
        self.assertTrue(ok)
        seen = (home / 'seen.env').read_text()
        for v in self.SECRETS.values():
            self.assertNotIn('=' + v + '\n', seen)
