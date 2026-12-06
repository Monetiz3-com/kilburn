"""Runtime adapters: the one interface through which the runner starts an agent's command, checks that it
is alive, stops it and reads how it ended. The core calls nothing else, so a new runtime is a config entry (or one
`register` call from outside the core), never a change to the runner.

Interface (every adapter, see `Adapter`):

- `start(prompt, cwd, env)` starts the agent in `cwd` with exactly `env` and the prompt, and returns a handle;
- `stop(handle, grace)` ends the agent and every process left in its process group (terminate, then kill after
  `grace` seconds); `wait` does the same at the end of every turn;
- `wait(handle, timeout)` returns a `subprocess.CompletedProcess`; a timeout stops the agent and returns code 124,
  a missing command returns 127;
- `run(prompt, cwd, env, timeout)` is `start` then `wait`;
- `pretool_hook` says whether the kit counts this runtime as guarded by its pre-tool hook: true only once a real run
  has shown the hook working (docs/CODEX.md). `hook_via` says how the kit wires it ('settings': a flag of the command;
  'folder': the hook's files in the run's own tool folder; '': not at all); `hook_state()` names the three states.

Built in: `claude-code` and `codex` (prompt on stdin), and `command`, a declarative runtime for any other CLI:
`{"runtime": "command", "command": [...], "prompt": "stdin" | "arg" | "file"}`, where `arg` puts the prompt in place
of a `{prompt}` item and `file` writes it to a private file named by a `{prompt_file}` item. The conformance tests in
tests/test_adapters.py run against every registered runtime and a scripted third one.
"""

import contextlib
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from subprocess import Popen as CommandPopen  # the project's own commands are born here, not as agents

from hostos import procs, refusal

from . import leftovers
from .common import FactoryError

PROMPT_MODES = ('stdin', 'arg', 'file')

# Every agent process started and not yet ended, each the leader of a process group of its own (start_new_session), so
# the terminal's interrupt never reaches it: `guard` stops them all when the runner is interrupted or terminated.
LIVE = set()
COMMANDS = set()  # the project's own commands (git, a test run) in flight: ended on a stop too, but not agents
ON_STOP = {}  # name -> a function that ends something the process group does not hold: a container, by its name
_LOCK = threading.Lock()
_STOPPING = threading.Event()
_SPAWNING, _DEFERRED = (
    [0],
    [],
)  # a stop signal that lands while the main thread starts a child waits until it is registered


def spawn(cmd, record=True, agent=True, **kw):
    """Start a process in a group of its own and register it for `stop_all`. An agent (`record`) is also written down
    for the next runner to end, and nothing of it starts once the runner is stopping; a command of the project's (git,
    a test run) is only registered, so it ends with its caller. A server of a test run (`agent` false) is written down
    like an agent but is none: it is not refused where no agent starts."""
    if record and agent and (why := refusal.agents_refused()):  # belt and braces: `sandbox.require` is the first guard
        raise FactoryError(why)
    if record and _STOPPING.is_set():
        raise FactoryError('the runner is stopping: no agent starts')
    born = subprocess.Popen if record else CommandPopen  # an agent is born through `subprocess` here (test_real_guard)
    before_stop = not _STOPPING.is_set()  # a command that began after the stop is a clean-up (rm -f of a container)
    main = threading.current_thread() is threading.main_thread()
    _SPAWNING[0] += main
    try:
        proc = born(cmd, **procs.new_group(), **kw)
        procs.adopt(proc)
        with _LOCK:
            (LIVE if record else COMMANDS).add(proc)
    finally:
        _SPAWNING[0] -= main
        if _DEFERRED and not _SPAWNING[0]:
            _DEFERRED.pop()()  # the stop signal that came while the child was being born (or failed to be): now
    if record:
        leftovers.record('group', proc.pid)  # a runner that dies leaves this for the next one to end
    if before_stop and _STOPPING.is_set():  # the stop took its list before this child was on it: end it here
        stop_proc(proc, 0.0)
    return proc


_NEVER = threading.Event()  # never set: `wait_heeding` pauses on it


