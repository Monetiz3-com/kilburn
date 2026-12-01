"""G1: a new project starts green, and set-up proves the gate (it passes on main, it fails on a planted fault)."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_setup import build, task_repo
from test_wizard import ANSWERS, quiet

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import flow, gates

SCAN_OFF = {'FACTORY_SCAN_NO_LOCAL': '1'}


def write(root, files):
    for name, text in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


GHS = (FakeGitHub(), FakeGitHub())  # set-up's two GitHub handles: nothing here reaches the network


class RunnerModeRedMain(unittest.TestCase):
    """In runner mode main is tested alone, once per main version; a red main is never a card's failed attempt."""

    def statuses(self, gh, head):
        mine = [s for s in gh.statuses(head) if s['creator']['login'] == gh.login()]  # newest first
        return {s['context']: s for s in reversed(mine)}

    def test_a_red_main_is_not_run_and_not_a_failure(self):
        tmp, root, head = task_repo(test_cmd='false')  # main alone fails its tests
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF):
            gates.run_gates(gh, CFG, root, build(head))
        test = self.statuses(gh, head)['factory/test']
        self.assertEqual(test['state'], 'pending')
        self.assertTrue(test['description'].startswith('not run: main red'), test['description'])
        state = flow.checks_state([], gh.statuses(head), [], gh.login(), (), flow.gate_names(CFG))
        self.assertEqual(state, 'pending')  # waiting for checks: no attempt is used

    def test_a_server_that_does_not_start_in_the_runners_gate_is_not_run_said_once_and_no_attempt(self):
        tmp, root, head = task_repo(test_cmd='true')
        git_main = ['git', '-C', str(root), 'checkout', '-q', 'main']
        subprocess.run(git_main, check=True)
        rules = json.dumps({'test_cmd': 'true', 'gate_servers': ['db']})
        recipe = json.dumps({'start': 'echo no port >&2; exit 3', 'ready': 'false', 'limit_seconds': 5})
        write(root, {'.factory/config.json': rules, '.factory/packs/team/servers/db.json': recipe})
        for cmd in (['add', '-A'], ['commit', '-q', '-m', 'servers']):
            subprocess.run(['git', '-C', str(root)] + cmd, check=True)
        subprocess.run(['git', '-C', str(root), 'push', '-q', 'origin', 'main'], check=True)
        gh = FakeGitHub()
        cfg = dict(CFG, merge_mode='person')
        with mock.patch.dict(os.environ, dict(SCAN_OFF, FACTORY_GRADE_WRAPPER='["env"]')):
            self.assertTrue(gates.run_gates(gh, cfg, root, build(head)))
            self.assertFalse(gates.run_gates(gh, cfg, root, build(head)))  # said once, not again
        test = self.statuses(gh, head)['factory/test']
        self.assertEqual(test['state'], 'pending')  # not a failure: the runner reads a failing gate as an attempt
        self.assertTrue(test['description'].startswith('not run: the test servers did not start'), test['description'])
        self.assertIn('no port', test['description'])
        state = flow.checks_state([], gh.statuses(head), [], gh.login(), (), flow.gate_names(cfg))
        self.assertEqual(state, 'pending')  # waiting: no attempt is used

    def test_a_real_project_runs_no_change_code_in_the_runners_gate_without_a_container_wrapper(self):
        tmp, root, head = task_repo(test_cmd='true')
        marker = Path(tmp) / 'ran'
        cfg = dict(CFG, mode='real', merge_mode='person', test_cmd='touch %s' % marker)
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF, clear=False):
            os.environ.pop('FACTORY_GRADE_WRAPPER', None)
            gates.run_gates(gh, cfg, root, build(head))
        test = self.statuses(gh, head)['factory/test']
        self.assertEqual(test['state'], 'pending')
        self.assertIn('no container wrapper', test['description'])
        self.assertFalse(marker.exists())  # nothing of the change ran as the runner's user

    def test_in_job_mode_the_runner_runs_nothing_of_the_change_so_no_wrapper_is_needed_there(self):
        tmp, root, head = task_repo(test_cmd='true')
        marker = Path(tmp) / 'ran'
        cfg = dict(CFG, mode='real', merge_mode='job', test_cmd='touch %s' % marker)
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF, clear=False):
            os.environ.pop('FACTORY_GRADE_WRAPPER', None)
            gates.run_gates(gh, cfg, root, build(head))
        self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'success')  # "graded by the merge job"
        self.assertFalse(marker.exists())

    def test_the_page_and_doctor_say_what_is_wrong_when_a_real_project_has_no_wrapper(self):
        import test_adopt
        from onboarding import setup

        from sfk import page

        case = test_adopt.Machine('test_a_main_that_is_truly_red_still_holds_an_observed_change')
        case.setUp()
        p = case.Project({'mode': 'real', 'test_cmd': 'true', 'page_issue': 7}, files=case.FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        os.environ.pop('FACTORY_GRADE_WRAPPER', None)
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        said = [x for x in data['first'] if 'container wrapper' in x]
        self.assertEqual(len(said), 1, data['first'])
        self.assertIn('FACTORY_GRADE_WRAPPER', said[0])
        lines = []
        self.assertEqual(setup.mode_lines(dict(p.cfg(), sandbox={'runtime': 'docker', 'image': 'x'}), lines.append), 1)
        self.assertTrue(any('container wrapper' in x for x in lines), lines)
        os.environ['FACTORY_GRADE_WRAPPER'] = '["env"]'  # the nearest ordinary case: it is set
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if 'container wrapper' in x], [])

    def test_with_a_wrapper_or_in_a_practice_project_the_same_gate_runs_the_tests(self):
        for extra, env in (({'mode': 'real'}, {'FACTORY_GRADE_WRAPPER': '["env"]'}), ({}, {})):
            tmp, root, head = task_repo(test_cmd='true')
            cfg = dict(CFG, merge_mode='person', **extra)
            gh = FakeGitHub()
            with mock.patch.dict(os.environ, dict(SCAN_OFF, **env), clear=False):
                if not env:
                    os.environ.pop('FACTORY_GRADE_WRAPPER', None)
                gates.run_gates(gh, cfg, root, build(head))
            self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'success', extra)

    def test_a_test_command_written_as_a_list_runs_in_the_runners_gate(self):
        # one way to run a project's command at every entry, a list included
        from test_release import script

        tmp, root, head = task_repo(test_cmd='true')
        cfg = dict(CFG, merge_mode='pr', test_cmd=[script('test "$1" = "a b"'), 'a b'])
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF, clear=False):
            os.environ.pop('FACTORY_GRADE_WRAPPER', None)
            gates.run_gates(gh, cfg, root, build(head))
        self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'success')

    def test_main_is_tested_once_more_later_and_never_a_third_time(self):
        tmp, root, head = task_repo(test_cmd='false')
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF):
            for _ in range(4):
                gates.run_gates(gh, CFG, root, build(head))
        main = sh_rev(root, 'origin/main')
        runs = [s for s in gh.statuses(main) if s['context'] == 'factory/main' and s['state'] == 'failure']
        self.assertEqual(len(runs), 2)

    def test_when_main_is_green_a_failing_head_still_fails(self):
        # the head adds src/notes.txt; the tests fail only when that file exists
        tmp, root, head = task_repo(test_cmd='test ! -f src/notes.txt')
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF):
            gates.run_gates(gh, CFG, root, build(head))
        self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'failure')

    def test_a_pending_not_run_is_checked_again_when_main_turns_green(self):
        tmp, root, head = task_repo(test_cmd='false')
        gh = FakeGitHub()
        with mock.patch.dict(os.environ, SCAN_OFF):
            gates.run_gates(gh, CFG, root, build(head))
            self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'pending')
            # main is fixed: the rules on main now run a test that passes
            from test_setup import commit

            from helpers import sh

            sh('git', '-C', str(root), 'checkout', '-q', 'main')
            rules = json.loads((root / '.factory' / 'config.json').read_text())
            rules['test_cmd'] = 'true'
            commit(root, {'.factory/config.json': json.dumps(rules)}, 'fix main')
            sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
            sh('git', '-C', str(root), 'checkout', '-q', 'task/1')
            gates.run_gates(gh, CFG, root, build(head))
        self.assertEqual(self.statuses(gh, head)['factory/test']['state'], 'success')


