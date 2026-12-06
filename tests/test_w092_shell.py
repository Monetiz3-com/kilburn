"""0.9.2, native Windows (KI-39), piece 6: the shell that runs a project's commands (`hostos.shell`) and the guard's
launcher with no shell in the way (`scripts/hooks/guarded.py`). The Windows side of the lookup is tried through a folder
made like Git for Windows'; the launcher is tried for real on every system."""

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from hostos import host, shell

from helpers import posix_only
from sfk import agents, common

KIT = Path(_paths.__file__).resolve().parent.parent
GUARDED = KIT / 'scripts' / 'hooks' / 'guarded.py'


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def make(self, *names):
        for name in names:
            p = self.tmp.joinpath(*name.split('/'))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('')
        return self.tmp


class TheShell(Folder):
    @posix_only('`/bin/sh`')
    def test_a_posix_computer_has_the_one_shell_whatever_the_search_path(self):
        with mock.patch.dict(os.environ, {'PATH': ''}):
            self.assertEqual(shell.program(), '/bin/sh')
            self.assertEqual(common.shell_argv('echo hi'), ['/bin/sh', '-c', 'echo hi'])
        self.assertTrue(os.path.exists(shell.program()))

    def test_on_windows_it_is_the_sh_exe_beside_git_though_it_is_not_on_the_search_path(self):
        root = self.make('Git/cmd/git.exe', 'Git/usr/bin/sh.exe')
        git = str(root / 'Git' / 'cmd' / 'git.exe')
        with (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.dict(shell.FOUND, clear=True),
            mock.patch.object(shell.shutil, 'which', lambda name: git if name == 'git' else None),
        ):
            # the same file, not the same spelling: Windows may give the temporary folder by its short 8.3 name
            self.assertTrue(os.path.samefile(shell.program(), root / 'Git' / 'usr' / 'bin' / 'sh.exe'))
            self.assertEqual(shell.argv('x')[1:], ['-c', 'x'])

    def test_on_windows_git_deeper_in_the_folder_is_found_too(self):
        root = self.make('Git/mingw64/bin/git.exe', 'Git/usr/bin/sh.exe')
        git = str(root / 'Git' / 'mingw64' / 'bin' / 'git.exe')
        with (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.dict(shell.FOUND, clear=True),
            mock.patch.object(shell.shutil, 'which', lambda name: git if name == 'git' else None),
        ):
            self.assertTrue(shell.program().endswith('sh.exe'))

    def test_on_windows_with_no_git_the_search_path_is_tried_and_then_the_bare_name(self):
        for found, want in (('C:/tools/sh.exe', 'C:/tools/sh.exe'), (None, 'sh')):
            with (
                mock.patch.object(host, 'is_windows', lambda: True),
                mock.patch.dict(shell.FOUND, clear=True),
                mock.patch.object(shell.shutil, 'which', lambda name, f=found: f if name == 'sh' else None),
            ):
                self.assertEqual(shell.program(), want)  # the bare name: the run says "command not found"

    def test_a_command_that_runs_in_a_container_names_the_containers_own_sh_even_on_a_windows_host(self):
        from sfk import mergejob

        root = self.make('Git/cmd/git.exe', 'Git/usr/bin/sh.exe')
        git = str(root / 'Git' / 'cmd' / 'git.exe')
        with (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.dict(shell.FOUND, clear=True),
            mock.patch.object(shell.shutil, 'which', lambda name: git if name == 'git' else None),
            mock.patch.object(mergejob, 'wrapper_refusal', lambda cfg: ''),
        ):
            self.assertTrue(shell.argv('x')[0].endswith('sh.exe'))  # on the host: Git's
            self.assertEqual(shell.argv('x', inside=True), ['sh', '-c', 'x'])
            with mock.patch.object(
                mergejob, 'wrapper_prefix', lambda work, cfg: ['docker', 'run', '-v', '/w:/src', 'img']
            ):
                self.assertEqual(
                    mergejob.wrapped('make test', '/w', {}),
                    ['docker', 'run', '-v', '/w:/src', 'img', 'sh', '-c', 'make test'],
                )
            with mock.patch.object(mergejob, 'wrapper_prefix', lambda work, cfg: []):
                self.assertTrue(
                    mergejob.wrapped('make test', '/w', {})[0].endswith('sh.exe')
                )  # no container: the host's

    def test_the_probe_of_a_wrapper_runs_the_containers_own_sh_on_a_windows_host_too(self):
        from sfk import mergejob

        seen = []

        def spy(argv, **kw):
            seen.append(argv)
            return subprocess.CompletedProcess(argv, 0, '', '')

        with (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.object(shell, 'program', lambda: 'C:/Git/usr/bin/sh.exe'),
            mock.patch.object(mergejob, 'run', spy),
        ):
            mergejob.wrapper_probe(['docker', 'run', 'img'])
        self.assertEqual(seen[0][:5], ['docker', 'run', 'img', 'sh', '-c'])

    def test_a_command_line_is_quoted_for_the_shell_or_for_windows(self):
        words = ['/tmp/a b/python', '-I', 'x']
        self.assertEqual(shlex.split(shell.quote(words)), words)
        with mock.patch.object(host, 'is_windows', lambda: True):
            self.assertEqual(shell.quote(words), '"/tmp/a b/python" -I x')

    def test_no_place_that_runs_a_project_command_names_its_own_shell(self):
        census = re.compile(r"\[\s*'(?:/bin/)?sh',\s*'-c'")
        parsers = {'freshstart/wrapped.py', 'sfk/sandbox.py'}  # they read command words, or run one inside a container
        bad = []
        for p in (KIT / 'scripts').rglob('*.py'):
            rel = p.relative_to(KIT / 'scripts').as_posix()
            if rel.startswith('hostos/') or rel in parsers:
                continue
            bad += [
                '%s:%d' % (rel, i)
                for i, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1)
                if census.search(line)
            ]
        self.assertEqual(bad, [])