def wait_heeding(proc, timeout=None):
    """`proc.wait(timeout)` that acts on a signal while it waits. With no time limit, `Popen.wait` blocks in the
    system's own wait, and a signal that comes in the instant before that wait begins is noted by Python and acted on
    only when the command ends: a stop, or a caller's exception, held for as long as the command runs. So a wait with
    no limit looks at the command at most every twentieth of a second, between pauses that a signal cuts short (a
    wait on an event nobody sets: on every system, and not `time.sleep`, which tests of the runner's own waits
    replace). A timed wait already polls."""
    if timeout is not None:
        return proc.wait(timeout)
    pause = 0.0005
    while proc.poll() is None:
        _NEVER.wait(pause)
        pause = min(pause * 2, 0.05)
    return proc.returncode


def stop_proc(proc, grace=5.0):
    """End the process and every process left in its group: terminate, then kill what is still there after `grace`
    seconds, whether or not the leader has exited."""
    for hard, wait in ((False, grace), (True, 5.0)):
        if not procs.alive(proc.pid, True):
            break
        try:
            procs.stop(proc.pid, hard)
        except (ProcessLookupError, PermissionError):
            break
        end = time.monotonic() + wait
        while time.monotonic() < end:
            proc.poll()  # reap the leader, so only live members keep the group
            if not procs.alive(proc.pid, True):
                break
            time.sleep(0.05)
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        pass
    with _LOCK:
        LIVE.discard(proc)
        COMMANDS.discard(proc)
    procs.release(proc.pid)
    leftovers.forget('group', proc.pid)


def run_tracked(cmd, cwd=None, env=None, stdin=None, timeout=None, record=True):
    """`common.run`: a command in a group of its own, registered for `stop_all`, and ended with its whole group however
    it is left: on a timeout (code 124), on an exception or a stop signal in its caller, and when it returns."""
    # files, not pipes: a helper the command left running holds a pipe open, and a read of it would wait for the helper
    with contextlib.ExitStack() as files:
        out, err, feed = (files.enter_context(tempfile.TemporaryFile('w+', errors='replace')) for _ in range(3))
        feed.write(stdin or '')
        feed.seek(0)
        try:
            proc = spawn(cmd, record, cwd=cwd, env=env, stdin=feed if stdin is not None else subprocess.DEVNULL,
                         stdout=out, stderr=err)  # fmt: skip
        except (FileNotFoundError, PermissionError) as e:  # a PATH folder the user cannot search: told, no traceback
            code = 126 if isinstance(e, PermissionError) and '/' in cmd[0] else 127  # a program by path that cannot run
            what = ('command not found', 'cannot be run')[code == 126]
            return subprocess.CompletedProcess(cmd, code, '', '%s: %s (%s)' % (cmd[0], what, e.strerror))
        late = ''
        try:
            wait_heeding(proc, timeout)
        except subprocess.TimeoutExpired:
            late = 'timed out after %ss' % timeout
        finally:
            stop_proc(proc, 2.0)  # the command returned: whatever it left running in its group ends with it
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(cmd, 124 if late else proc.returncode, out.read(), err.read() + late)


def stopping():
    """True while the runner is being stopped: a run that ends then ended because of that, not of the task."""
    return _STOPPING.is_set()


def stop_all(grace=3.0):
    """Stop every agent still running, all groups at once; returns how many there were."""
    _STOPPING.set()
    with _LOCK:
        procs, hooks, agents = list(LIVE) + list(COMMANDS), list(ON_STOP.values()), len(LIVE)
    for hook in hooks:  # killing a container's client ends the client, not always the container
        hook()
    threads = [threading.Thread(target=stop_proc, args=(p, grace)) for p in procs]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return agents


def plain_signals():
    """The first thing a helper process the kit forks does (a pool's `initializer`): the default ending on an interrupt
    or a terminate signal, as in any process, instead of the stop handler it inherited from the kit, which a pool's
    own ending would otherwise run in each helper (a traceback each, and a helper that never ends)."""
    for num in procs.STOPS:
        signal.signal(num, signal.SIG_DFL)


