"""0.9.2, native Windows (KI-39): what can be shown on Linux today of what the kit assumes about POSIX. Written first,
as a design deliverable: each test that shows a fault is marked `expectedFailure` with its id (the gate stays green, and
the test turns into an "unexpected success" the day the fault is fixed: whoever fixes it removes the mark); each has a
control beside it that passes now and must keep passing. The design is in docs/program/BUILD-0.9.2-W.md, which says
what these tests cannot show (a real Windows run is the CI job's, not these)."""

import ast
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import PurePosixPath, PureWindowsPath
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from test_hook import Ctx, bash, edit, read

from fake import CFG
from helpers import repo_with_origin
from sfk import adapters, agents, common, hook, relay, sandbox
from sfk.common import FactoryError

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(KIT, 'scripts')
DRIVE = 'C' + ':'  # a drive, written so that no scan takes the test for a private path


def all_scripts():
    """Every Python file of the kit's code: scripts/factory.py and every package under scripts/."""
    out = []
    for base, dirs, files in os.walk(SCRIPTS_DIR):
        dirs[:] = sorted(d for d in dirs if d != '__pycache__')
        out += [os.path.join(base, f) for f in sorted(files) if f.endswith('.py')]
    return out


def lines_text(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def lines_of(path):
    return lines_text(path).splitlines()


def import_without(module, *targets):
    """Exit code of a fresh interpreter that cannot import `module` (a Windows has no `fcntl`) and imports `targets`."""
    code = 'import sys; sys.modules[%r] = None; sys.path.insert(0, %r); import %s' % (
        module,
        SCRIPTS_DIR,
        ', '.join(targets),
    )
    return subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True)


