"""0.9.2, native Windows (KI-39), piece 5: the process trees of the kit's children (`hostos.procs`). The POSIX side is
tried for real; the Windows side is tried through a stand-in for `kernel32` that records what it is asked, since only a
Windows run can try the real one (the CI job's). Also: a test server is no agent, a live codemap build survives the
clean-up of the stale ones, and the timer of the guard is the one `procs` gives."""

import contextlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap import store
from freshstart import timing
from hostos import host, procs

from helpers import posix_only
from sfk import adapters, leftovers, servers
from sfk.common import FactoryError


class Kernel:
    """The few `kernel32` calls the module makes, recording each; `code` is a process's exit code (259: running)."""

    def __init__(self, code=procs.STILL_ACTIVE, opens=True, error=0, active=1, assigns=True):
        self.calls, self.code, self.opens, self.error, self.active, self.assigns = (
            [],
            code,
            opens,
            error,
            active,
            assigns,
        )

    def CreateJobObjectW(self, *a):
        self.calls.append(('job',))
        return 77

    def SetInformationJobObject(self, job, kind, info, size):
        self.calls.append(('limit', job, kind, info._obj.Basic.LimitFlags))
        return 1

    def AssignProcessToJobObject(self, job, handle):
        self.calls.append(('assign', job, handle))
        return int(self.assigns)

    def QueryInformationJobObject(self, job, kind, info, size, back):
        self.calls.append(('count', job, kind))
        info._obj.Active = self.active
        return 1

    def TerminateJobObject(self, job, code):
        self.calls.append(('terminate', job, code))
        return 1

    def OpenProcess(self, access, inherit, pid):
        self.calls.append(('open', access, pid))
        return 5 if self.opens else 0

    def GetExitCodeProcess(self, handle, out):
        out._obj.value = self.code
        return 1

    def GetProcessTimes(self, handle, *times):
        times[0]._obj.value = 1234
        return 1

    def GetLastError(self):
        return self.error

    def CloseHandle(self, handle):
        self.calls.append(('close', handle))


@contextlib.contextmanager
def on_windows(kernel):
    """The host is Windows (through the one seam) and `kernel32` is the stand-in; `os.kill` must not be asked at all."""

    def never(*a):
        raise AssertionError('os.kill is no test of a process on Windows: %r' % (a,))

    with (
        mock.patch.object(host, 'is_windows', lambda: True),
        mock.patch.object(procs, 'kernel', lambda: kernel),
        mock.patch.object(os, 'kill', never),
        mock.patch.dict(procs.JOBS, clear=True),
    ):
        yield


@posix_only('process groups and signals of a POSIX computer')
class OnThisComputer(unittest.TestCase):
    def test_a_child_leads_a_group_of_its_own_and_the_group_ends_by_the_term_then_the_kill(self):
        self.assertEqual(procs.new_group(), {'start_new_session': True})
        proc = adapters.spawn([sys.executable, '-c', 'import time; time.sleep(60)'], record=False)
        self.addCleanup(adapters.stop_proc, proc, 0.0)
        self.assertTrue(procs.alive(proc.pid, True))
        self.assertEqual(os.getpgid(proc.pid), proc.pid)
        procs.stop(proc.pid)
        proc.wait(timeout=10)
        self.assertFalse(procs.alive(proc.pid, True))
        with self.assertRaises(ProcessLookupError):
            procs.stop(proc.pid, hard=True)

    def test_the_stop_signals_are_the_interrupt_the_terminate_and_the_hang_up(self):
        self.assertEqual(procs.STOPS, (signal.SIGINT, signal.SIGTERM, signal.SIGHUP))
        self.assertEqual(procs.HANGUP, signal.SIGHUP)
        self.assertIsNone(procs.started(os.getpid()))  # a POSIX computer reads the start from /proc or ps
        procs.release(os.getpid())  # nothing was held: nothing happens
        procs.adopt(mock.Mock())  # no job on a POSIX computer

    def test_a_process_that_has_ended_is_not_there_and_this_one_is(self):
        self.assertTrue(procs.alive(os.getpid()))
        child = subprocess.Popen([sys.executable, '-c', 'pass'])
        child.wait()
        self.assertFalse(procs.alive(child.pid))


