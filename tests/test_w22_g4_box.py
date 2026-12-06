"""The old instruction files an agent's work tree hides are hidden in the box's own clone too (real mode), and the guard
inside the box knows them: through the real launch with a stand-in container, real git, a real work tree made with
files left out. Also the keys the guard needs (the hidden list, the commit the run began at) reach a launch through
the relay, not only the one that runs on the host."""

import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import test_sandbox as ts

from helpers import fake_bin, needs_sockets, repo_with_origin
from sfk import agents, relay, sandbox
from sfk.common import git

HIDDEN = sorted(
    [
        '.claude/settings.json',
        '.claude/skills/x.md',
        '.claude/skills/my notes.md',  # a name with a space, a star, a bracket and a leading hash
        '.claude/skills/a*b.md',
        '.claude/skills/[x].md',
        '#top.md',  # a leading hash would be a comment in the list
        'CLAUDE.md',
    ]
)


def sh(root, *argv):
    return subprocess.run(['git', '-C', str(root)] + list(argv), capture_output=True, text=True, check=True).stdout


class TheBox(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.log = str(self.tmp / 'rt')
        self.bin = fake_bin(self.tmp, 'docker', ts.FAKE_RT.replace('{log}', self.log))
        p = mock.patch.dict(
            os.environ, dict(ts.ENV, PATH=self.bin + os.pathsep + os.environ['PATH'], FACTORY_TASK_PATHS='src/**')
        )
        p.start()
        self.addCleanup(p.stop)
        for f, text in [(f, 'old\n') for f in HIDDEN] + [('src/app.py', 'print(1)\n')]:
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            (self.root / f).write_text(text)
        sh(self.root, 'add', '-A')
        sh(self.root, '-c', 'user.name=t', '-c', 'user.email=t@users.noreply.github.com', 'commit', '-qm', 'old files')
        sh(self.root, 'push', '-q', 'origin', 'HEAD:main')
        sh(self.root, 'fetch', '-q', 'origin')
        self.cfg = ts.sandboxed(model_access='relay')
        self.cfg.update(agent_surfaces=['CLAUDE.md', '.claude/', '#top.md'], surface_choice='hidden')

    def args(self, verb):
        return Path('%s.%s' % (self.log, verb)).read_text().splitlines()

    def launch(self):
        work = agents.worktree(self.root, self.cfg, 'task/7')
        rl = relay.Relay(self.cfg, self.root, remote=str(self.tmp / 'origin.git'))
        go = relay.launcher(self.cfg, self.root, relay=rl, wrap=sandbox.wrapper(self.cfg, self.root))
        run = self.root / '.factory' / 'runs' / '7'
        for f in HIDDEN:
            self.assertFalse((work / f).exists(), f)  # the work tree has them out
        ok, log = go(self.cfg, 'builder', 'Build it.', work, run)
        self.assertTrue(ok, log.read_text())
        return work

    @needs_sockets
    def test_the_box_has_the_hidden_files_out_and_the_guard_inside_is_given_the_list(self):
        boxes = []
        real = sandbox.make_box

        def keep(root, cwd, name, s):
            box = real(root, cwd, name, s)
            boxes.append(box)
            return box

        seen = {}
        into = sandbox.hiding.into

        def look(box, hidden, git_):
            into(box, hidden, git_)
            seen['box'] = {f: (box / f).exists() for f in HIDDEN}
            seen['tracked'] = sh(box, 'ls-tree', '-r', '--name-only', 'HEAD')
            seen['status'] = sh(box, 'status', '--porcelain')
            seen['kept'] = (box / 'src' / 'app.py').exists()  # what is not hidden is in the box

        with mock.patch.object(sandbox, 'make_box', keep), mock.patch.object(sandbox.hiding, 'into', look):
            self.launch()
        self.assertEqual(seen['box'], {f: False for f in HIDDEN})  # in the box's clone, as in the work tree
        self.assertTrue(seen['kept'])
        self.assertIn('CLAUDE.md', seen['tracked'])  # the commit still holds them
        self.assertEqual(seen['status'], '')
        a = self.args('run')
        mounts = [a[i + 1] for i in range(len(a)) if a[i] == '-v']
        listed = [m for m in mounts if m.endswith(sandbox.HIDDEN_IN + ':ro')]
        self.assertEqual(len(listed), 1, mounts)  # the list, read only
        self.assertEqual(Path(listed[0].split(':')[0]).read_text().split('\n'), HIDDEN)
        env = [a[i + 1] for i in range(len(a)) if a[i] == '-e']
        self.assertIn('FACTORY_HIDDEN=' + sandbox.HIDDEN_IN, env)  # not the host's path, which the box cannot read

    @needs_sockets
    def test_a_tool_that_reads_its_prompt_from_a_file_is_given_it_in_the_box_read_only(self):
        model = {
            'family': 'scripted', 'runtime': 'command', 'prompt': 'file',
            'command': [sys.executable, '/x/agent.py', '--prompt-file', '{prompt_file}'],
        }  # fmt: skip
        with mock.patch.object(agents, 'model_for', return_value=model):
            self.launch()
        a = self.args('run')
        mounts = [a[i + 1] for i in range(len(a)) if a[i] == '-v']
        mine = [m for m in mounts if m.endswith(sandbox.PROMPT_IN + ':ro')]
        self.assertEqual(len(mine), 1, mounts)  # read only
        self.assertGreater(a.index(mine[0]), a.index('--tmpfs'))  # after the /tmp it sits in, so it is not hidden
        tail = a[a.index('--') + 1 :]
        self.assertIn(sandbox.PROMPT_IN, tail)  # the box's path in the command, not the host's
        self.assertNotIn(mine[0].split(':')[0], tail)

    @needs_sockets
    def test_a_clone_whose_stat_records_are_stale_still_has_the_hidden_files_out(self):
        """Under load git found some files of the clone `not uptodate`, said so, exited 0 and kept them in the box."""
        seen = {}
        real, into = sandbox.make_box, sandbox.hiding.into

        def stale(root, cwd, name, s):
            box = real(root, cwd, name, s)
            for f in HIDDEN:  # the stat record of each file no longer matches its index entry
                os.utime(str(box / f), (1_000_000_000, 1_000_000_000))
            return box

        def look(box, hidden, git_):
            into(box, hidden, git_)
            seen['box'] = {f: (box / f).exists() for f in HIDDEN}

        with mock.patch.object(sandbox, 'make_box', stale), mock.patch.object(sandbox.hiding, 'into', look):
            self.launch()
        self.assertEqual(seen['box'], {f: False for f in HIDDEN})

    def test_a_clone_that_keeps_a_hidden_file_after_every_try_is_not_started(self):
        """A file git will not remove stops the launch: the box is never given the old files."""
        from freshstart import hiding

        from sfk.common import FactoryError

        box = self.tmp / 'abox'
        box.mkdir()
        (box / 'CLAUDE.md').write_text('old\n')
        calls = []

        def git_that_changes_nothing(where, *a, **k):
            calls.append(a[0])
            return subprocess.CompletedProcess(a, 0, str(box / 'info' / 'sparse-checkout'), '')

        with self.assertRaises(FactoryError) as caught:
            hiding.into(box, ['CLAUDE.md'], git_that_changes_nothing)
        self.assertIn('CLAUDE.md', str(caught.exception))
        self.assertEqual(calls.count('read-tree'), 3)  # three tries, then it stops

    def _real_clone(self, edit):
        """A real clone of a commit that holds the hidden files, with `edit(box)` done to it."""
        from sfk.common import git as real_git

        box = self.tmp / 'realbox'
        sh(self.tmp, 'clone', '-q', str(self.root), str(box))
        edit(box)
        return box, real_git

    def test_a_hidden_file_edited_in_the_clone_is_removed_too(self):
        from freshstart import hiding

        box, real_git = self._real_clone(lambda b: (b / 'CLAUDE.md').write_text('edited\n'))
        hiding.into(box, ['CLAUDE.md'], real_git)
        self.assertFalse((box / 'CLAUDE.md').exists())

    def test_a_clone_with_stale_stat_records_loses_the_hidden_files_by_the_refresh(self):
        from freshstart import hiding

        def stale(b):
            os.utime(str(b / 'CLAUDE.md'), (1_000_000_000, 1_000_000_000))

        box, real_git = self._real_clone(stale)
        tried = []

        def counting(where, *a, **k):
            tried.append(a[0])
            return real_git(where, *a, **k)

        hiding.into(box, ['CLAUDE.md'], counting)
        self.assertFalse((box / 'CLAUDE.md').exists())
        self.assertEqual(tried.count('read-tree'), 1)  # the refresh made the first try enough: no force was needed

    def test_a_dangling_link_of_a_hidden_name_is_not_reported_gone(self):
        from freshstart import hiding

        (self.tmp / 'w').mkdir()
        os.symlink(str(self.tmp / 'nowhere'), str(self.tmp / 'w' / 'CLAUDE.md'))
        self.assertEqual(hiding.present(self.tmp / 'w', ['CLAUDE.md']), ['CLAUDE.md'])

    def test_a_hidden_list_that_cannot_be_read_does_not_start_the_container(self):
        from freshstart import hiding

        from sfk.common import FactoryError

        calls = []
        with self.assertRaises(FactoryError) as caught:
            hiding.into(self.tmp, [hiding.UNREADABLE], lambda *a, **k: calls.append(a))
        self.assertIn('cannot be read', str(caught.exception))
        self.assertEqual(calls, [])  # nothing was done to the clone

    @needs_sockets
    def test_a_launch_through_the_relay_carries_the_commit_and_the_dependency_record_too(self):
        self.launch()
        a = self.args('run')
        env = dict(x.split('=', 1) for x in [a[i + 1] for i in range(len(a)) if a[i] == '-e'] if '=' in x)
        self.assertEqual(len(env['FACTORY_LAUNCH_COMMIT']), 40)
        self.assertIn('FACTORY_DEPS', env)

    def test_the_safety_environment_names_the_list_the_commit_and_the_record_for_any_launcher(self):
        work = agents.worktree(self.root, self.cfg, 'task/8')
        run = self.root / '.factory' / 'runs' / 'r8'
        run.mkdir(parents=True)  # a launch makes the run's folder first
        env = agents.safety_env(self.cfg, 'builder', work, self.root, run)
        self.assertEqual(Path(env['FACTORY_HIDDEN']).read_text().split('\n'), HIDDEN)
        self.assertEqual(env['FACTORY_LAUNCH_COMMIT'], git(work, 'rev-parse', 'HEAD').stdout.strip())
        self.assertTrue(Path(env['FACTORY_DEPS']).is_file())
        (work / 'CLAUDE.md').write_text('back')  # a hidden file that is there stops the start, by either launcher
        with self.assertRaises(Exception) as why:
            agents.safety_env(self.cfg, 'builder', work, self.root, run)
        self.assertIn('CLAUDE.md', str(why.exception))


if __name__ == '__main__':
    unittest.main()