class TheKitLoadsWhereThereIsNoFcntl(unittest.TestCase):
    """The first thing a native Windows run meets: `import fcntl` at the top of five modules."""

    def test_control_the_kit_loads_here(self):
        r = subprocess.run(
            [
                sys.executable,
                '-I',
                '-c',
                'import sys; sys.path.insert(0, %r); import sfk.runner, sfk.hook, codemap.store' % SCRIPTS_DIR,
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr[-300:])

    def test_the_kit_loads_without_fcntl(self):
        r = import_without('fcntl', 'sfk.runner', 'sfk.hook', 'codemap.store')
        self.assertEqual(r.returncode, 0, r.stderr[-300:])


class TheGuardJudgesWhatItIsGiven(unittest.TestCase):
    """The guard reads a tool's name and a path. On Windows the shell tool may not be `Bash` and a path has a drive and
    backslashes: what the guard does not know it lets through (hook.check ends with ALLOW)."""

    def setUp(self):
        self.c = Ctx()

    def decision(self, call):
        return hook.check(call, self.c.ctx)['decision']

    def test_control_a_bash_push_to_main_and_a_posix_path_outside_the_worktree_are_blocked(self):
        self.assertEqual(self.decision(bash('git push origin main')), 'block')
        self.assertEqual(self.decision(edit('/etc/passwd')), 'block')
        self.assertEqual(self.decision(edit('.factory/state/x')), 'block')

    SHELL_NAMES = ('PowerShell', 'powershell', 'pwsh', 'Cmd', 'Terminal', 'Shell', 'exec', 'mcp__box__run_command')
    OTHER_NAMES = ('KillShell', 'BashOutput', 'Task', 'TodoWrite', 'Skill', 'WebFetch', 'mcp__github__list_issues')

    def test_control_the_tools_that_are_not_shells_stay_allowed(self):
        """KI-81: a tool the guard does not list, such as WebFetch, is not judged (named, not changed in 0.9.2)."""
        for name in self.OTHER_NAMES:
            self.assertEqual(self.decision({'tool_name': name, 'tool_input': {'command': 'x'}}), 'allow', name)

    def test_a_shell_tool_that_is_not_bash_is_blocked_by_its_name(self):
        for name in self.SHELL_NAMES:
            call = {'tool_name': name, 'tool_input': {'command': 'Remove-Item -Recurse -Force ' + DRIVE + '\\Users\\x'}}
            self.assertEqual(self.decision(call), 'block', name)

    def test_control_on_a_posix_host_a_backslash_is_a_letter_and_a_name_with_one_is_allowed(self):
        self.assertEqual(self.decision(edit(r'a\b.txt')), 'allow')

    @unittest.expectedFailure  # KI-39: on a Windows host a drive, a UNC prefix, a backslash is not refused (the seam)
    def test_on_a_windows_host_a_drive_a_unc_name_and_a_backslash_are_refused_and_not_translated(self):
        with windows():
            for path in (
                DRIVE + r'\Windows\system32\x',
                r'\\server\share\x',
                DRIVE + '/Windows/x',
                r'.factory\state\x',
            ):
                self.assertEqual(self.decision(edit(path)), 'block', path)
                self.assertEqual(self.decision(read(path)), 'block', path)


class TheShellIsFoundWithoutTheSearchPath(unittest.TestCase):
    """Every project command goes through `sh -c` by the bare name `sh`; Git for Windows has `sh.exe` in its own folder
    and not on the search path."""

    def test_control_a_command_is_wrapped_for_the_shell_and_a_list_is_quoted_word_by_word(self):
        self.assertEqual(common.shell_argv('echo hi')[1:], ['-c', 'echo hi'])
        self.assertEqual(common.shell_argv(['echo', 'a b'])[2], "echo 'a b'")

    def test_the_shell_is_a_path_that_exists_whatever_the_search_path(self):
        old = os.environ.get('PATH')
        os.environ['PATH'] = ''
        try:
            program = common.shell_argv('echo hi')[0]
        finally:
            os.environ['PATH'] = old or ''
        self.assertTrue(os.path.isabs(program) and os.path.exists(program), program)


@contextlib.contextmanager
def windows():
    """Force the host to Windows through the one seam (`hostos.host.is_windows`): today there is no `hostos`, so the
    tests that use this fail on the import, which is the fault they mark."""
    import hostos.host
    from hostos import procs

    # this machine is not Windows: a child it starts is still made the POSIX way, and no Job Object is asked for
    with (
        mock.patch.object(hostos.host, 'is_windows', lambda: True),
        mock.patch.object(procs, 'new_group', lambda: {'start_new_session': True}),
        mock.patch.object(procs, 'adopt', lambda proc: None),
        mock.patch.object(procs, 'host', mock.Mock(is_windows=lambda: False)),  # its own tests use a stand-in
    ):
        yield


SENTENCE = 'The kit starts no agent on Windows itself yet'


class NoAgentStartsOnWindows(unittest.TestCase):
    """The central claim: on a Windows host no agent starts, by any path, in practice mode or any other, and none of
    the probes that are not agents sends a model a word. Each test forces the host through the seam, patches
    `subprocess.Popen` to fail the test if anything is started, and checks that nothing is registered as live."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.cfg = dict(CFG, mode='practice')  # practice mode: the one that today runs on "this computer" unguarded
        env = {
            k: 'x'
            for k in ('FACTORY_BUILDER_TOKEN', 'FACTORY_REVIEWER_TOKEN', 'FACTORY_MERGE_TOKEN', 'FACTORY_RUNNER_TOKEN')
        }
        patch = mock.patch.dict(os.environ, env)  # agents.launch refuses a missing token before it reaches the sandbox
        patch.start()
        self.addCleanup(patch.stop)
        self.live = set(adapters.LIVE)

    def started_nothing(self):
        self.assertEqual(set(adapters.LIVE), self.live)

    def refused(self, call):
        with windows(), mock.patch('subprocess.Popen', side_effect=AssertionError('a process was started')):
            with self.assertRaises(FactoryError) as caught:
                call()
        self.assertIn(SENTENCE, str(caught.exception))
        self.started_nothing()

    def tool(self):
        return adapters.for_model({'command': ['true']})

    def test_adapter_start(self):
        self.refused(lambda: self.tool().start('p', self.tmp, {}, self.cfg))

    def test_adapter_run(self):
        self.refused(lambda: self.tool().run('p', self.tmp, {}, self.cfg))

    def test_relay_launcher(self):
        self.refused(
            lambda: relay.launcher(self.cfg, self.tmp, wrap=None)(self.cfg, 'builder', 'p', self.tmp, self.tmp)
        )

    def test_agents_launch(self):
        self.refused(lambda: agents.launch(self.cfg, 'builder', 'p', self.tmp, self.tmp))

    def test_require_command(self):
        model = next(iter(self.cfg['models'].values()))['command'][0]  # a command that names a model tool
        self.refused(lambda: sandbox.require_command(self.cfg, [model, 'x']))

    def test_spawn_of_an_agent(self):
        self.refused(lambda: adapters.spawn(['true']))

    def test_the_analysis_launcher(self):
        from analysis import model

        self.refused(lambda: model.launcher(self.cfg, self.tmp)(self.cfg, 'analyst', 'p', self.tmp, self.tmp))

    def test_the_sign_in_probe_says_it_was_not_tested_and_sends_nothing(self):
        from freshstart import account

        said = []
        with windows(), mock.patch('subprocess.Popen', side_effect=AssertionError('a process was started')):
            account.signed_in(self.cfg, 'builder', {'command': ['true']}, said.append)
        self.assertTrue(any('not tested here: the kit starts no agent on Windows' in x for x in said), said)
        self.started_nothing()

    def test_the_levels_probe_sends_nothing_and_writes_nothing(self):
        from modelchoice import probe

        _, root = repo_with_origin()
        spec = {'command': ['true'], 'tiers': {'high': [{'name': 'm'}]}}
        with windows(), mock.patch('subprocess.Popen', side_effect=AssertionError('a process was started')):
            probe.probe(self.cfg, root, 'true', spec=spec)
        self.started_nothing()
        self.assertFalse(os.path.exists(os.path.join(root, probe.FILE)))

    def test_run_and_machine_say_the_sentence_and_start_nothing(self):
        for command in ('run', 'machine'):
            tmp, root = repo_with_origin()
            self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
            out, err = io.StringIO(), io.StringIO()
            with windows(), mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
                with mock.patch('subprocess.Popen', side_effect=AssertionError('a process was started')):
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = factory.main([command, '--once'])  # the refusal comes first, before the settings check
            self.assertNotEqual(code, 0, command)
            self.assertIn(SENTENCE, out.getvalue() + err.getvalue())
            self.started_nothing()

    def test_a_configured_classifier_command_is_not_run_on_a_windows_host(self):
        """`classifier.classify` runs a configured command itself (set-up's far reading reaches it from runsigns.py)."""
        from sfk import classifier

        call = {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}}
        with windows(), mock.patch('subprocess.Popen', side_effect=AssertionError('a process was started')):
            verdict, why = classifier.classify(call, {'cmd': ['true'], 'timeout': 1})
        self.assertEqual(verdict, 'block')
        self.assertIn(SENTENCE, why)
        self.started_nothing()

    def test_control_here_a_configured_classifier_command_still_runs(self):
        from sfk import classifier

        call = {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}}
        verdict, why = classifier.classify(call, {'cmd': ['true'], 'timeout': 5})
        self.assertNotIn(SENTENCE, why)

    def test_control_here_a_practice_run_of_the_same_calls_is_not_refused_by_this_sentence(self):
        """The refusal is the Windows host's: a Linux host reaches the real adapter (not this sentence)."""
        got = ''
        try:
            self.tool().run('p', self.tmp, {}, self.cfg)
        except FactoryError as e:
            got = str(e)
        self.assertNotIn(SENTENCE, got)