class OnWindows(unittest.TestCase):
    def test_a_child_leads_a_group_of_its_own_by_the_creation_flag(self):
        with on_windows(Kernel()):
            self.assertEqual(procs.new_group(), {'creationflags': procs.NEW_GROUP})

    def test_a_child_is_put_in_a_job_that_ends_with_the_runner(self):
        kernel = Kernel()
        with on_windows(kernel):
            procs.adopt(mock.Mock(pid=41, _handle=900))
            self.assertEqual(procs.JOBS, {41: 77})
        self.assertIn(('limit', 77, procs.LIMITS, procs.KILL_ON_CLOSE), kernel.calls)
        self.assertIn(('assign', 77, 900), kernel.calls)

    def test_a_job_that_cannot_hold_the_child_is_closed_and_the_child_runs_without_one(self):
        kernel = Kernel(assigns=False)
        with on_windows(kernel):
            procs.adopt(mock.Mock(pid=41, _handle=900))
            self.assertEqual(procs.JOBS, {})
        self.assertIn(('close', 77), kernel.calls)

    def test_the_soft_end_is_the_break_key_and_the_hard_end_is_the_end_of_the_job(self):
        kernel, sent = Kernel(), []
        with on_windows(kernel), mock.patch.object(signal, 'CTRL_BREAK_EVENT', 1, create=True):
            with mock.patch.object(os, 'kill', lambda pid, sig: sent.append((pid, sig))):
                procs.JOBS[41] = 77
                procs.stop(41)
                procs.stop(41, hard=True)
        self.assertEqual(sent, [(41, 1)])
        self.assertIn(('terminate', 77, 1), kernel.calls)

    def test_an_end_asked_of_a_process_that_is_gone_is_the_error_a_signal_gives(self):
        with on_windows(Kernel(code=1)):
            for hard in (False, True):
                with self.assertRaises(ProcessLookupError):
                    procs.stop(41, hard)

    def test_a_process_is_there_by_its_exit_code_and_never_by_a_signal(self):
        with on_windows(Kernel()):
            self.assertTrue(procs.alive(41))
        with on_windows(Kernel(code=0)):
            self.assertFalse(procs.alive(41))
        with on_windows(Kernel(opens=False, error=procs.ERROR_ACCESS_DENIED)):
            self.assertTrue(procs.alive(41))  # one that is another user's is there
        with on_windows(Kernel(opens=False, error=87)):
            self.assertFalse(procs.alive(41))

    def test_a_group_is_there_while_its_job_has_a_running_process(self):
        with on_windows(Kernel(active=2)):
            procs.JOBS[41] = 77
            self.assertTrue(procs.alive(41, True))
        with on_windows(Kernel(active=0, code=0)):
            procs.JOBS[41] = 77
            self.assertFalse(procs.alive(41, True))
        with on_windows(Kernel(code=0)):
            self.assertFalse(procs.alive(41, True))  # no job known: the process alone

    def test_the_job_is_let_go_when_the_child_is_done_with(self):
        kernel = Kernel()
        with on_windows(kernel):
            procs.JOBS[41] = 77
            procs.release(41)
            self.assertEqual(procs.JOBS, {})
        self.assertIn(('close', 77), kernel.calls)

    def test_the_start_of_a_process_is_the_time_windows_gives(self):
        kernel = Kernel()
        with on_windows(kernel):
            self.assertEqual(procs.started(41), '1234')
            self.assertEqual(leftovers.start_mark(41), '1234')
        with on_windows(Kernel(opens=False)):
            self.assertEqual(procs.started(41), '')


@posix_only('a terminate signal handler')
class TheEndComesInTwoSteps(unittest.TestCase):
    def test_the_terminate_goes_before_the_kill_and_a_corrupt_number_is_no_process(self):
        from sfk import halts

        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        mark = os.path.join(tmp, 'said')
        code = (
            'import signal, sys, time\n'
            'signal.signal(signal.SIGTERM, lambda *a: (open(%r, "w").write("term"), sys.exit(0)))\n'
            'print("up", flush=True)\n'
            'time.sleep(60)\n' % mark
        )
        proc = adapters.spawn([sys.executable, '-c', code], record=False, stdout=subprocess.PIPE)
        proc.stdout.readline()  # the handler is set
        adapters.stop_proc(proc, 5.0)
        proc.stdout.close()
        self.assertEqual(Path(mark).read_text(), 'term')  # a kill first would have left no word
        self.assertFalse(halts.alive(2**70))
        self.assertFalse(halts.alive(-5))
        self.assertTrue(halts.alive(os.getpid()))