class TheLauncher(Folder):
    def run_guarded(self, guard_code, stdin='{"tool_name": "Bash"}', args=None, env=None):
        guard = self.tmp / 'guard.py'
        guard.write_text(guard_code)
        argv = [sys.executable, '-I', str(GUARDED)] + ([str(guard)] if args is None else args)
        return subprocess.run(argv, input=stdin, capture_output=True, text=True, env=dict(os.environ, **(env or {})))

    def test_the_guards_own_answer_is_passed_on_and_it_reads_the_call(self):
        r = self.run_guarded('import sys; print(sys.stdin.read().upper())')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, '{"TOOL_NAME": "BASH"}'))

    def test_the_guard_runs_isolated_and_gets_the_environment(self):
        r = self.run_guarded(
            'import os, sys; print(sys.flags.isolated, os.environ.get("FACTORY_ROLE"))', env={'FACTORY_ROLE': 'builder'}
        )
        self.assertEqual((r.returncode, r.stdout.strip()), (0, '1 builder'))

    def test_a_silent_guard_a_crash_and_any_other_exit_are_a_refusal_that_says_so(self):
        for code in (
            'pass',
            'raise SystemExit(1)',
            'raise RuntimeError("x")',
            'raise SystemExit(7)',
            'print("{}"); raise SystemExit(1)',  # an answer with an exit that is not its own
        ):
            r = self.run_guarded(code)
            self.assertEqual((r.returncode, r.stdout), (2, ''), code)
            self.assertIn('did not answer', r.stderr, code)

    def test_a_refusal_of_the_guard_keeps_its_reason_and_is_not_said_again(self):
        r = self.run_guarded('import sys; sys.stderr.write("factory: blocked: no\\n"); sys.exit(2)')
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stderr, 'factory: blocked: no\n')

    def test_a_guard_that_is_not_there_is_a_refusal(self):
        r = self.run_guarded('', args=[str(self.tmp / 'nothing.py')])
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr.strip())

    def test_a_failure_of_the_launcher_itself_is_exit_two_with_a_reason(self):
        code = (
            'import runpy, subprocess, sys\n'
            'def boom(*a, **k): raise OSError("no")\n'
            'subprocess.run = boom\n'
            'sys.argv = ["g"]\n'
            'runpy.run_path(%r, run_name="__main__")\n' % str(GUARDED)
        )
        r = subprocess.run([sys.executable, '-I', '-c', code], input='x', capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn('the guard failed', r.stderr)

    @posix_only('`/bin/sh` and a symbolic link')
    def test_the_command_an_agent_is_given_runs_the_launcher_with_an_interpreter_that_has_a_space(self):
        spaced = self.tmp / 'a b'
        spaced.mkdir()
        python = spaced / 'python'
        try:
            os.symlink(sys.executable, python)
        except (OSError, NotImplementedError):
            self.skipTest('no symbolic link here')
        with mock.patch.object(sys, 'executable', str(python)):
            command = agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']
        argv = shlex.split(command)
        self.assertEqual(argv[:4], ['/bin/sh', '-c', '"$@" || exit 2', 'sh'])
        self.assertEqual(argv[4:7], [str(python), '-I', str(GUARDED)])
        self.assertEqual(argv[7], str(agents.PRETOOL))
        r = subprocess.run(argv, input='not json', capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertTrue(r.stderr.strip())

    def run_command(self, python=None, guarded=None):
        """The real command of the hook, as a tool runs it: through a shell, with this word for the interpreter."""
        with mock.patch.object(sys, 'executable', str(python or sys.executable)):
            if guarded:
                with mock.patch.object(agents, 'GUARDED', guarded):
                    command = agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']
            else:
                command = agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]['command']
        return subprocess.run(
            ['/bin/sh', '-c', command],
            input='{"tool_name": "Read", "tool_input": {"file_path": "x"}}',
            capture_output=True,
            text=True,
            env=dict(os.environ, FACTORY_ROLE='builder'),
        )

    @posix_only('`/bin/sh` and a symbolic link')
    def test_a_guard_that_cannot_be_started_is_a_refusal_whatever_is_wrong_with_it(self):
        folder = self.tmp / 'a folder'
        folder.mkdir()
        plain = self.tmp / 'not-executable'
        plain.write_text('x', encoding='utf-8')
        broken = self.tmp / 'broken.py'
        broken.write_text('this is not python (', encoding='utf-8')
        for what, r in (
            ('a missing interpreter', self.run_command(python=self.tmp / 'gone' / 'python')),
            ('a folder as interpreter', self.run_command(python=folder)),
            ('a file that is no program', self.run_command(python=plain)),
            ('a launcher that is not python', self.run_command(guarded=broken)),
            ('a launcher that is gone', self.run_command(guarded=self.tmp / 'nothing.py')),
        ):
            self.assertEqual(r.returncode, 2, what + ': ' + r.stderr)
            self.assertEqual(r.stdout, '', what)
            self.assertTrue(r.stderr.strip(), what)  # and it says something

    @posix_only('`/bin/sh` and a symbolic link')
    def test_a_guard_that_starts_still_answers_through_the_same_command(self):
        r = self.run_command()
        self.assertIn(r.returncode, (0, 2), r.stderr)
        self.assertNotIn('not found', r.stderr)

    def test_the_launcher_asks_for_no_shell_and_imports_nothing_of_the_kit(self):
        text = GUARDED.read_text(encoding='utf-8')
        self.assertNotIn('shell=True', text)
        self.assertNotRegex(text, r'(?m)^\s*(?:from|import)\s+(?:sfk|hostos|freshstart)\b')

    def test_the_hooks_are_pinned_to_line_feeds(self):
        text = (KIT / '.gitattributes').read_text(encoding='utf-8')
        self.assertIn('scripts/hooks/* text eol=lf', text)

    def test_a_call_the_guard_refuses_is_refused_through_the_launcher(self):
        env = {'FACTORY_ROLE': 'builder'}
        call = '{"tool_name": "PowerShell", "tool_input": {"command": "dir"}}'
        argv = [sys.executable, '-I', str(GUARDED), str(agents.PRETOOL)]
        r = subprocess.run(argv, input=call, capture_output=True, text=True, env=dict(os.environ, **env))
        self.assertEqual(r.returncode, 0)
        self.assertIn('deny', r.stdout)


if __name__ == '__main__':
    unittest.main()
