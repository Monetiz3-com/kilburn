"""hostos.procs: the process trees of the kit's children. A POSIX child leads a process group, ended by a signal. A
Windows child leads a process group (the break key reaches it) and belongs, with all it starts, to a Job Object that
ends the tree when the job closes, the runner's end included. `os.kill(pid, 0)` ends a process on Windows, so every
"is it there" goes through `alive`. The Windows calls (`ctypes`) run only on a Windows host; tests stand in for them."""

import os
import signal
import threading

from . import host

ERROR_ACCESS_DENIED = 5
STILL_ACTIVE = 259
QUERY = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
KILL_ON_CLOSE = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
LIMITS, ACCOUNTING = 9, 1  # JobObjectExtendedLimitInformation, JobObjectBasicAccountingInformation
NEW_GROUP = 0x200  # CREATE_NEW_PROCESS_GROUP

# The signals that stop the runner: interrupt and terminate, the hang-up (the break key where there is none).
HANGUP = getattr(signal, 'SIGHUP', None) or getattr(signal, 'SIGBREAK', None)
STOPS = tuple(dict.fromkeys(x for x in (signal.SIGINT, signal.SIGTERM, HANGUP) if x is not None))
JOBS = {}  # pid -> the Job Object handle, on Windows


def new_group():
    """The arguments that start a child as the leader of a group of its own."""
    return {'creationflags': NEW_GROUP} if host.is_windows() else {'start_new_session': True}


def kernel():
    """`kernel32` (the one place it is loaded)."""
    import ctypes

    return ctypes.windll.kernel32


def _structs():
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                    ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                    ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD),
                    ('SchedulingClass', wintypes.DWORD)]  # fmt: skip

    class Io(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ('r', 'w', 'o', 'rb', 'wb', 'ob')]

    class Extended(ctypes.Structure):
        _fields_ = [('Basic', Basic), ('Io', Io), ('ProcessMemoryLimit', ctypes.c_size_t),
                    ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                    ('PeakJobMemoryUsed', ctypes.c_size_t)]  # fmt: skip

    class Accounting(ctypes.Structure):
        _fields_ = [('Times', ctypes.c_int64 * 4), ('Faults', wintypes.DWORD), ('Total', wintypes.DWORD),
                    ('Active', wintypes.DWORD), ('Terminated', wintypes.DWORD)]  # fmt: skip

    return Extended, Accounting


def adopt(proc):
    """Put a child just started into a Job Object that ends with the runner (Windows only)."""
    if not host.is_windows():
        return
    import ctypes

    k32, (extended, _) = kernel(), _structs()
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return
    info = extended()
    info.Basic.LimitFlags = KILL_ON_CLOSE
    limited = k32.SetInformationJobObject(job, LIMITS, ctypes.byref(info), ctypes.sizeof(info))
    if limited and k32.AssignProcessToJobObject(job, int(proc._handle)):
        JOBS[proc.pid] = job
    else:
        k32.CloseHandle(job)


def _count(job):
    """How many processes of a job still run (-1 when that cannot be told)."""
    import ctypes

    info = _structs()[1]()
    ok = kernel().QueryInformationJobObject(job, ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None)
    return info.Active if ok else -1


def _running(pid):
    """Windows: does the process run?"""
    import ctypes

    k32 = kernel()
    handle = k32.OpenProcess(QUERY, False, pid)
    if not handle:
        return k32.GetLastError() == ERROR_ACCESS_DENIED  # one we may not open is there
    try:
        code = ctypes.c_ulong()
        return not k32.GetExitCodeProcess(handle, ctypes.byref(code)) or code.value == STILL_ACTIVE
    finally:
        k32.CloseHandle(handle)


def alive(pid, group=False):
    """Is the process (or, with `group`, any of its group, on Windows its job) still there? One we may not signal is.
    A zombie (ended, waiting to be collected) is not: nothing collects the orphans in a container's first process."""
    if host.is_windows():
        job = JOBS.get(pid)
        n = _count(job) if group and job is not None else -1
        return n > 0 if n >= 0 else _running(pid)
    try:
        (os.killpg if group else os.kill)(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError, ValueError):
        return True
    try:  # Linux: look at who is left; elsewhere the signal's answer stands
        states = []  # of the members seen
        for name in filter(str.isdigit, os.listdir('/proc')):
            try:
                with open('/proc/%s/stat' % name) as f:
                    rest = f.read().rpartition(')')[2].split()
            except OSError:
                continue
            if int(rest[2]) == pid if group else int(name) == pid:
                states.append(rest[0])
        return not states or any(x != 'Z' for x in states)  # none seen: one made after the scan; all zombies: ended
    except OSError:
        return True


def stop(pid, hard=False):
    """Ask the group of child `pid` to end (`hard`: at once); ProcessLookupError or PermissionError as a signal does."""
    if not host.is_windows():
        os.killpg(pid, signal.SIGKILL if hard else signal.SIGTERM)
        return
    job = JOBS.get(pid)
    if hard:
        if job is None or not kernel().TerminateJobObject(job, 1):
            if not _running(pid):
                raise ProcessLookupError(pid)
            os.kill(pid, 1)  # no job: the process alone (an exit code, on Windows)
        return
    if not _running(pid):
        raise ProcessLookupError(pid)
    try:
        os.kill(pid, signal.CTRL_BREAK_EVENT)
    except OSError:
        pass  # a child that has no console to break: the hard end comes after the grace


def release(pid):
    """Let go of the child's job when the child is done with."""
    job = JOBS.pop(pid, None)
    if job is not None:
        kernel().CloseHandle(job)


def started(pid):
    """When the process started, as Windows says it ('' if gone); None on POSIX."""
    if not host.is_windows():
        return None
    import ctypes

    k32, times = kernel(), [ctypes.c_uint64() for _ in range(4)]
    handle = k32.OpenProcess(QUERY, False, pid)
    if not handle:
        return ''
    try:
        ok = k32.GetProcessTimes(handle, *(ctypes.byref(t) for t in times))
        return str(times[0].value) if ok else ''
    finally:
        k32.CloseHandle(handle)


def timer(seconds, then):
    """Call `then` after `seconds`; returns what cancels it (an alarm signal in the main thread, else a thread)."""
    if hasattr(signal, 'setitimer') and threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGALRM, then)
        signal.setitimer(signal.ITIMER_REAL, seconds)
        return lambda: signal.setitimer(signal.ITIMER_REAL, 0)
    watch = threading.Timer(seconds, then)
    watch.daemon = True
    watch.start()
    return watch.cancel
