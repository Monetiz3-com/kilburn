"""A runner that died leaves its agents running; the next runner ends them before its first tick and says how many
(the runner's loop, real agent processes started through the adapter, a runner killed for real, a stand-in container
tool). No card gets a new run while an old one is alive."""

import copy
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG, FakeGitHub
from helpers import fake_bin
from sfk import adapters, common, leftovers, runner

SCRIPTS = str(Path(adapters.__file__).resolve().parent.parent)
CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'

# a runner of its own: it starts one agent (a shell that sleeps, in its own process group) and is then killed
DOOMED = r"""
import sys, time
sys.path.insert(0, %(scripts)r)
from pathlib import Path
from sfk import adapters, leftovers
leftovers.DIR[0] = Path(%(root)r) / '.factory' / 'agents'
rt = adapters.for_model({'command': ['sh', '-c', 'sleep 300', '{prompt_file}'], 'prompt': 'file'})
h = rt.start('hi', %(root)r, {'PATH': '/usr/bin:/bin'}, {})
Path(%(pidfile)r).write_text(str(h.proc.pid))
time.sleep(300)
"""


def no_gate(gh, cfg, root, f):
    return False


class LeftoverAgents(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.addCleanup(lambda: leftovers.DIR.__setitem__(0, None))

    def running(self, agent):
        """The agent that was started is running: not collected-and-waiting, and not another process that has the number
        now."""
        return common.alive(agent, True) and leftovers.start_mark(agent) == self.mark

    def kill_a_runner_that_has_an_agent(self):
        pidfile = self.root / 'agent.pid'
        code = DOOMED % {'scripts': SCRIPTS, 'root': str(self.root), 'pidfile': str(pidfile)}
        runner_proc = subprocess.Popen(
            [sys.executable, '-c', code], env=dict(os.environ, TMPDIR=str(self.root))
        )  # its prompt file stays in the test's own folder
        while not pidfile.exists():  # wait on what the doomed runner did, however long a loaded computer takes
            self.assertIsNone(runner_proc.poll(), 'the runner ended before it started its agent')
            time.sleep(0.05)
        agent = int(pidfile.read_text())
        runner_proc.kill()  # a power cut to the runner: nothing in it ends the agent
        runner_proc.wait()
        self.mark = leftovers.start_mark(agent)  # who the number belonged to: a busy computer may give it to another
        self.addCleanup(lambda: os.killpg(agent, signal.SIGKILL) if self.running(agent) else None)
        self.assertTrue(self.running(agent), 'the agent must outlive its runner for this case to mean anything')
        return agent

    def loop(self, launch=None):
        lines, started_with = [], []

        def tick(gh, cfg, root, card=None, **kw):
            started_with.append(self.agent_alive())
            return []

        with mock.patch.object(runner, 'tick', tick):
            runner.loop(self.gh, self.cfg, self.root, once=True, out=lines.append, budget=object(), launch=launch)
        return lines, started_with

    def test_the_next_runner_ends_an_agent_a_dead_one_left_and_says_so_before_any_tick(self):
        self.agent = self.kill_a_runner_that_has_an_agent()
        self.agent_alive = lambda: self.running(self.agent)
        lines, alive_at_first_tick = self.loop()
        self.assertFalse(self.running(self.agent))
        self.assertEqual(alive_at_first_tick, [False])  # gone before the first card could get a new run
        self.assertTrue(any('ended 1 agent(s) left running by an earlier run that is gone' in x for x in lines), lines)
        self.assertEqual(list((self.root / '.factory' / 'agents').glob('*.json')), [])

    def test_a_clean_start_says_nothing(self):
        self.agent_alive = lambda: False
        lines, _ = self.loop()
        self.assertEqual([x for x in lines if 'ended' in x], [])

    def test_an_entry_that_holds_no_start_time_is_dropped_without_a_signal(self):
        folder = self.root / '.factory' / 'agents'
        folder.mkdir(parents=True)
        victim = subprocess.Popen(['sleep', '300'], start_new_session=True)  # an innocent process group
        self.addCleanup(victim.wait)
        self.addCleanup(victim.kill)
        (folder / ('group-%d.json' % victim.pid)).write_text(
            '{"kind": "group", "id": %d, "runner": 999999, "at": 1000}' % victim.pid
        )
        self.agent_alive = lambda: False
        lines, _ = self.loop()
        self.assertIsNone(victim.poll())  # the number was recycled: nothing was signalled
        self.assertEqual([x for x in lines if 'ended' in x], [])
        self.assertEqual(list(folder.glob('*.json')), [])

    def test_a_number_that_belongs_to_another_process_now_is_not_signalled(self):
        folder = self.root / '.factory' / 'agents'
        folder.mkdir(parents=True)
        other = subprocess.Popen(['sleep', '300'], start_new_session=True)  # reused the number of an agent that ended
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        (folder / ('group-%d.json' % other.pid)).write_text(
            '{"kind": "group", "id": %d, "runner": 999999, "at": %f, "start": "another-start"}'
            % (other.pid, time.time() - 60)
        )
        self.agent_alive = lambda: False
        lines, _ = self.loop()
        self.assertIsNone(other.poll())  # its start time is not the one written down
        self.assertEqual([x for x in lines if 'ended' in x], [])
        self.assertEqual(list(folder.glob('*.json')), [])

    def test_an_agent_of_a_runner_that_is_still_there_is_left_alone(self):
        folder = self.root / '.factory' / 'agents'
        folder.mkdir(parents=True)
        mine = subprocess.Popen(['sleep', '300'], start_new_session=True)
        self.addCleanup(mine.wait)
        self.addCleanup(mine.kill)
        (folder / ('group-%d.json' % mine.pid)).write_text(
            '{"kind": "group", "id": %d, "runner": %d, "at": %f}' % (mine.pid, os.getppid(), time.time())
        )  # written by a runner that is alive (this test's parent)
        self.agent_alive = lambda: False
        self.loop()
        self.assertIsNone(mine.poll())

    def test_a_container_left_by_a_dead_runner_is_removed_by_its_name(self):
        said = self.root / 'rt.log'
        bin_ = fake_bin(self.root, 'fakert', 'echo "$@" >> %s\n' % said)
        folder = self.root / '.factory' / 'agents'
        folder.mkdir(parents=True)
        (folder / 'container-factory-x.json').write_text(
            '{"kind": "container", "id": "factory-x", "runtime": "%s/fakert", "runner": 999999, "at": %f}'
            % (bin_, time.time())
        )
        self.agent_alive = lambda: False
        lines, _ = self.loop()
        self.assertEqual(said.read_text().strip(), 'rm -f factory-x')
        self.assertTrue(any('ended 1 agent(s)' in x for x in lines), lines)

    def test_an_agent_that_cannot_be_ended_stops_the_runner_before_it_starts_a_card(self):
        leftovers.GRACE = 0.1
        self.addCleanup(setattr, leftovers, 'GRACE', 5)
        self.agent = self.kill_a_runner_that_has_an_agent()
        self.agent_alive = lambda: False
        real = os.killpg
        os.killpg = lambda pid, sig: (
            None if sig in (signal.SIGTERM, signal.SIGKILL) and pid == self.agent else real(pid, sig)
        )
        self.addCleanup(setattr, os, 'killpg', real)
        with self.assertRaises(common.FactoryError) as caught:
            self.loop()
        self.assertIn('could not be ended', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
