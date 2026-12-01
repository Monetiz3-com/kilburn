"""W14 AD19 and AD20: a refused set-up leaves nothing behind, and a passphrase is never taken for a secret's name."""

import json
import subprocess
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import REAL_CLEAN

from onboarding import wizard
from test_wizard import NINE, NineQuestions

from fake import CFG, FakeGitHub
from repo_helpers import repo_with_origin
from sfk.common import FactoryError


def tree(root):
    return sorted(
        str(p.relative_to(root))
        for p in root.rglob('*')
        if p.is_file() and '.git' not in p.relative_to(root).parts and 'handover' not in p.parts  # the kit's own note
    )


class SetUpThatIsRefusedLeavesNothing(unittest.TestCase):
    setUp = NineQuestions.setUp

    def go(self, prove, **answers):
        lines = []
        code = wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, project='new', checks_on='computer', **answers),
            env={},
            prove=prove,
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return code, '\n'.join(lines)

    def test_a_test_command_the_gate_proof_refuses_leaves_no_file_and_the_retry_is_not_refused(self):
        before = tree(self.root)
        code, said = self.go(lambda *a: ['your tests fail on your project as it is'])
        self.assertNotEqual(code, 0)
        self.assertEqual(tree(self.root), before)
        self.assertIn('Nothing in your project was kept', said)
        code, _ = self.go(lambda *a: [])
        self.assertEqual(code, 0)
        self.assertIn('.factory/config.json', tree(self.root))

    def test_the_project_is_clean_for_git_after_a_refusal(self):
        self.go(lambda *a: ['no'])
        status = subprocess.run(
            ['git', 'status', '--porcelain'], cwd=str(self.root), capture_output=True, text=True
        ).stdout
        self.assertEqual(status.strip(), '')


class ASecretsNameIsNotAPassphrase(unittest.TestCase):
    def test_only_capitals_digits_and_underscores_are_a_name(self):
        for bad in ('correct horse battery staple', 'correct-horse-battery', 'hunter2', 'my.secret/path', 'aws_key'):
            with self.assertRaises(ValueError, msg=bad):
                wizard.parse_services('db|data|production|%s' % bad)
        self.assertEqual(wizard.parse_services('db|data|production|DB_PROD_URL2')[0]['secret'], 'DB_PROD_URL2')

    def test_set_up_refuses_it_with_the_sentence_that_asks_for_the_name(self):
        s = NineQuestions('run_')
        s.setUp()
        self.addCleanup(s.doCleanups)
        with self.assertRaises(FactoryError) as e:
            wizard.run(
                s.root,
                out=lambda *_: None,
                answers=dict(NINE, project='new', services='db|data|production|correct-horse-battery'),
                env={},
                prove=lambda *a: [],
                gh=(FakeGitHub(), FakeGitHub()),
            )
        self.assertIn('NAME', str(e.exception))
        self.assertFalse((s.root / '.factory' / 'config.json').exists())


class AGateThatIsRedSaysWhy(unittest.TestCase):
    """AD21: too slow, services not started and a command that does not exist are not all 'your tests fail'."""

    def proof(self, cmd, minutes=30):
        from sfk import gates

        tmp, root = repo_with_origin()
        (root / 'src').mkdir()
        (root / 'src' / 'app.py').write_text('X = 1\n')
        cfg = dict(CFG, test_cmd=cmd, test_timeout_minutes=minutes)
        return gates.prove_gate(root, cfg, lambda *_: None)

    def test_a_command_that_does_not_exist_is_said_to_be_missing(self):
        said = ' '.join(self.proof('no-such-test-runner-anywhere'))
        self.assertIn('not found', said)
        self.assertNotIn('fail on your project', said)

    def test_tests_that_never_finish_are_said_to_be_too_slow_with_the_limit_and_the_time(self):
        said = ' '.join(self.proof('sleep 5', minutes=0.02))
        self.assertIn('longer than the time limit', said)
        self.assertIn('0.02 minutes', said)
        self.assertIn('seconds', said)

    def test_services_that_refuse_the_connection_are_said_not_to_have_started(self):
        said = ' '.join(self.proof("echo 'Error: connect ECONNREFUSED 127.0.0.1:5432' >&2; exit 1"))
        self.assertIn('servers did not start', said)

    def test_tests_that_just_fail_still_say_so(self):
        self.assertIn('Your tests fail on your project as it is', ' '.join(self.proof('exit 1')))


class SetUpLeavesTheWorkingCopyAsItWas(unittest.TestCase):
    """AD3: what the settings pull request brings is not left in the owner's working copy (a pull would be refused)."""

    setUp = NineQuestions.setUp

    def test_after_the_pull_request_is_opened_nothing_it_brings_is_left_here(self):
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        (self.root / 'CLAUDE.md').write_text('# Mine\n')
        before = tree(self.root)
        lines = []
        with mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN):
            wizard.run(
                self.root,
                out=lines.append,
                answers=dict(NINE, project='new', checks_on='computer', publish='y'),
                env={},
                prove=lambda *a: [],
                gh=(runner, builder),
            )
        self.assertEqual(tree(self.root), before)
        self.assertEqual((self.root / 'CLAUDE.md').read_text(), '# Mine\n')
        self.assertTrue(builder.created_prs)  # and the pull request does carry them
        self.assertIn('working copy is as it was', '\n'.join(lines))

    def test_without_a_pull_request_the_files_stay(self):
        with mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN):
            wizard.run(
                self.root,
                out=lambda *_: None,
                answers=dict(NINE, project='new', checks_on='computer', publish='n'),
                env={},
                prove=lambda *a: [],
                gh=(FakeGitHub(), FakeGitHub()),
            )
        self.assertIn('.factory/config.json', tree(self.root))


