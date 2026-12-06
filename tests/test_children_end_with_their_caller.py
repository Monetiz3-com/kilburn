"""A command the kit starts for a project (the test run, a grade, a release step) is the leader of a process group of
its own, and the whole group ends however the call is left: a stop signal in the caller, an exception, a time limit.
Real children and real signals; each case waits on a state a child wrote, never on a time. A process
the kit did not start is never touched."""

import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import adapters, common, leftovers

SCRIPTS = str(Path(adapters.__file__).resolve().parent.parent)
# a project command: a shell that starts a long sleeper in its group, writes the sleeper's number, and waits for it
COMMAND = 'sleep 300 & echo $! > %s; wait'


def wait_for(path, owner=None):
    """The number a child wrote, once it is there (the owner, if given, must still be running). Not for ever: a wait
    that cannot end fails the test."""
    deadline = time.monotonic() + 120
    while not path.exists() or not path.read_text().strip():
        if owner is not None:
            assert owner.poll() is None, 'the caller ended before its child wrote its number'
        assert time.monotonic() < deadline, 'the child never wrote its number'
        time.sleep(0.02)
    return int(path.read_text())


NO_PROC = """
import os, pathlib
_listdir, _read, _is_dir = os.listdir, pathlib.Path.read_text, pathlib.Path.is_dir
def listdir(path='.'):
    if str(path) == '/proc':
        raise FileNotFoundError('/proc')
    return _listdir(path)
def read_text(self, *a, **k):
    if str(self).startswith('/proc'):
        raise FileNotFoundError(str(self))
    return _read(self, *a, **k)
os.listdir, pathlib.Path.read_text = listdir, read_text
pathlib.Path.is_dir = lambda self: False if str(self) == '/proc' else _is_dir(self)
"""  # a Mac, as the kit sees it: no /proc to read

SLOW_BIRTH = """
_real = adapters.CommandPopen
def _slow(*a, **k):  # the command runs and has written its number; the kit has not yet put it on its list
    child = _real(*a, **k)
    __import__('time').sleep(1.5)
    return child
adapters.CommandPopen = _slow
"""

CALLER = r"""
import os, signal, sys, threading
%(deny)s
sys.path.insert(0, %(scripts)r)
from pathlib import Path
from sfk import adapters, common
%(after)s
pidfile = Path(%(pidfile)r)
mode = %(mode)r
def run():
    return common.run(['sh', '-c', %(command)r], timeout=None)
if mode == 'signal':
    with adapters.guard(lambda _: None, also=(signal.SIGHUP,)):
        run()
elif mode == 'born':  # the stop signal comes after the child exists and before the kit has it registered
    real = adapters.CommandPopen
    def popen(*a, **k):
        child = real(*a, **k)
        Path(str(pidfile) + '.leader').write_text(str(child.pid))
        os.kill(os.getpid(), signal.SIGHUP)
        return child
    adapters.CommandPopen = popen
    with adapters.guard(lambda _: None, also=(signal.SIGHUP,)):
        run()
elif mode == 'born-fails':  # the stop signal comes as the start of the command fails
    def popen(*a, **k):
        os.kill(os.getpid(), signal.SIGTERM)
        raise PermissionError('the command could not be started')
    adapters.CommandPopen = popen
    with adapters.guard(lambda _: None):
        run()
elif mode == 'exception':
    def boom(*a):
        raise RuntimeError('the caller failed while its child ran')
    signal.signal(signal.SIGUSR1, boom)
    main = threading.main_thread().ident
    def poke():  # when the command is registered (a failure before that leaves nothing to end: not what is held here)
        while not (pidfile.exists() and pidfile.read_text().strip() and adapters.COMMANDS):
            __import__('time').sleep(0.02)
        # to the main thread itself: a signal sent to the process may land on this thread, and the main thread, waiting
        # for the command, would not run the handler until the command ended (a run hung for the sleeper's 300 s)
        signal.pthread_kill(main, signal.SIGUSR1)
    threading.Thread(target=poke, daemon=True).start()
    try:
        run()
    except RuntimeError:
        Path(%(pidfile)r + '.caught').write_text('yes')
"""