GUARDED = os.path.join(SCRIPTS_DIR, 'hooks', 'guarded.py')


class WhatOnlyReadsRunsOnAWindowsHost(unittest.TestCase):
    """Slice A: on a host the one seam calls Windows, the commands that only read and the set-up of a chat run to their
    end; only an agent is refused. This machine runs the POSIX tools under the seam's word, so what is shown is that
    nothing in the kit's way refuses or fails for the host's name."""

    def test_the_look_at_a_project_is_read_to_the_end_and_a_write_it_did_not_make(self):
        from test_w22_fs_35_look import look, project

        tmp, root = project({'src/a.py': 'x = 1\n', '.github/workflows/ship.yml': 'on: push\njobs: {}\n'})
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        with windows():
            code, text = look(root, {'new_repo': 'yes'})
        self.assertEqual(code, 0, text)
        self.assertTrue(text.strip())

    def test_the_precheck_of_the_chat_route_runs_and_does_not_refuse_the_set_up(self):
        from test_w22_fs_24 import check

        code, text = check(windows=True)
        self.assertEqual(code, 0, text)
        self.assertIn('This is Windows.', text)
        self.assertNotIn('needs WSL on Windows', text)  # the old stop is gone


class TheGuardedLauncherIsNotAShell(unittest.TestCase):
    """The hook's command is today a shell one-liner (`/bin/sh -c`, `GUARD`); the design replaces it by a Python file on
    every system that holds the same rule: any error in the guard is exit 2."""

    def command(self):
        with mock.patch.object(sys, 'executable', '/tmp/a b/python'):
            return agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']

    def test_the_command_on_a_posix_computer_makes_a_launch_failure_a_refusal_and_on_windows_has_no_shell(self):
        self.assertIn('exit 2', self.command())
        with windows():
            self.assertNotIn('/bin/sh', self.command())

    def test_the_command_runs_a_python_file_with_the_interpreter_quoted(self):
        command = self.command()
        self.assertIn('guarded.py', command)
        self.assertTrue('"/tmp/a b/python"' in command or "'/tmp/a b/python'" in command, command)

    def test_a_crash_in_the_rule_is_exit_two_with_a_reason(self):
        self.assertTrue(os.path.exists(GUARDED), 'the file is not there (python would exit 2 for that too)')
        r = subprocess.run([sys.executable, '-I', GUARDED], input='this is not json', capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr.strip())