class TestsThatNeedServices(unittest.TestCase):
    """AD21: when the project's files show its tests need services, set-up asks how to start and stop them, and the
    gate proof and adopt start them."""

    setUp = NineQuestions.setUp

    def go(self, **answers):
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, project='new', checks_on='computer', publish='n', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def test_a_compose_file_makes_set_up_ask_in_words_and_write_the_answers(self):
        (self.root / 'docker-compose.yml').write_text('services: {}\n')
        cfg = self.go(
            gate_server_start='make up',
            gate_server_ready='make ready',
            gate_server_stop='make down',
            test_timeout_minutes='45',
        )
        self.assertEqual(
            cfg['gate_servers'], ['tests']
        )  # the commands are a recipe of the project's pack, not settings
        recipe = json.loads((self.root / '.factory' / 'packs' / 'project' / 'servers' / 'tests.json').read_text())
        self.assertEqual((recipe['start'], recipe['ready'], recipe['stop']), ('make up', 'make ready', 'make down'))
        self.assertEqual(cfg['test_timeout_minutes'], 45)

    def test_a_project_without_servers_is_not_asked(self):
        self.assertNotIn('gate_servers', self.go())

    def test_the_gate_proof_starts_the_servers_before_the_tests_and_stops_them_after(self):
        from sfk import gates

        tmp, root = repo_with_origin()
        (root / 'src').mkdir()
        (root / 'src' / 'app.py').write_text('X = 1\n')
        log = root.parent / ('log-%s' % root.name)
        recipe = {
            'start': 'echo up > %s; exec sleep 300' % log,
            'ready': 'test -s %s' % log,
            'stop': 'echo down >> %s' % log,
        }
        pack = root / '.factory' / 'packs' / 'project' / 'servers'
        pack.mkdir(parents=True)
        (pack / 'tests.json').write_text(json.dumps(recipe))
        cfg = dict(
            CFG,
            test_cmd='test -f %s && echo ran >> %s' % (log, log),  # passes only when the servers were started
            gate_servers=['tests'],
        )
        gates.prove_gate(root, cfg, lambda *_: None)
        self.assertEqual(log.read_text().split(), ['up', 'ran', 'ran', 'down'])

    def test_servers_that_do_not_start_are_said_in_words_and_stopped(self):
        from sfk import gates

        tmp, root = repo_with_origin()
        (root / 'src').mkdir()
        (root / 'src' / 'app.py').write_text('X = 1\n')
        stopped = root.parent / ('stopped-%s' % root.name)
        recipe = {'start': 'exit 3', 'ready': 'false', 'stop': 'touch %s' % stopped}
        pack = root / '.factory' / 'packs' / 'project' / 'servers'
        pack.mkdir(parents=True)
        (pack / 'tests.json').write_text(json.dumps(recipe))
        said = gates.prove_gate(root, dict(CFG, test_cmd='true', gate_servers=['tests']), lambda *_: None)
        self.assertIn('did not start', ' '.join(said))
        self.assertTrue(stopped.exists())


class DoctorListsOnlyWhatTheOwnerCanDoNow(unittest.TestCase):
    """AD24: the doctor at the end of a correct set-up does not list the steps it has just printed as problems."""

    setUp = NineQuestions.setUp

    def after_set_up(self):
        lines = []
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        code = wizard.run(
            self.root,
            out=lines.append,
            answers=dict(NINE, project='new', checks_on='computer', publish='y', doctor='y'),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        return code, lines

    def test_a_token_not_stored_yet_is_a_later_step_not_a_problem_and_the_count_leaves_it_out(self):
        _code, lines = self.after_set_up()
        later = [x for x in lines if x.startswith('to do   ')]
        self.assertTrue(any('token for the builder' in x for x in later), later)
        self.assertFalse([x for x in lines if x.startswith('PROBLEM The token')])
        self.assertFalse([x for x in later if '[' in x], later)  # a plain line, no label in brackets

    def test_the_same_lines_are_problems_in_a_later_run(self):
        from onboarding import setup

        cfg = dict(CFG, accounts=dict(CFG['accounts']))
        said = []
        with mock.patch.dict('os.environ', {}, clear=False):
            setup.doctor(cfg, said.append, root=self.root)
        self.assertTrue([x for x in said if x.startswith('PROBLEM The token')], said)

    def test_a_missing_model_tool_is_one_problem_and_its_jobs_are_notes(self):
        from onboarding import setup

        cfg = dict(CFG)
        cfg['models'] = {
            'primary': {'family': 'gpt', 'command': ['no-such-tool-xyz']},
            'secondary': CFG['models']['secondary'],
        }
        said = []
        self.assertEqual(setup.job_lines(cfg, said.append), 0)
        self.assertFalse([x for x in said if x.startswith('PROBLEM')], said)
        self.assertTrue([x for x in said if 'waits for its model tool' in x], said)


class SetUpWritesTheFirstPage(unittest.TestCase):
    setUp = NineQuestions.setUp

    def test_the_page_issue_holds_what_is_done_and_the_steps_left_in_order(self):
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        wizard.run(
            self.root,
            out=lambda *_: None,
            answers=dict(NINE, project='new', checks_on='computer', publish='y'),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        body = runner.issues_[runner.page_number]['body']
        self.assertNotEqual(body, 'The factory writes this page. Please do not edit it.')
        self.assertIn('## Done', body)
        self.assertIn('## Steps left, in order', body)
        self.assertIn('1. ', body)
        self.assertIn('settings pull request', body)


if __name__ == '__main__':
    unittest.main()