def sh_rev(root, ref):
    from helpers import sh

    return sh('git', '-C', str(root), 'rev-parse', ref)


NEVER_USES_THE_CODE = (
    'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(True)\n'
)


class ProveTheGate(unittest.TestCase):
    def project(self, files, test_cmd):
        d = Path(tempfile.mkdtemp())
        write(d, files)
        return d, dict(CFG, test_cmd=test_cmd, test_timeout_minutes=2)

    def test_a_gate_that_passes_and_catches_a_planted_fault_is_proved(self):
        d, cfg = self.project(PY_PROJECT, 'python3 -m unittest discover -s tests')
        self.assertEqual(gates.prove_gate(d, cfg), [])

    def test_a_test_command_that_passes_on_a_planted_fault_is_refused_in_plain_words(self):
        d, cfg = self.project(PY_PROJECT, 'true')
        problems = gates.prove_gate(d, cfg)
        self.assertEqual(len(problems), 1)
        self.assertIn('on purpose', problems[0])
        self.assertIn('different test command', problems[0])

    def test_tests_that_never_use_the_code_are_refused(self):
        files = dict(
            PY_PROJECT,
            **{'tests/test_greet.py': NEVER_USES_THE_CODE},
        )
        d, cfg = self.project(files, 'python3 -m unittest discover -s tests')
        self.assertIn('on purpose', gates.prove_gate(d, cfg)[0])

    def test_a_test_command_that_fails_on_the_project_as_it_is_is_refused(self):
        d, cfg = self.project(PY_PROJECT, 'false')
        problems = gates.prove_gate(d, cfg)
        self.assertEqual(len(problems), 1)
        self.assertIn('fail on your project as it is', problems[0])

    def test_no_test_command_is_refused(self):
        d, cfg = self.project(PY_PROJECT, '')
        self.assertIn('no test command', gates.prove_gate(d, cfg)[0])

    def test_no_source_file_to_break_is_refused(self):
        d, cfg = self.project({'notes.txt': 'x\n'}, 'true')
        self.assertIn('could not find a source file', gates.prove_gate(d, cfg)[0])

    def test_a_project_whose_tests_need_installed_dependencies_is_proved(self):
        files = dict(PY_PROJECT)
        d, cfg = self.project(files, 'node_modules/.bin/runner')
        runner = d / 'node_modules' / '.bin' / 'runner'
        runner.parent.mkdir(parents=True)
        runner.write_text('#!/bin/sh\nexec python3 -m unittest discover -s tests\n')
        runner.chmod(0o755)
        (d / 'node_modules' / 'pkg.py').write_text('x = 1\n')  # a dependency's own source is never broken
        self.assertEqual(gates.prove_gate(d, cfg), [])
        self.assertEqual((d / 'node_modules' / 'pkg.py').read_text(), 'x = 1\n')

    def test_the_proof_leaves_the_project_as_it_was(self):
        d, cfg = self.project(PY_PROJECT, 'python3 -m unittest discover -s tests')
        before = {
            str(p.relative_to(d)): p.read_text() for p in d.rglob('*') if p.is_file() and '__pycache__' not in str(p)
        }
        gates.prove_gate(d, cfg)
        after = {
            str(p.relative_to(d)): p.read_text() for p in d.rglob('*') if p.is_file() and '__pycache__' not in str(p)
        }
        self.assertEqual(before, after)