class guard:
    """While the runner works, an interrupt (Ctrl-C) or the terminate signal stops every agent it started, by process
    group, says so in one line and ends the runner; a second one kills them at once instead of waiting. Only the main
    thread can hold signal handlers; anywhere else this does nothing."""

    def __init__(self, say=None, also=()):
        self.say = say or (lambda line: print(line, file=sys.stderr, flush=True))
        self.pid, self.old, self.also = (
            os.getpid(),
            {},
            tuple(also),
        )  # `also`: more signals to stop on (set-up's owner may close the terminal)

    def _handle(self, num, _frame):
        if os.getpid() != self.pid:  # a helper this process forked (a pool's reader): it simply ends, as by default
            signal.signal(num, signal.SIG_DFL)
            os.kill(os.getpid(), num)
            return
        if _SPAWNING[0]:  # a child is being born: until it is registered there is nothing to stop it by
            _DEFERRED.append(lambda: self._handle(num, _frame))
            return
        if _STOPPING.is_set():  # a second one: do not wait for the grace period
            with _LOCK:
                for p in list(LIVE) + list(COMMANDS):
                    try:
                        procs.stop(p.pid, True)
                    except (ProcessLookupError, PermissionError):
                        pass
            return
        n = stop_all()
        self.say('stopped %d agent(s) (process groups ended) on %s' % (n, signal.Signals(num).name))
        raise SystemExit(128 + num)

    def __enter__(self):
        _STOPPING.clear()
        self.pid = os.getpid()  # only this process stops the agents; a forked helper inherits the handler, not the job
        if threading.current_thread() is threading.main_thread():
            stops = (signal.SIGINT, signal.SIGTERM) + self.also
            for num in stops:
                self.old[num] = signal.signal(num, self._handle)
            if hasattr(signal, 'pthread_sigmask'):  # a parent may have started this process with a stop held back: a
                signal.pthread_sigmask(signal.SIG_UNBLOCK, stops)  # handler that cannot fire would never stop anything
        return self

    def __exit__(self, *a):
        for num, old in self.old.items():
            signal.signal(num, old)
        _STOPPING.clear()


_STOPS = procs.STOPS
_HELD = {}  # thread id -> the signal mask before that thread's fork


def _guarded():
    return [n for n in _STOPS if isinstance(getattr(signal.getsignal(n), '__self__', None), guard)]


def _hold_before_fork():
    """While the kit's stop handler is set, a fork holds the stop signals back: one sent to the new child before it
    drops that handler would be caught by it and then lost (Python drops a caught signal once its handler is the
    default), and the child would wait for ever while its pool waited on it."""
    if _guarded() and hasattr(signal, 'pthread_sigmask'):
        _HELD[threading.get_ident()] = signal.pthread_sigmask(signal.SIG_BLOCK, _STOPS)


def _release_in_parent():
    old = _HELD.pop(threading.get_ident(), None)
    if old is not None:
        signal.pthread_sigmask(signal.SIG_SETMASK, old)


def _plain_in_child():
    """In each child the kit forks, at once: an interrupt or terminate signal ends it by default, and one sent while
    the fork held them back is then delivered, so it ends the child instead of being lost."""
    for num in _guarded():
        try:
            signal.signal(num, signal.SIG_DFL)
        except ValueError:  # not the thread that may hold handlers: nothing to reset there
            pass
    _release_in_parent()


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(before=_hold_before_fork, after_in_parent=_release_in_parent, after_in_child=_plain_in_child)


class Handle:
    """One running agent: its process and the private files holding its prompt and output."""

    def __init__(self, proc, files, cmd):
        self.proc, self.files, self.cmd = proc, files, cmd
        self.code = None  # set when the process could not start (127) or was stopped on a timeout (124)

    def cleanup(self):
        for f in self.files:
            try:
                f.close()
            except OSError:
                pass
            try:
                os.unlink(f.name)
            except OSError:
                pass
        self.files = []


