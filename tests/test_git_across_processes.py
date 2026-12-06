"""The factory's git steps take turns across the processes of one computer, not only across the threads of one:
`git worktree prune` removes the record of a worktree whose folder it cannot see yet, so one process pruning while
another is adding a worktree breaks the add (`could not create directory of '.git/worktrees/w'`). The runner, the
machine and a person's command are separate processes on one project."""

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from helpers import repo_with_origin, sh
from sfk import common

PRUNER = """
import sys; sys.path.insert(0, {tests!r})
import _paths
from sfk import common
if {unlocked}:
    common.locks.AVAILABLE = False
root, n = {root!r}, {n}
for _ in range(n):
    common.git(root, 'worktree', 'prune', check=False)
print(0)
"""
ADDER = """
import json, shutil, sys, tempfile; sys.path.insert(0, {tests!r})
import _paths
from pathlib import Path
from sfk import common
if {unlocked}:
    common.locks.AVAILABLE = False
root, n, bad = {root!r}, {n}, 0
for _ in range(n):
    work = Path(tempfile.mkdtemp()) / 'w'
    r = common.git(root, 'worktree', 'add', '-q', '--detach', str(work), 'HEAD', check=False)
    if r.returncode != 0 or common.git(work, 'log', '-1', check=False).returncode != 0:
        bad += 1
    common.git(root, 'worktree', 'remove', '--force', str(work), check=False)
    shutil.rmtree(str(work.parent), ignore_errors=True)
print(bad)
"""


def failures(unlocked, adds=60, prunes=4000, linked=False):
    _tmp, root = repo_with_origin()
    prune_root = root
    if linked:  # the pruners work in a linked worktree of the project, the adder in the project itself
        prune_root = Path(str(root) + '-linked')
        sh('git', '-C', str(root), 'worktree', 'add', '-q', '--detach', str(prune_root), 'HEAD')
    tests = str(Path(__file__).resolve().parent)
    fill = dict(tests=tests, root=str(root), unlocked=unlocked)
    procs = [
        subprocess.Popen(
            [sys.executable, '-c', PRUNER.format(n=prunes, **dict(fill, root=str(prune_root)))],
            stdout=subprocess.PIPE,
            text=True,
        )
        for _ in range(2)
    ] + [subprocess.Popen([sys.executable, '-c', ADDER.format(n=adds, **fill)], stdout=subprocess.PIPE, text=True)]
    outs = [json.loads(p.communicate()[0].strip().splitlines()[-1]) for p in procs]
    return outs[-1]


HOLDER = """
import fcntl, sys
f = open({lock!r}, 'a')
fcntl.flock(f, fcntl.LOCK_EX)
print('held', flush=True)
sys.stdin.readline()  # held until the test says let go
"""


HALF_MAKER = """
import fcntl, shutil, sys
from pathlib import Path
f = open({lock!r}, 'a')
fcntl.flock(f, fcntl.LOCK_EX)
half = Path({half!r})
half.mkdir(parents=True)  # a worktree record in the middle of being made: its HEAD names an object nothing has yet
(half / 'gitdir').write_text({where!r} + '/.git\\n')
(half / 'commondir').write_text('../..\\n')
(half / 'HEAD').write_text('0' * 39 + '1\\n')
print('half-made', flush=True)
sys.stdin.readline()
shutil.rmtree(str(half))  # made (or taken away) before the lock is let go
"""