class EveryChildOfTheKitIsInItsJob(unittest.TestCase):
    def test_a_child_is_adopted_when_it_starts_and_let_go_when_it_is_stopped(self):
        with mock.patch.object(procs, 'adopt') as adopt, mock.patch.object(procs, 'release') as release:
            proc = adapters.spawn([sys.executable, '-c', 'pass'], record=False)
            adopt.assert_called_once_with(proc)
            adapters.stop_proc(proc, 0.0)
            release.assert_called_once_with(proc.pid)


class AServerIsNoAgent(unittest.TestCase):
    @posix_only('a real POSIX start of a child')
    def test_a_test_server_starts_where_no_agent_does(self):
        with (
            mock.patch.object(host, 'is_windows', lambda: True),
            mock.patch.object(procs, 'new_group', lambda: {'start_new_session': True}),
            mock.patch.object(procs, 'adopt', lambda proc: None),
        ):
            proc = adapters.spawn([sys.executable, '-c', 'pass'], record=True, agent=False)
            self.addCleanup(adapters.stop_proc, proc, 0.0)
            with self.assertRaises(FactoryError):  # the default is an agent: refused
                adapters.spawn([sys.executable, '-c', 'pass'])

    def test_the_server_the_kit_starts_is_asked_for_as_no_agent(self):
        seen = {}

        def spawn(cmd, **kw):
            seen.update(kw)
            raise OSError('not started')

        with mock.patch.object(adapters, 'spawn', spawn), self.assertRaises(OSError):
            servers.start_one('api', {'start': 'true'}, tempfile.gettempdir())
        self.assertIs(seen.get('agent'), False)
        self.assertTrue(seen['stdout'].closed)  # a start that cannot begin leaves no open log (Windows showed it)


class ALiveBuildIsNotPruned(unittest.TestCase):
    def test_a_build_folder_a_live_build_holds_survives_the_clean_up_and_a_stale_one_does_not(self):
        where = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, where, ignore_errors=True)
        live, stale = os.path.join(where, '.tmp-live'), os.path.join(where, '.tmp-stale')
        os.mkdir(live)
        os.mkdir(stale)
        held = store.hold(live)
        store.prune_stale(where)
        self.assertTrue(os.path.isdir(live))
        self.assertFalse(os.path.exists(stale))
        held.close()
        store.prune_stale(where)
        self.assertFalse(os.path.exists(live))


class TheGuardTimerIsProcs(unittest.TestCase):
    def test_the_timer_calls_back_and_can_be_cancelled_in_any_thread(self):
        fired = threading.Event()
        out = []

        def run():
            cancel = procs.timer(0.05, lambda *_: fired.set())
            out.append(cancel)

        t = threading.Thread(target=run)  # not the main thread: the watchdog
        t.start()
        t.join()
        self.assertTrue(fired.wait(5))
        stopped = threading.Event()
        threading.Thread(target=lambda: procs.timer(0.3, lambda *_: stopped.set())()).start()
        time.sleep(0.6)
        self.assertFalse(stopped.is_set())

    def test_the_guard_asks_procs_for_its_timer(self):
        with mock.patch.object(procs, 'timer', lambda s, f: ('timer', s)) as _:
            self.assertEqual(timing.start(7), ('timer', 7))


class NothingElseAsksTheProcessWithASignalZero(unittest.TestCase):
    def test_no_file_outside_hostos_tests_a_process_with_a_signal(self):
        import re

        bad = []
        for p in Path(_paths.__file__).resolve().parent.parent.joinpath('scripts').rglob('*.py'):
            if 'hostos' in p.parts:
                continue
            text = p.read_text(encoding='utf-8')
            for i, line in enumerate(text.splitlines(), 1):
                if (
                    re.search(r'os\.kill(?:pg)?\([^)]*,\s*(?:0|signal\.SIG(?:KILL|TERM))\)', line)
                    and 'getpid' not in line
                ):
                    bad.append('%s:%d' % (p.name, i))
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