class Adapter:
    """A runtime that takes its prompt on stdin, in an argument or in a file. Subclasses set `name`,
    `default_command`, `prompt_mode` and `pretool_hook`; `command(model)` may be overridden."""

    name = 'command'
    default_command = None
    prompt_mode = 'stdin'
    pretool_hook = False
    hook_via = ''
    providers = ()  # the model providers its calls go to (the relay signs for no other: `relay.run_providers`)

    def hook_state(self):
        """'proven' (shown on a real run), 'standin' (wired, shown with a stand-in only) or 'none'."""
        return 'proven' if self.pretool_hook else 'standin' if self.hook_via else 'none'

    model_flag = None  # how a model is chosen, with `{model}` for its name; the settings may give their own
    model_after = None  # the word the flag goes after, when it is not the command's first item (codex: exec)
    # The tool's own subscription sign-in, for a container (sandbox.py): the file's name, the folder it lives in (and
    # the variable that moves that folder), what the tool needs besides it, the hosts the tool talks to, and a
    # variable that holds the same sign-in where the system keychain does (a Mac). None: no sign-in known here.
    signin_file = None
    signin_dir = None
    signin_dir_env = None
    signin_stub = {}
    signin_hosts = ()
    signin_token_env = None
    answered = r'(?i)\bok\b'  # what a reply to doctor's "Reply with the word ok." looks like in the tool's output

    def __init__(self, model=None):
        model = model or {}
        self.model = model
        cmd = model.get('command') or self.default_command
        if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd):
            raise FactoryError('runtime %s needs models.<side>.command as a non-empty list of strings' % self.name)
        mode = model.get('prompt', self.prompt_mode)
        if mode not in PROMPT_MODES:
            raise FactoryError(
                'runtime %s: prompt must be one of %s, not %r' % (self.name, ', '.join(PROMPT_MODES), mode)
            )
        if mode == 'arg' and '{prompt}' not in cmd:
            raise FactoryError('runtime %s: prompt "arg" needs a "{prompt}" item in the command' % self.name)
        if mode == 'file' and not any('{prompt_file}' in x for x in cmd):
            raise FactoryError('runtime %s: prompt "file" needs "{prompt_file}" in the command' % self.name)
        self.cmd, self.mode = self.with_model(list(cmd), model.get('model')), mode

    def with_model(self, cmd, name):
        """`cmd` with the model the job names; with no name, the tool's own default is left alone."""
        if not name:
            return cmd
        flag = self.model.get('model_flag') or self.model_flag
        if not flag or not all(isinstance(x, str) for x in flag):
            raise FactoryError(
                'runtime %s has no way to choose a model: set models.<side>.model_flag (a list with "{model}")'
                % self.name
            )
        at = cmd.index(self.model_after) + 1 if self.model_after in cmd else 1
        return cmd[:at] + [x.replace('{model}', str(name)) for x in flag] + cmd[at:]

    @classmethod
    def signin_source(cls, folder=''):
        """The owner's sign-in file of this tool (it may not exist), or None for a runtime with none; `folder` is
        the one the owner named for it."""
        if not cls.signin_file:
            return None
        return Path(folder or os.environ.get(cls.signin_dir_env) or cls.signin_dir).expanduser() / cls.signin_file

    def command(self, prompt, prompt_file=None):
        if self.mode == 'arg':
            return [prompt if x == '{prompt}' else x for x in self.cmd]
        if self.mode == 'file':
            return [x.replace('{prompt_file}', prompt_file) for x in self.cmd]
        return list(self.cmd)

    def start(self, prompt, cwd, env, cfg):
        from . import sandbox

        sandbox.require(cfg, False)  # the one guard: real work starts an agent only inside the sandbox
        files = []

        def private(suffix):
            f = tempfile.NamedTemporaryFile('w+b', prefix='sfk-agent-', suffix=suffix, delete=False)  # mode 0600
            files.append(f)
            return f

        out, err = private('.out'), private('.err')
        stdin, pfile = subprocess.DEVNULL, None
        if self.mode in ('stdin', 'file'):
            pf = private('.prompt')
            pf.write(prompt.encode('utf-8'))
            pf.flush()
            pf.seek(0)
            stdin, pfile = (pf if self.mode == 'stdin' else subprocess.DEVNULL), pf.name
        cmd = self.command(prompt, pfile)
        try:
            proc = spawn(cmd, cwd=str(cwd), env=dict(env), stdin=stdin, stdout=out, stderr=err)
        except FactoryError:  # the runner is stopping: no agent starts, and the files made for it do not stay
            Handle(None, files, cmd).cleanup()
            raise
        except (FileNotFoundError, PermissionError, NotADirectoryError) as e:
            h = Handle(None, files, cmd)
            h.code = 127
            h.error = '%s: %s' % (cmd[0], 'command not found' if isinstance(e, FileNotFoundError) else e)
            return h
        return Handle(proc, files, cmd)

    def stop(self, h, grace=5.0):
        """End the agent and every process left in its process group: terminate, then kill whatever is still there
        after `grace` seconds, whether or not the agent itself has exited. A process that starts its own session
        leaves the group; containing that is the sandbox's job."""
        if h.proc is not None:
            stop_proc(h.proc, grace)

    def wait(self, h, timeout=None):
        if h.proc is not None:
            try:
                wait_heeding(h.proc, timeout)
            except subprocess.TimeoutExpired:
                h.code = 124
            except BaseException:  # the runner is being stopped: nothing the agent wrote or started stays behind
                self.stop(h, grace=2.0)
                h.cleanup()
                raise
            # the turn is over: nothing it started may keep running (stray background processes included)
            self.stop(h, grace=2.0)
        code = h.code if h.code is not None else h.proc.returncode
        try:
            out, err = (_read(f) for f in h.files[:2])
        finally:
            h.cleanup()
        if code == 124:
            err = (err + '\n' if err else '') + 'timed out after %ss' % timeout
        if code == 127 and h.proc is None:
            err = getattr(h, 'error', 'command not found')
        return subprocess.CompletedProcess(h.cmd if self.mode != 'arg' else self.cmd, code, out, err)

    def run(self, prompt, cwd, env, cfg, timeout=None):
        return self.wait(self.start(prompt, cwd, env, cfg), timeout=timeout)