class ChildrenEndWithTheirCaller(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.marks = {}
        # not the kit's: never touched; the cleanups below end it
        self.bystander = subprocess.Popen(['sleep', '300'], start_new_session=True)
        self.addCleanup(self.bystander.wait)
        self.addCleanup(self.bystander.kill)

    def caller(self, mode, no_proc=False, slow_birth=False):
        pidfile = self.dir / ('%s.pid' % mode)
        code = CALLER % {
            'deny': NO_PROC if no_proc else '',
            'after': SLOW_BIRTH if slow_birth else '',
            'scripts': SCRIPTS,
            'pidfile': str(pidfile),
            'mode': mode,
            'command': COMMAND % pidfile,
        }
        proc = subprocess.Popen([sys.executable, '-c', code], env=dict(os.environ, TMPDIR=str(self.dir)))
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        return proc, pidfile

    def running(self, pid):
        """The process that had this number when it was first seen is running: a number a busy computer has given to
        another process since is not it, and a process that ended and waits to be collected is not running."""
        mark = self.marks.get(pid)
        return common.alive(pid) and not self.zombie(pid) and (mark is None or leftovers.start_mark(pid) == mark)

    def gone(self, pid):
        """Wait until the process is not running (the ceiling is only so that one that never ends cannot hang the
        run), and say whether it is."""
        deadline = time.monotonic() + 120
        while self.running(pid) and time.monotonic() < deadline:
            time.sleep(0.02)
        return not self.running(pid)

    def gone_group(self, leader):
        return not common.alive(leader, True)

    def zombie(self, pid):
        """Has ended and waits to be collected: said by /proc, and where there is none (a Mac) by ps."""
        try:
            return Path('/proc/%d/stat' % pid).read_text().rpartition(')')[2].split()[0] == 'Z'
        except OSError:
            r = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True, text=True)
            return r.stdout.strip().startswith('Z')

    def until_zombie(self, pid):
        """Wait, under a backstop, until the process has ended and is waiting to be collected."""
        deadline = time.monotonic() + 60
        while not self.zombie(pid):
            self.assertLess(time.monotonic(), deadline, 'the process never ended')
            time.sleep(0.02)

    def survivors(self, sleeper):
        self.marks[sleeper] = leftovers.start_mark(sleeper)
        self.addCleanup(lambda: os.kill(sleeper, signal.SIGKILL) if self.running(sleeper) else None)
        self.assertIsNone(self.bystander.poll())

    def test_a_stop_signal_in_the_caller_ends_the_project_command_and_what_it_started(self):
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            with self.subTest(signal.Signals(sig).name):
                (self.dir / 'signal.pid').unlink(missing_ok=True)
                proc, pidfile = self.caller('signal')
                sleeper = wait_for(pidfile, proc)
                self.survivors(sleeper)
                proc.send_signal(sig)
                proc.wait(timeout=120)
                self.assertEqual(proc.returncode, 128 + sig)
                self.assertTrue(self.gone(sleeper), 'the sleeper outlived the caller that was stopped')
                self.assertIsNone(self.bystander.poll())

    def test_without_proc_a_stop_signal_still_ends_the_project_command_and_what_it_started(self):
        """A Mac, as the kit sees it (no /proc to read in the caller): the same ending, by signals and groups alone."""
        proc, pidfile = self.caller('signal', no_proc=True)
        sleeper = wait_for(pidfile, proc)
        self.survivors(sleeper)
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=120)
        self.assertEqual(proc.returncode, 128 + signal.SIGTERM)
        self.assertTrue(self.gone(sleeper), 'the sleeper outlived the caller that was stopped')

    def test_an_exception_in_the_caller_waits_for_the_command_to_be_registered_even_when_that_is_late(self):
        proc, pidfile = self.caller('exception', slow_birth=True)  # the window between birth and registration is wide
        sleeper = wait_for(pidfile, proc)
        self.survivors(sleeper)
        proc.wait(timeout=120)
        self.assertEqual((self.dir / 'exception.pid.caught').read_text(), 'yes')
        self.assertTrue(self.gone(sleeper), 'the sleeper outlived the caller: the failure struck before it was listed')

    def test_without_proc_an_exception_in_the_caller_still_ends_the_command_and_what_it_started(self):
        proc, pidfile = self.caller('exception', no_proc=True)
        sleeper = wait_for(pidfile, proc)
        self.survivors(sleeper)
        proc.wait(timeout=120)
        self.assertTrue(self.gone(sleeper))

    def test_a_stop_signal_while_the_child_is_being_born_still_ends_it(self):
        proc, pidfile = self.caller('born')
        proc.wait(timeout=120)
        self.assertEqual(proc.returncode, 128 + signal.SIGHUP)
        leader = int((self.dir / 'born.pid.leader').read_text())
        self.addCleanup(lambda: os.killpg(leader, signal.SIGKILL) if common.alive(leader, True) else None)
        self.assertTrue(self.gone_group(leader), 'the command outlived the caller that was stopped as it started')
        self.assertIsNone(self.bystander.poll())

    def test_a_stop_signal_while_the_start_of_the_command_fails_still_stops_the_caller(self):
        proc, _ = self.caller('born-fails')
        proc.wait(timeout=120)
        self.assertEqual(proc.returncode, 128 + signal.SIGTERM)

    def test_an_exception_in_the_caller_ends_the_project_command_and_what_it_started(self):
        proc, pidfile = self.caller('exception')
        sleeper = wait_for(pidfile, proc)
        self.survivors(sleeper)
        proc.wait(timeout=120)
        self.assertEqual((self.dir / 'exception.pid.caught').read_text(), 'yes')  # the exception did leave the call
        self.assertTrue(self.gone(sleeper))
        self.assertIsNone(self.bystander.poll())

    def test_a_time_limit_ends_the_project_command_and_what_it_started(self):
        pidfile = self.dir / 'limit.pid'
        for limit in (1, 4, 16, 64):  # long enough for the shell to have started the sleeper, however slow this is
            pidfile.unlink(missing_ok=True)
            done = common.run(['sh', '-c', COMMAND % pidfile], timeout=limit)
            if pidfile.exists() and pidfile.read_text().strip():
                break
        self.assertEqual(done.returncode, 124)
        self.assertTrue(self.gone(int(pidfile.read_text())))
        self.assertIsNone(self.bystander.poll())

    def test_a_stop_ends_a_project_command_in_flight_and_counts_only_agents(self):
        import threading

        pidfile = self.dir / 'flight.pid'
        done = []
        t = threading.Thread(target=lambda: done.append(common.run(['sh', '-c', COMMAND % pidfile])))
        with adapters.guard(lambda _: None):
            t.start()
            sleeper = wait_for(pidfile)
            self.survivors(sleeper)
            self.assertEqual(adapters.stop_all(), 0)  # none of them an agent: the line "stopped N agents" stays true
            t.join(120)
        self.assertFalse(t.is_alive(), 'the command was left running')
        self.assertNotEqual(done[0].returncode, 0)
        self.assertTrue(self.gone(sleeper))
        self.assertFalse(adapters.COMMANDS)

    def test_a_stop_that_takes_its_list_before_a_command_is_registered_still_ends_it(self):
        import threading

        pidfile = self.dir / 'late.pid'
        started, stopped, done, real = threading.Event(), threading.Event(), [], adapters.CommandPopen

        def popen(*a, **k):  # the child exists and runs; the worker has not yet put it on the list the stop reads
            child = real(*a, **k)
            self.addCleanup(lambda: os.killpg(child.pid, signal.SIGKILL) if common.alive(child.pid, True) else None)
            started.set()
            stopped.wait(60)
            return child

        t = threading.Thread(target=lambda: done.append(common.run(['sh', '-c', COMMAND % pidfile])))
        with mock.patch.object(adapters, 'CommandPopen', popen), adapters.guard(lambda _: None):
            t.start()
            self.assertTrue(started.wait(60))
            self.assertEqual(adapters.stop_all(), 0)  # the list was empty
            stopped.set()
            t.join(20)
        self.assertFalse(t.is_alive(), 'the command was left running')
        self.assertNotEqual(done[0].returncode, 0)
        self.assertFalse(adapters.COMMANDS)

    def test_a_project_command_is_not_written_down_for_the_next_runner_as_an_agent_is(self):
        from unittest import mock

        from sfk import leftovers

        with mock.patch.object(leftovers, 'record') as written:
            common.run(['sh', '-c', 'true'])
            self.assertEqual(written.call_count, 0)  # a git command in a tick is not an agent to end after a crash
            adapters.run_tracked(['sh', '-c', 'true'])
            self.assertEqual(written.call_count, 1)  # an agent's command is

    @unittest.skipUnless(Path('/proc/self/stat').exists(), 'what a zombie is to `alive` is read from /proc')
    def test_a_process_that_only_waits_to_be_collected_is_not_alive(self):
        pid = os.fork()
        if pid == 0:  # a child in a group of its own that ends at once and is not collected: a zombie
            os.setsid()
            os._exit(0)
        self.addCleanup(os.waitpid, pid, 0)
        self.until_zombie(pid)  # it has ended and is waiting: signals still reach it, but nothing runs
        os.kill(pid, 0)
        self.assertFalse(common.alive(pid))
        self.assertFalse(common.alive(pid, True))
        self.assertTrue(common.alive(os.getpid()))
        self.assertTrue(common.alive(os.getpgrp(), True))

    def test_where_there_is_no_proc_the_answer_is_the_signals(self):
        """A Mac has no /proc: a running process is alive, a gone one is not, and one that only waits to be collected
        counts as alive (as the signal says; the stop still ends and collects it)."""
        child = subprocess.Popen(['true'])
        self.addCleanup(child.wait)
        self.until_zombie(child.pid)
        if Path('/proc/self/stat').exists():
            self.assertFalse(common.alive(child.pid))  # with /proc: ended
        with mock.patch.object(common.os, 'listdir', side_effect=FileNotFoundError):
            self.assertTrue(common.alive(os.getpid()))
            self.assertTrue(common.alive(os.getpgrp(), True))
            self.assertTrue(common.alive(child.pid))  # the signal cannot tell a collected from a waiting one
            child.wait()
            self.assertFalse(common.alive(child.pid))  # gone once collected

    def test_a_process_made_after_the_scan_is_still_alive(self):
        """The signal says a member is there; a scan of /proc that sees none of the group (the member was made after
        its list was taken) is not "they all ended", and must not let a stop go on while the child is running."""
        from unittest import mock

        with mock.patch.object(os, 'listdir', lambda path: []):
            self.assertTrue(common.alive(os.getpid()))
            self.assertTrue(common.alive(os.getpgrp(), True))

    def test_the_output_and_the_exit_code_are_what_they_were(self):
        done = common.run(['sh', '-c', 'echo out; echo err >&2; exit 3'])
        self.assertEqual((done.returncode, done.stdout, done.stderr), (3, 'out\n', 'err\n'))
        self.assertEqual(common.run(['no-such-command-here']).returncode, 127)
        self.assertEqual(common.run(['cat'], stdin='fed').stdout, 'fed')