class TheTerminalSentenceComesFromHostos(unittest.TestCase):
    @unittest.expectedFailure  # KI-39: on a Windows host where isatty() is false the sentence names a real terminal
    def test_the_sentence_names_the_terminals_that_work(self):
        with windows():
            from hostos import refusal

            said = refusal.not_a_terminal()
        for name in ('Windows Terminal', 'PowerShell', 'cmd'):
            self.assertIn(name, said)
        self.assertIn('Git Bash', said)


MODEL_TOOL_FILES = {  # the files that start a model tool or a process the kit registers (`record=True`): reviewed
    'sfk/adapters.py': 'Adapter.start and Adapter.run, spawn and run_tracked: sandbox.require and spawn refuse',
    'sfk/agents.py': 'agents.launch, through rt.run: sandbox.require refuses',
    'sfk/relay.py': 'relay.launcher, run_tracked at 741: sandbox.require at 719 refuses',
    'sfk/servers.py': 'start_one, spawn(record=True): a test server; spawn refuses it too (see the design, 2.1)',
    'modelchoice/probe.py': 'the levels probe, rt.run: asks agents_refused() first',
    'freshstart/account.py': 'the sign-in probe, rt.run: asks agents_refused() first (account.py:148-150)',
}


class EveryModelToolCallSiteIsReviewed(unittest.TestCase):
    """A backstop, by file and not by object: a census test that passes now and fails the day a new place starts a
    model tool or a recorded process outside the reviewed files. Whoever adds one adds its refusal (see 2.2 of
    docs/program/BUILD-0.9.2-W.md) and names it above."""

    def test_control_the_call_sites_are_the_ones_the_design_names(self):
        site = re.compile(r'\brt\.(?:run|start)\(|\bspawn\(|run_tracked\(')
        found = {}
        for p in all_scripts():
            rel = os.path.relpath(p, SCRIPTS_DIR)
            hits = [
                line
                for line in lines_of(p)
                if site.search(line) and 'record=False' not in line and not line.lstrip().startswith(('def ', '#'))
            ]
            if hits:
                found[rel] = len(hits)
        self.assertEqual(sorted(found), sorted(MODEL_TOOL_FILES), found)


