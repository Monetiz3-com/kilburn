"""Runtime adapter conformance. Every runtime the runner can start passes the same suite: the prompt arrives
intact, the agent runs in its worktree with exactly the environment it is given, the heartbeat tells running from
ended, stop ends the agent and its children, a timeout is 124, a missing command is 127, and the exit code is the
only verdict. A third runtime, a scripted agent declared in config alone, passes with no change to the core."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from fake import CFG
from sfk import adapters, agents
from sfk.common import FactoryError

AGENT = str(Path(__file__).resolve().parent / 'scripted_agent.py')


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie child of ours counts as ended
    try:
        return os.waitpid(pid, os.WNOHANG) == (0, 0)
    except ChildProcessError:
        return True


class Conformance:
    """Mixed into one TestCase per runtime; `model()` gives that runtime's `models.<side>` entry."""

    def model(self):
        raise NotImplementedError

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.bin = self.tmp / 'bin'
        self.bin.mkdir()
        for name in ('claude', 'codex'):  # stand-ins for the real CLIs: the same scripted agent behind each name
            p = self.bin / name
            p.write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, AGENT))
            p.chmod(0o755)
        self.cwd = self.tmp / 'work'
        self.cwd.mkdir()
        self.env = {'PATH': '%s%s%s' % (self.bin, os.pathsep, os.environ.get('PATH', '')), 'ONLY_THIS': 'yes'}
        self.rt = adapters.for_model(self.model())

    def go(self, prompt, timeout=20):
        return self.rt.run(prompt, self.cwd, self.env, {}, timeout=timeout)

    def test_the_prompt_arrives_intact_in_the_worktree(self):
        prompt = 'write got.txt\nline two with "quotes", $HOME and unicode é\n'
        r = self.go(prompt)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.cwd / 'got.txt').read_text(encoding='utf-8'), prompt)

    def test_exactly_the_given_environment(self):
        with mock.patch.dict(os.environ, {'FACTORY_MERGE_TOKEN': 'secret', 'GH_TOKEN': 'secret', 'SENTINEL_X': '1'}):
            with mock.patch('subprocess.Popen', wraps=subprocess.Popen) as popen:
                self.assertEqual(self.go('env env.json').returncode, 0)
        self.assertEqual(popen.call_args.kwargs['env'], self.env)  # the adapter hands over exactly this mapping
        seen = json.loads((self.cwd / 'env.json').read_text())
        # what the agent sees is that mapping plus only what a shell or the OS adds by itself
        added = set(seen) - set(self.env) - {'PWD', 'OLDPWD', 'SHLVL', '_', '__CF_USER_TEXT_ENCODING', 'LC_CTYPE'}
        self.assertEqual(added, set())
        self.assertEqual(seen['ONLY_THIS'], 'yes')

    def test_output_and_exit_code_are_returned(self):
        r = self.go('print hello\nbytes\nexit 3')
        self.assertEqual(r.returncode, 3)
        self.assertIn('hello', r.stdout)
        self.assertIn('ok', r.stdout)  # undecodable bytes are replaced, never a crash

    @slow
    def test_heartbeat_and_stop_end_the_agent_and_its_children(self):
        h = self.rt.start('child child.pid\nsleep 60', self.cwd, self.env, {})
        while not (self.cwd / 'child.pid').read_text().strip() if (self.cwd / 'child.pid').exists() else True:
            self.assertIsNone(h.proc.poll(), 'the agent ended before its child wrote its number')
            time.sleep(0.05)
        child = int((self.cwd / 'child.pid').read_text())
        self.rt.stop(h, grace=2)
        self.assertIsNotNone(h.proc.poll())
        r = self.rt.wait(h, timeout=5)
        self.assertNotEqual(r.returncode, 0)
        deadline = time.monotonic() + 120  # only so that a child that never ends cannot hang the run
        while _alive(child) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse(_alive(child), 'a child of the agent outlived stop')

    def wait_pid(self, name):
        while not (
            (self.cwd / name).exists() and (self.cwd / name).read_text().strip()
        ):  # what the agent writes, when it does
            time.sleep(0.05)
        return int((self.cwd / name).read_text())

    def gone(self, pid):
        deadline = time.monotonic() + 120  # only so that a process that never ends cannot hang the run
        while _alive(pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        return not _alive(pid)

    @slow
    def test_stop_kills_a_child_that_ignores_sigterm(self):
        h = self.rt.start('stubborn kid.pid\nsleep 60', self.cwd, self.env, {})
        kid = self.wait_pid('kid.pid')
        time.sleep(0.4)
        self.rt.stop(h, grace=0.5)
        self.rt.wait(h, timeout=5)
        self.assertTrue(self.gone(kid), 'a SIGTERM-ignoring child outlived stop')

    @slow
    def test_children_left_by_an_agent_that_exited_are_ended(self):
        r = self.go('stubborn kid.pid\nexit 0')
        self.assertEqual(r.returncode, 0)
        self.assertTrue(self.gone(int((self.cwd / 'kid.pid').read_text())), 'a stray child outlived the turn')

    def test_a_timeout_stops_the_agent_and_is_124(self):
        t = time.monotonic()
        r = self.go('sleep 60', timeout=1)
        self.assertEqual(r.returncode, 124)
        self.assertIn('timed out', r.stderr)
        self.assertLess(time.monotonic() - t, 15)  # a wide bound: the timeout is 1 s, a stop that did not work waits 60

    def test_a_missing_command_is_127(self):
        model = dict(self.model(), command=['no-such-agent-cli'] + list(self.model().get('command') or [])[1:])
        if model.get('prompt') == 'arg' and '{prompt}' not in model['command']:
            model['command'].append('{prompt}')
        rt = adapters.for_model(dict(model, runtime=self.rt.name))
        r = rt.run('print x', self.cwd, self.env, {}, timeout=5)
        self.assertEqual(r.returncode, 127)

    def test_the_prompt_file_does_not_outlive_the_run(self):
        """Looked for in a temporary folder of this test alone: the fast set's worker processes share one scratch
        folder, so another process's live agent would otherwise show up as ours."""
        own = Path(tempfile.mkdtemp())
        with mock.patch.object(tempfile, 'tempdir', str(own)):
            self.go('print x')
        self.assertEqual(sorted(p.name for p in own.iterdir()), [])

    def test_an_agent_refused_because_the_runner_is_stopping_leaves_no_files(self):
        own = Path(tempfile.mkdtemp())
        with mock.patch.object(tempfile, 'tempdir', str(own)), adapters.guard(lambda line: None):
            adapters._STOPPING.set()
            with self.assertRaises(FactoryError):
                self.rt.start('print x', self.cwd, self.env, {})
        self.assertEqual(sorted(p.name for p in own.iterdir()), [])


class ClaudeCode(Conformance, unittest.TestCase):
    def model(self):
        return {'family': 'claude', 'command': ['claude', '-p', '--output-format', 'json']}

    def test_named_by_its_binary_and_takes_the_hook(self):
        self.assertEqual(self.rt.name, 'claude-code')
        self.assertTrue(self.rt.pretool_hook)


class Codex(Conformance, unittest.TestCase):
    def model(self):
        return {'family': 'gpt', 'command': ['codex', 'exec', '-']}

    def test_named_by_its_binary_and_no_kit_hook(self):
        self.assertEqual(self.rt.name, 'codex')
        self.assertFalse(self.rt.pretool_hook)


class ScriptedThirdRuntime(Conformance, unittest.TestCase):
    """A third runtime declared in config alone: a scripted agent that reads its prompt from a file."""

    def model(self):
        return {
            'family': 'scripted',
            'runtime': 'command',
            'command': [sys.executable, AGENT, '--prompt-file', '{prompt_file}'],
            'prompt': 'file',
        }


class PromptAsArgument(Conformance, unittest.TestCase):
    def model(self):
        return {
            'family': 'scripted',
            'runtime': 'other',
            'command': [sys.executable, AGENT, '--prompt', '{prompt}'],
            'prompt': 'arg',
        }


class PluginRuntime(Conformance, unittest.TestCase):
    """A runtime registered from outside the core, as a project or plugin would."""

    def model(self):
        class Plugin(adapters.Adapter):
            name = 'test-plugin'
            default_command = [sys.executable, AGENT]

        adapters.register(Plugin)
        self.addCleanup(adapters.RUNTIMES.pop, 'test-plugin', None)
        return {'family': 'plugin', 'runtime': 'test-plugin'}


class Selection(unittest.TestCase):
    def test_names(self):
        self.assertEqual(adapters.runtime_name({'command': ['/usr/local/bin/claude', '-p']}), 'claude-code')
        self.assertEqual(adapters.runtime_name({'command': ['codex', 'exec', '-']}), 'codex')
        self.assertEqual(adapters.runtime_name({'command': ['aider']}), 'command')
        self.assertEqual(adapters.runtime_name({'runtime': 'other', 'command': ['x']}), 'command')

    def test_refusals_are_one_line(self):
        for model, msg in (
            ({'runtime': 'nope', 'command': ['x']}, 'unknown runtime'),
            ({'runtime': 'command'}, 'non-empty list'),
            ({'command': ['x'], 'prompt': 'carrier pigeon'}, 'prompt must be one of'),
            ({'command': ['x'], 'prompt': 'arg'}, '{prompt}'),
            ({'command': ['x'], 'prompt': 'file'}, '{prompt_file}'),
        ):
            with self.assertRaisesRegex(FactoryError, msg):
                adapters.for_model(model)
        with self.assertRaises(FactoryError):
            adapters.register(object)
        with self.assertRaisesRegex(FactoryError, 'must be an object'):
            adapters.for_model('claude')

    def test_the_runner_launches_a_scripted_runtime_from_config_alone(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        cfg = json.loads(json.dumps(CFG))
        cfg['models']['secondary'] = {
            'family': 'scripted',
            'runtime': 'command',
            'command': [sys.executable, AGENT, '--prompt-file', '{prompt_file}'],
            'prompt': 'file',
        }
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            ok, log = agents.launch(cfg, 'builder', 'write got.txt\nexit 0', tmp, tmp / 'logs')
        self.assertTrue(ok)
        self.assertEqual((tmp / 'got.txt').read_text(), 'write got.txt\nexit 0')
        self.assertIn('exit 0', log.read_text())


class PrePushHook(unittest.TestCase):
    """Under every runtime: the role environment points git at the kit's pre-push hook (advisory; branch
    protection is the authority, docs/CODEX.md)."""

    def test_pushes_to_main_or_outside_task_are_refused(self):
        from helpers import repo_with_origin, sh

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            env = agents.role_env(CFG, 'builder')
        env.pop('GIT_CONFIG_KEY_0')  # keep the hook, drop the gh credential helper (a local remote needs none)
        env.update(GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='user.name', GIT_CONFIG_VALUE_0='t')

        (root / 'b.py').write_text('y = 2\n')
        sh('git', '-C', str(root), 'add', 'b.py')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'work')  # something new to push, so the hook runs

        def push(ref):
            return subprocess.run(
                ['git', 'push', 'origin', 'HEAD:' + ref], cwd=str(root), env=env, capture_output=True, text=True
            )

        self.assertNotEqual(push('main').returncode, 0)
        self.assertIn('never push to main', push('main').stderr)
        self.assertNotEqual(push('feature/x').returncode, 0)
        self.assertEqual(push('task/7').returncode, 0)

    def test_a_push_to_another_tasks_branch_is_refused_when_the_agents_own_is_known(self):
        from helpers import repo_with_origin, sh

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            env = agents.role_env(CFG, 'builder')
        env.pop('GIT_CONFIG_KEY_0')
        env.update(GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='user.name', GIT_CONFIG_VALUE_0='t', FACTORY_BRANCH='task/7')
        (root / 'b.py').write_text('y = 2\n')
        sh('git', '-C', str(root), 'add', 'b.py')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'work')

        def push(*args):
            return subprocess.run(
                ['git', 'push', 'origin', *args], cwd=str(root), env=env, capture_output=True, text=True
            )

        for spec in ('HEAD:task/9', 'HEAD:task/7.s', 'HEAD:refs/heads/task/9'):
            with self.subTest(spec):
                got = push(spec)
                self.assertNotEqual(got.returncode, 0)
                self.assertIn('you push only your own branch task/7', got.stderr)
        sh('git', '-C', str(root), 'checkout', '-q', '-b', 'task/9')  # the branch checked out is another task's
        got = subprocess.run(
            ['git', 'push', 'origin', 'task/9'], cwd=str(root), env=env, capture_output=True, text=True
        )
        self.assertNotEqual(got.returncode, 0)  # a bare push of it is judged by its destination as well
        self.assertEqual(push('HEAD:task/7').returncode, 0)  # the agent's own branch still works
        env.pop('FACTORY_BRANCH')
        self.assertEqual(push('HEAD:task/9').returncode, 0)  # its own not known: any task branch, as before


if __name__ == '__main__':
    unittest.main()


class WaitLeavesNothingBehind(unittest.TestCase):
    def test_when_wait_returns_its_files_are_gone_every_time_and_under_load(self):
        """The files of a run (prompt, output, errors) are gone when `wait` returns, 200 runs in a row, with every core
        busy (burners are processes of their own: they must not starve the runs by holding this one's lock)."""
        own, work = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        rt = adapters.for_model({'command': ['sh', '-c', 'cat > /dev/null'], 'prompt': 'stdin'})
        burners = [subprocess.Popen(['sh', '-c', 'while :; do :; done']) for _ in range(max(2, os.cpu_count() or 2))]
        self.addCleanup(lambda: [(b.kill(), b.wait()) for b in burners])
        with mock.patch.object(tempfile, 'tempdir', str(own)):
            for i in range(200):
                h = rt.start('print x', work, {'PATH': os.environ['PATH']}, {})
                self.assertEqual(len(list(own.iterdir())), 3, 'run %d' % i)  # its prompt, its output, its errors
                rt.wait(h, timeout=30)
                self.assertEqual(sorted(p.name for p in own.iterdir()), [], 'run %d' % i)