PY_PROJECT = {
    'src/greet.py': 'def hello():\n    return "hello"\n',
    'tests/test_greet.py': 'import sys\nimport unittest\nfrom pathlib import Path\n\n'
    'sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))\nimport greet\n\n\n'
    'class T(unittest.TestCase):\n    def test_hello(self):\n        self.assertEqual(greet.hello(), "hello")\n',
}


class WhatTheOwnerReadsWhenTheTestsAreRed(unittest.TestCase):
    """Set-up says which program is missing and shows the last lines the failing tests printed."""

    def refused(self, test_cmd):
        tmp, root = repo_with_origin()
        lines = []
        rc = wizard.run(root, out=lines.append, answers=dict(ANSWERS, test_cmd=test_cmd, publish='n'), env={})
        self.assertNotEqual(rc, 0)
        return '\n'.join(lines)

    def test_tests_that_fail_show_what_they_printed(self):
        from test_release import script

        # a script file: its output is not the text of the command set-up echoes back to the owner
        text = self.refused(script('printf "Cannot find module left-%s" pad >&2; exit 1'))
        problem = [x for x in text.splitlines() if x.startswith('PROBLEM')]
        self.assertTrue(any('Cannot find module left-pad' in x for x in problem), text)

    def test_a_missing_program_is_named_and_not_the_command_that_runs_it(self):
        text = self.refused('npm-not-installed-here --run turbo-not-installed-here')
        self.assertIn('the command was not found (npm-not-installed-here)', text)
        text = self.refused('echo start; turbo-not-installed-here test')
        self.assertIn('the command was not found (turbo-not-installed-here)', text)
        self.assertNotIn('(echo start', text)