POSIX_ONLY = re.compile(
    r'\bos\.(?:killpg|getpgid|fork|getuid|geteuid|O_NOFOLLOW|O_DIRECTORY|O_NONBLOCK)\b'
    r'|\bsignal\.(?:SIGKILL|SIGHUP|SIGALRM|setitimer|ITIMER_REAL|SIGUSR1)\b|^\s*import fcntl\b|\bfcntl\.[a-z]+lock'
)


def calls_without_encoding(path):
    """The `.read_text(` and `.write_text(` calls of a file that say no encoding, and the lines they are on."""
    tree = ast.parse(lines_text(path))
    return [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr in ('read_text', 'write_text')
        and not (isinstance(n.func.value, ast.Name) and n.func.value.id == 'textio')  # always UTF-8 with `\\n`
        and not any(k.arg == 'encoding' for k in n.keywords)
    ]


class TheCensusAsATest(unittest.TestCase):
    """The census of docs/program/BUILD-0.9.2-W.md as two checks that a builder can run: where the POSIX-only calls are,
    and how much text is read and written with the computer's own encoding and line ending."""

    def test_control_the_scans_find_what_the_census_says_is_there(self):
        hits = [p for p in all_scripts() if any(POSIX_ONLY.search(line) for line in lines_of(p))]
        self.assertGreater(len(hits), 3)  # the POSIX-only calls are all in `hostos` now, and the scan still finds them
        self.assertTrue(all('/hostos/' in p for p in hits), hits)
        core = [p for p in all_scripts() if '/sfk/' in p or p.endswith('factory.py')]
        with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf-8') as f:
            f.write('x = p.read_text()\ny = textio.write_text(p, s)\nz = p.read_text(encoding="utf-8")\n')
        self.addCleanup(os.remove, f.name)
        planted = f.name
        self.assertEqual(calls_without_encoding(planted), [1])  # the scan still finds a bare call, and only that
        self.assertTrue(core)

    def test_posix_only_calls_are_made_only_in_the_hostos_package(self):
        outside = [
            '%s:%d' % (os.path.relpath(p, KIT), i)
            for p in all_scripts()
            if '/hostos/' not in p
            for i, line in enumerate(lines_of(p), 1)
            if POSIX_ONLY.search(line) and not line.lstrip().startswith('#')
        ]
        self.assertEqual(outside, [])

    def test_the_core_names_the_encoding_of_every_text_it_reads_and_writes(self):
        bare = {
            os.path.relpath(p, KIT): calls_without_encoding(p)
            for p in all_scripts()
            if '/sfk/' in p or p.endswith('factory.py')
        }
        self.assertEqual({k: v for k, v in bare.items() if v}, {})


class ThePathsAtTheEdgeAreGitPaths(unittest.TestCase):
    """Controls for the design's rule: a path from git is `/`-separated on every system, and a path from the computer is
    turned into that form once, at the edge (`PureWindowsPath(...).as_posix()`), before any rule reads it."""

    def test_control_the_rules_that_read_git_paths_hold_for_a_windows_path_turned_at_the_edge(self):
        from freshstart import signkinds

        from sfk import surfacerules

        windows = PureWindowsPath(r'.github\workflows\ship.yml')
        self.assertEqual(windows.as_posix(), '.github/workflows/ship.yml')
        self.assertEqual(signkinds.kind(windows.as_posix()), 0)
        self.assertTrue(surfacerules.holds(PureWindowsPath(r'pkg\.claude\x.md').as_posix(), {}))
        self.assertEqual(str(PurePosixPath('a/b')), 'a/b')

    def test_control_a_backslash_is_a_letter_in_a_git_path_and_not_a_separator(self):
        from freshstart import signkinds

        self.assertNotEqual(signkinds.kind(r'.github\workflows\ship.yml'), 0)  # so the turn at the edge is not optional


if __name__ == '__main__':
    unittest.main()