def _read(f):
    f.flush()
    f.seek(0)
    return f.read().decode('utf-8', errors='replace')


class ClaudeCode(Adapter):
    name = 'claude-code'
    providers = ('anthropic',)
    default_command = ['claude', '-p', '--output-format', 'json']
    pretool_hook = True  # Claude Code runs a PreToolUse hook command before every tool call
    hook_via = 'settings'
    model_flag = ['--model', '{model}']
    signin_file, signin_dir, signin_dir_env = '.credentials.json', '~/.claude', 'CLAUDE_CONFIG_DIR'
    signin_stub = {
        '.claude.json': '{"hasCompletedOnboarding": true}\n'
    }  # the tool's state file, with none of the owner's
    signin_hosts = ('api.anthropic.com', 'claude.ai', 'platform.claude.com', 'console.anthropic.com')
    signin_token_env = 'CLAUDE_CODE_OAUTH_TOKEN'  # `claude setup-token`: a Mac keeps the sign-in in the keychain


class Codex(Adapter):
    name = 'codex'
    providers = ('openai',)
    default_command = ['codex', 'exec', '-']
    model_flag = ['-m', '{model}']
    model_after = 'exec'
    signin_file, signin_dir, signin_dir_env = 'auth.json', '~/.codex', 'CODEX_HOME'
    signin_hosts = ('chatgpt.com', 'auth.openai.com', 'api.openai.com')
    pretool_hook = False  # true when a real run shows the tool loads the hook and obeys its refusal (docs/CODEX.md)
    hook_via = 'folder'  # wired in the run's own tool folder (freshstart/codexhook.py), shown with a stand-in


RUNTIMES = {}


def register(cls):
    """Add a runtime by its `name` (usable from outside the core: a test, a plugin, a project's own module)."""
    if not (isinstance(cls, type) and issubclass(cls, Adapter)) or not cls.name:
        raise FactoryError('a runtime is an Adapter subclass with a name')
    RUNTIMES[cls.name] = cls
    return cls


for _cls in (Adapter, ClaudeCode, Codex):
    register(_cls)
ALIASES = {'other': 'command', 'claude': 'claude-code'}
BY_BINARY = {'claude': 'claude-code', 'codex': 'codex'}


def runtime_name(model):
    """`models.<side>.runtime` when set, else from the command's name (claude, codex), else `command`."""
    if not isinstance(model or {}, dict):
        raise FactoryError('models.<side> must be an object with family and command')
    model = model or {}
    name = model.get('runtime')
    if name:
        return ALIASES.get(name, name)
    cmd = model.get('command') or ['']
    return BY_BINARY.get(os.path.basename(str(cmd[0])), 'command')


def for_model(model):
    name = runtime_name(model)
    if name not in RUNTIMES:
        raise FactoryError('unknown runtime %r (known: %s)' % (name, ', '.join(sorted(RUNTIMES))))
    return RUNTIMES[name](model)


# `factory install` (install.py): where each model tool keeps its skills and its instruction file. A relative path is
# inside the project, `~` is the home folder. Config `install_targets` overrides an entry; see docs/INSTALL.md for
# what is confirmed and what is not. `home_env` names a variable that moves the tool's folder when it is set.
INSTALL_TARGETS = {
    'claude-code': {
        'skills_dir': '.claude/skills',
        'user_skills_dir': '~/.claude/skills',
        'instructions': 'CLAUDE.md',
    },
    'codex': {
        'skills_dir': '~/.codex/skills',
        'project_skills_dir': '.codex/skills',  # not written by the kit; looked in, for an older kit's skills
        'home_env': 'CODEX_HOME',
        'instructions': 'AGENTS.md',
    },
}