class NoWaitHoldsASignal(unittest.TestCase):
    """A wait with no time limit never blocks in the system's wait. Python acts on a signal only between its own steps,
    and a wait in the system that began just after a signal came holds it until the command ends: the caller's stop or
    exception then waits for as long as the command runs (seen on a hosted runner, and made certain by delaying the
    system's wait). So the kit never asks for a wait without a limit, for a command or for an agent's turn."""

    def untimed_waits(self, call):
        seen, real = [], subprocess.Popen.wait

        def wait(proc, timeout=None):
            seen.append(timeout)
            return real(proc, timeout)

        with mock.patch.object(subprocess.Popen, 'wait', wait):
            result = call()
        return seen.count(None), result

    def test_a_project_command_with_no_time_limit(self):
        untimed, r = self.untimed_waits(lambda: common.run(['sh', '-c', 'sleep 0.3; echo done; exit 3'], timeout=None))
        self.assertEqual(untimed, 0)
        self.assertEqual((r.returncode, r.stdout), (3, 'done\n'))  # the command's own ending, as before

    def test_an_agent_turn_with_no_time_limit(self):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(work), True)
        agent = 'import sys, time; time.sleep(0.3); print("done"); sys.exit(3)'
        command = [sys.executable, '-c', agent, '{prompt}']
        rt = adapters.for_model({'family': 'scripted', 'runtime': 'other', 'command': command, 'prompt': 'arg'})
        env = {'PATH': os.environ['PATH']}
        untimed, r = self.untimed_waits(lambda: rt.run('go', str(work), env, {}, timeout=None))
        self.assertEqual(untimed, 0)
        self.assertEqual((r.returncode, r.stdout.strip()), (3, 'done'))

    def test_the_runner_own_waits_are_not_touched(self):
        """A test that replaces `time.sleep` to count the runner's waits sees only them, not the kit's look at a
        command."""
        with mock.patch('time.sleep', side_effect=AssertionError('the wait for a command slept through time.sleep')):
            self.assertEqual(common.run(['sh', '-c', 'sleep 0.2'], timeout=None).returncode, 0)

    def test_the_pause_works_where_select_takes_only_sockets(self):
        """Windows: `select` with no sockets is an error there, so the pause is not a `select`."""
        with mock.patch('select.select', side_effect=OSError(22, 'select on Windows takes sockets only')):
            self.assertEqual(common.run(['sh', '-c', 'sleep 0.2'], timeout=None).returncode, 0)


if __name__ == '__main__':
    unittest.main()
