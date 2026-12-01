"""Stopping the runner stops every agent it started (docs/FIRST_HOUR.md): an agent is in a process group of its own,
so the terminal's interrupt never reaches it; the runner's loop catches the interrupt and the terminate signal and ends
each agent's group before it exits, saying so."""

import copy
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from test_sandbox import FAKE_RT

from fake import CFG
from helpers import fake_bin, needs_sockets, repo_with_origin
from sfk import adapters, common, relay, sandbox

CHILD = r"""
import sys, time
sys.path.insert(0, %(scripts)r)
from sfk import adapters, runner

class GH: pass

TICKS = []

def tick(gh, cfg, root, card=None, **kw):
    TICKS.append(1)
    if len(TICKS) > 3:
        raise AssertionError('the runner loop: more than 3 passes and it has not stopped')
    # the real adapter starts a stand-in agent: a shell that leaves a sleeping child behind in its group
    cmd = ['sh', '-c', 'sleep 300 & echo $! > %(pidfile)s; wait', '{prompt_file}']
    rt = adapters.for_model({'command': cmd, 'prompt': 'file'})
    h = rt.start('hi', %(cwd)r, {'PATH': '/usr/bin:/bin'}, {})
    __import__('pathlib').Path(%(pidfile)r + '.leader').write_text(str(h.proc.pid))
    rt.wait(h, timeout=300)
    return []

runner.tick = tick
runner.Lock = lambda root: __import__('contextlib').nullcontext()
runner.after_pass = lambda *a, **k: None
runner.loop(GH(), {'relay': False}, %(cwd)r, interval=1, budget=object())
"""


def wait_until(ready, thread, why):
    """Wait for a state a child process writes, however long a loaded computer takes; fail in words when the thread
    that was to bring it about has ended without it."""
    while not ready():
        assert thread.is_alive(), why
        time.sleep(0.02)


def gone(pid):
    """No process of the group is running any more. One that has ended and only waits for its parent to collect it is
    not: how soon an orphan is collected depends on the computer's first process, not on what the runner did."""
    return not common.alive(pid, True)


class StopStopsEverything(unittest.TestCase):
    def run_child(self, sig, two=False):
        tmp = tempfile.mkdtemp()
        pidfile = os.path.join(tmp, 'pid')
        src = CHILD % {
            'scripts': str(Path(_paths.__file__).resolve().parent.parent / 'scripts'),
            'pidfile': pidfile,
            'cwd': tmp,
        }
        child = subprocess.Popen([sys.executable, '-c', src], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: child.poll() is None and child.kill())
        end = time.monotonic() + 20
        while time.monotonic() < end and not os.path.exists(pidfile + '.leader'):
            time.sleep(0.05)
        self.assertTrue(os.path.exists(pidfile + '.leader'), 'the stand-in agent never started')
        time.sleep(0.3)
        leader = int(Path(pidfile + '.leader').read_text())
        self.assertFalse(gone(leader))  # a live agent, in a group of its own
        self.assertNotEqual(os.getpgid(leader), os.getpgid(child.pid))
        child.send_signal(sig)
        if two:
            time.sleep(0.05)
            child.send_signal(sig)
        out, err = child.communicate(timeout=30)
        return leader, child.returncode, err

    def test_an_interrupt_stops_the_agent_and_says_so(self):
        leader, code, err = self.run_child(signal.SIGINT)
        self.assertTrue(gone(leader), 'the agent survived its runner')
        self.assertEqual(code, 128 + signal.SIGINT)
        self.assertIn('stopped 1 agent(s)', err)

    def test_the_terminate_signal_stops_the_agent_and_says_so(self):
        leader, code, err = self.run_child(signal.SIGTERM)
        self.assertTrue(gone(leader), 'the agent survived its runner')
        self.assertEqual(code, 128 + signal.SIGTERM)
        self.assertIn('stopped 1 agent(s)', err)

    def test_a_second_interrupt_leaves_nothing_behind(self):
        leader, code, err = self.run_child(signal.SIGINT, two=True)
        self.assertTrue(gone(leader))

    def test_an_agent_the_relay_launcher_started_is_stopped_with_its_runner(self):
        """The real launcher (real mode and relay mode start agents through it), with a stand-in agent that sleeps."""

        class Session:
            path, calls, ident = '/none', [], relay.Identity(4, 'builder', 'bot-build')

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        class Stub:
            open = staticmethod(lambda card, role, cwd, family='': Session())

        tmp = Path(tempfile.mkdtemp())
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary']['command'] = [sys.executable, '-c', 'import time; time.sleep(300)']
        out = []
        with adapters.guard(out.append):
            launch = relay.launcher(cfg, tmp, relay=Stub())
            t = threading.Thread(target=lambda: launch(cfg, 'builder', 'x', tmp, tmp / 'runs' / '4'), daemon=True)
            t.start()
            wait_until(lambda: adapters.LIVE, t, 'the launcher ended without starting the agent')
            (proc,) = list(adapters.LIVE)
            with self.assertRaises(SystemExit):
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(5)
            t.join(15)
        self.assertTrue(gone(proc.pid), 'the agent survived its runner')
        self.assertIn('stopped 1 agent(s)', out[0])
        self.assertFalse(adapters.LIVE)

    @needs_sockets
    def test_a_stopped_runner_ends_the_container_by_its_name(self):
        """Real mode: the agent is the container tool's client; killing its group may leave the container running."""
        tmp, root = repo_with_origin()
        log = str(tmp / 'rt')
        script = FAKE_RT.replace('{log}', log).replace('run) cat > /dev/null; echo ran ;;', 'run) sleep 300 ;;')
        path = fake_bin(tmp, 'docker', script) + os.pathsep + os.environ['PATH']
        cfg = copy.deepcopy(CFG)
        cfg['sandbox'] = {'runtime': 'docker', 'image': 'factory-agent:test'}
        out = []
        with mock.patch.dict(os.environ, {'PATH': path}), adapters.guard(out.append):
            rl = relay.Relay(cfg, root, remote=str(tmp / 'origin.git'))
            launch = relay.launcher(cfg, root, relay=rl, wrap=sandbox.wrapper(cfg, root))
            t = threading.Thread(target=lambda: launch(cfg, 'builder', 'x', root, root / '.factory' / 'runs' / '4'))
            t.daemon = True
            t.start()

            def named():  # the container tool's record of its arguments, once it has written the container's name
                words = Path(log + '.run').read_text().split() if Path(log + '.run').exists() else []
                return words[words.index('--name') + 1 : words.index('--name') + 2] if '--name' in words else []

            wait_until(lambda: adapters.LIVE and named(), t, 'the launcher ended before the container tool ran')
            name = named()[0]
            with self.assertRaises(SystemExit):
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(5)
            t.join(30)
        self.assertEqual(Path(log + '.kill').read_text().splitlines(), ['kill', name])
        self.assertFalse(adapters.ON_STOP)


if __name__ == '__main__':
    unittest.main()