class AFetchNeverMeetsAWorktreeHalfMade(unittest.TestCase):
    """The state is made by hand, so no race is needed: a holder process makes a worktree record that a fetch would
    trip on (its HEAD names an object that is not there), holds the lock, and clears it before it lets go."""

    def run_case(self, locked):
        import threading

        tmp, root = repo_with_origin()
        other = Path(tempfile.mkdtemp()) / 'other'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(other))
        (other / 'new.txt').write_text('new\n')
        sh('git', '-C', str(other), 'add', '-A')
        sh('git', '-C', str(other), 'commit', '-q', '-m', 'more')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'main')  # the project has something to fetch
        holder = subprocess.Popen(
            [
                sys.executable,
                '-c',
                HALF_MAKER.format(
                    lock=str(root / '.git' / 'factory-git.lock'),
                    half=str(root / '.git' / 'worktrees' / 'half'),
                    where=str(tmp / 'half'),
                ),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

        def put_away():
            holder.kill()
            holder.wait()
            holder.stdin.close()
            holder.stdout.close()

        self.addCleanup(put_away)
        self.assertEqual(holder.stdout.readline().strip(), 'half-made')
        done, out = threading.Event(), []

        def fetch():
            out.append(common.git(root, 'fetch', '-q', 'origin', check=False))
            done.set()

        with mock.patch.object(common.locks, 'AVAILABLE', common.locks.AVAILABLE and locked):
            worker = threading.Thread(target=fetch)
            worker.start()
            waited = not done.wait(1.0)
            holder.stdin.write('go\n')
            holder.stdin.flush()
            worker.join(30)
        return waited, out[0].returncode, out[0].stderr

    def test_a_fetch_waits_for_the_half_made_worktree_and_then_succeeds(self):
        waited, code, said = self.run_case(locked=True)
        self.assertEqual((waited, code), (True, 0), said)

    def test_with_the_lock_made_a_no_op_the_same_fetch_fails_on_the_bad_object(self):
        waited, code, said = self.run_case(locked=False)
        self.assertFalse(waited)
        self.assertNotEqual(code, 0)
        self.assertIn('bad object', said)


class AStepWaitsForAnotherProcessesStep(unittest.TestCase):
    """No race is needed: a second process holds the lock while a registry command of the first is started, and the
    command is shown to wait and then to go on when the second lets go."""

    def waits(self, hold_in, wait_in, step=('worktree', 'prune'), locked=True):
        import threading

        _tmp, root = repo_with_origin()
        linked = Path(str(root) + '-linked')
        sh('git', '-C', str(root), 'worktree', 'add', '-q', '--detach', str(linked), 'HEAD')
        where = {'main': root, 'linked': linked}
        lock = Path(common.shared_git_folder(where[hold_in])) / 'factory-git.lock'
        holder = subprocess.Popen(
            [sys.executable, '-c', HOLDER.format(lock=str(lock))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

        def put_away():
            holder.kill()
            holder.wait()
            holder.stdin.close()
            holder.stdout.close()

        self.addCleanup(put_away)
        self.assertEqual(holder.stdout.readline().strip(), 'held')
        done = threading.Event()
        out = []

        def step_in_thread():
            out.append(common.git(where[wait_in], *step, check=False).returncode)
            done.set()

        with mock.patch.object(common.locks, 'AVAILABLE', common.locks.AVAILABLE and locked):
            worker = threading.Thread(target=step_in_thread)
            worker.start()
            waited = not done.wait(1.0)  # still waiting a full second after it was started
            holder.stdin.write('go\n')
            holder.stdin.flush()
            worker.join(10)
        return waited, done.is_set(), out

    def test_a_prune_in_the_project_waits_while_another_process_holds_the_lock_then_goes_on(self):
        self.assertEqual(self.waits('main', 'main'), (True, True, [0]))

    def test_a_prune_in_a_linked_worktree_waits_for_the_project_s_lock(self):
        self.assertEqual(self.waits('main', 'linked'), (True, True, [0]))

    def test_the_project_waits_for_a_lock_a_linked_worktree_holds(self):
        self.assertEqual(self.waits('linked', 'main'), (True, True, [0]))

    def test_every_registry_command_waits(self):
        for step in (
            ('worktree', 'list'),
            ('gc', '--quiet'),
            ('repack', '-q'),
            ('prune',),
            ('fetch', '-q'),
            ('fsck',),
            ('log', '--all', '-1'),
        ):
            with self.subTest(step=step):
                self.assertEqual(self.waits('main', 'linked', step), (True, True, [0]))

    def test_with_the_lock_made_a_no_op_the_same_step_does_not_wait(self):
        waited, finished, out = self.waits('main', 'linked', locked=False)
        self.assertEqual((waited, finished, out), (False, True, [0]))  # the proof above fails without the lock


class WhatTheLockHolds(unittest.TestCase):
    def test_a_project_and_its_linked_worktree_take_the_same_lock(self):
        _tmp, root = repo_with_origin()
        linked = Path(str(root) + '-linked')
        sh('git', '-C', str(root), 'worktree', 'add', '-q', '--detach', str(linked), 'HEAD')
        self.assertEqual(Path(common.shared_git_folder(root)).resolve(), (root / '.git').resolve())
        self.assertEqual(Path(common.shared_git_folder(linked)).resolve(), (root / '.git').resolve())
        self.assertEqual(common.shared_git_folder(Path(tempfile.mkdtemp())), '')

    def held(self):
        import fcntl

        _tmp, root = repo_with_origin()
        held = open(str(root / '.git' / 'factory-git.lock'), 'a')
        fcntl.flock(held, fcntl.LOCK_EX)  # another process is in the middle of a registry command
        self.addCleanup(held.close)
        return root

    def test_a_plain_read_a_status_and_a_log_never_wait_for_it(self):
        import fcntl

        from helpers import backstop

        root = self.held()
        with backstop(60, 'a plain read waited for the lock'):  # a hang, not a speed
            for args in (('rev-parse', 'HEAD'), ('show', '-s', 'HEAD'), ('log', '-1'), ('status', '-s')):
                self.assertEqual(common.git(root, *args, check=False).returncode, 0, args)
        with open(str(root / '.git' / 'factory-git.lock'), 'a') as other, self.assertRaises(BlockingIOError):
            fcntl.flock(
                other, fcntl.LOCK_EX | fcntl.LOCK_NB
            )  # the holder still holds it: the reads came back meanwhile

    def test_a_worktree_command_that_has_waited_too_long_is_not_run_and_says_so(self):
        root = self.held()
        with mock.patch.object(common, 'GIT_LOCK_WAIT', 0.4):
            began = time.monotonic()
            r = common.git(root, 'worktree', 'prune', check=False)
            self.assertGreaterEqual(time.monotonic() - began, 0.35)
            self.assertEqual(r.returncode, 75)  # never run without the lock
            self.assertIn('was not run', r.stderr)
            with self.assertRaises(common.FactoryError) as caught:
                common.git(root, 'worktree', 'prune')
        self.assertIn('another process', str(caught.exception))

    def test_the_lock_is_released_when_the_process_that_held_it_dies(self):
        _tmp, root = repo_with_origin()
        code = "import fcntl, os; f = open(%r, 'a'); fcntl.flock(f, fcntl.LOCK_EX); os._exit(0)" % str(
            root / '.git' / 'factory-git.lock'
        )
        subprocess.run([sys.executable, '-c', code], check=True)
        with mock.patch.object(common, 'GIT_LOCK_WAIT', 0.4):  # a lock still held would end the wait with 75, not run
            self.assertEqual(common.git(root, 'worktree', 'prune', check=False).returncode, 0)


class GitStepsTakeTurnsAcrossProcesses(unittest.TestCase):
    def test_a_worktree_added_while_two_other_processes_prune_is_never_broken(self):
        self.assertEqual(failures(unlocked=False), 0)

    def test_the_same_when_the_pruners_work_in_a_linked_worktree_of_the_project(self):
        self.assertEqual(failures(unlocked=False, linked=True), 0)


if __name__ == '__main__':
    unittest.main()