class Starter(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        for cmd in (['rm', '-q', 'app.py'], ['commit', '-q', '-m', 'a repository with no code yet']):
            subprocess.run(['git', *cmd], cwd=self.root, check=True, capture_output=True)  # new means no code here

    def answers(self, **kw):
        return dict(ANSWERS, **dict(dict(project='new', test_cmd='-'), **kw))

    def test_a_new_python_project_gets_a_starter_that_passes_its_own_gate(self):
        with mock.patch.object(gates, 'prove_gate', wraps=gates.prove_gate) as proof:
            self.assertEqual(
                wizard.run(self.root, out=quiet, answers=self.answers(language='python'), env={}, gh=GHS), 0
            )
        self.assertEqual(proof.call_count, 1)
        cfg = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(cfg['test_cmd'], 'python3 -m unittest discover -s tests')
        self.assertTrue((self.root / 'src' / 'app.py').exists())
        self.assertTrue((self.root / 'tests' / 'test_app.py').exists())
        cfg = dict(CFG, test_cmd=cfg['test_cmd'], test_timeout_minutes=2)
        self.assertEqual(gates.prove_gate(self.root, cfg), [])

    def test_a_new_typescript_project_gets_its_own_starter_and_command(self):
        wizard.run(
            self.root, out=quiet, answers=self.answers(language='typescript'), env={}, prove=lambda *a: [], gh=GHS
        )
        cfg = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(cfg['test_cmd'], 'npm test')
        self.assertTrue((self.root / 'package.json').exists())
        self.assertTrue((self.root / 'src' / 'app.ts').exists())

    def test_the_starter_never_overwrites_a_file_of_the_project(self):
        write(self.root, {'src/app.py': 'MINE = 1\n'})
        wizard.run(self.root, out=quiet, answers=self.answers(language='python'), env={}, prove=lambda *a: [], gh=GHS)
        self.assertEqual((self.root / 'src' / 'app.py').read_text(), 'MINE = 1\n')

    def test_an_existing_project_gets_no_starter(self):
        wizard.run(self.root, out=quiet, answers=dict(ANSWERS, project='existing'), env={}, prove=lambda *a: [], gh=GHS)
        self.assertFalse((self.root / 'src' / 'app.py').exists())

    def test_a_test_command_that_cannot_catch_a_fault_stops_set_up_and_says_which(self):
        lines = []
        left = wizard.run(
            self.root, out=lines.append, answers=self.answers(language='python', test_cmd='true'), env={}, gh=GHS
        )
        self.assertEqual(left, 1)
        text = '\n'.join(lines)
        self.assertIn('on purpose', text)
        self.assertNotIn('Run doctor', text)


if __name__ == '__main__':
    unittest.main()


class MainFailingFromTheRightAccount(unittest.TestCase):
    def test_a_failing_status_from_anyone_else_is_not_the_page_note(self):
        gh = FakeGitHub()
        sha = 'c' * 40
        gh.post_status(sha, 'factory/main', 'failure', 'main red', creator='intruder')
        self.assertEqual(gates.main_failing_since(gh, dict(CFG, accounts=dict(CFG['accounts'], merger='')), sha), '')
        gh.post_status(sha, 'factory/main', 'failure', 'main red')  # the runner's own
        self.assertNotEqual(gates.main_failing_since(gh, CFG, sha), '')
        gh2 = FakeGitHub()
        gh2.post_status(sha, 'factory/main', 'failure', 'main red', creator=CFG['accounts']['merger'])  # the machine's
        self.assertNotEqual(gates.main_failing_since(gh2, CFG, sha), '')


class MainFailingOnThePage(unittest.TestCase):
    def test_a_main_that_stays_red_is_the_first_roadblock_on_the_page(self):
        import copy

        from test_page import PAGE, commit

        tmp, root, head = task_repo(test_cmd='false')
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE, 'test_cmd': 'false'}), 1_700_000_000)
        gh = FakeGitHub()
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        cfg = copy.deepcopy(CFG)
        with mock.patch.dict(os.environ, SCAN_OFF):
            gates.run_gates(gh, cfg, root, build(head))
        from sfk import page

        body, data = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        first = (
            body.split('## Look at this first')[1].strip().splitlines()
        )  # the page's first items, in the ruled order
        self.assertRegex(first[0], r'^- Main is failing its own tests, and has been since ')
        self.assertIn('main_failing_since', data)
