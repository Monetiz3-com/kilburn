"""Per-agent resource budget and start limit: how many agents the machine holds, slots across processes,
and the runner starting only as many as there are slots while `status` says why the rest wait."""

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # (puts scripts/ on the import path; `real_memory_mb` is the reading itself)

from reporting import slotlines

from fake import CFG, FakeGitHub
from sfk import agents, budget, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'
GB = 1024
HOST3 = {'memory_mb': 3 * 2048 + 1024, 'cpus': 16, 'disk_mb': 100 * GB}  # memory for exactly 3 agents


def no_gate(gh, cfg, root, f):
    return False


class CapacityTest(unittest.TestCase):
    def measured(self):
        """This test is of the reading itself: the real one, not the memory every other test states."""
        p = mock.patch.object(budget, '_memory_mb', _paths.real_memory_mb)
        p.start()
        self.addCleanup(p.stop)

    def test_memory_binds_and_says_so(self):
        n, caps, why = budget.capacity(dict(CFG, parallel=5), HOST3)
        self.assertEqual(n, 3)
        self.assertEqual(caps, {'parallel': 5, 'memory': 3, 'cpus': 16, 'disk': 25})
        self.assertIn('3 slots: memory for 3 (7168 MB less 1024 MB reserve, 2048 MB each)', why)
        self.assertIn('parallel is 5', why)

    def test_smallest_resource_wins_and_parallel_caps_a_big_machine(self):
        h = {'memory_mb': 64 * GB, 'cpus': 2, 'disk_mb': 100 * GB}
        self.assertEqual(budget.capacity(dict(CFG, parallel=5), h)[0], 2)  # CPUs bind
        h = {'memory_mb': 64 * GB, 'cpus': 64, 'disk_mb': 100 * GB}
        n, _caps, why = budget.capacity(dict(CFG, parallel=4), h)
        self.assertEqual((n, why), (4, '4 slots: parallel 4'))

    def test_config_sets_the_budget_and_zero_switches_a_resource_off(self):
        cfg = dict(CFG, parallel=8, agent_budget={'memory_mb': 1024, 'cpus': 0, 'disk_mb': 0, 'reserve_memory_mb': 0})
        self.assertEqual(
            budget.capacity(cfg, {'memory_mb': 4096, 'cpus': 1, 'disk_mb': 1})[:2], (4, {'parallel': 8, 'memory': 4})
        )
        bad = dict(CFG, agent_budget={'memory_mb': 'lots', 'cpus': -1, 'disk_mb': True})
        self.assertEqual(budget.limits(bad), budget.DEFAULTS)

    def test_too_small_a_machine_starts_nothing(self):
        n, _caps, why = budget.capacity(CFG, {'memory_mb': 2048, 'cpus': 4, 'disk_mb': 100 * GB})
        self.assertEqual(n, 0)
        self.assertIn('memory for 0', why)

    def test_a_mac_names_its_free_memory_in_vm_stat_and_an_unreadable_one_is_the_least(self):
        """macOS has no /proc/meminfo: the free memory comes from `vm_stat` (free, inactive and speculative pages), and
        a machine that cannot say how much is free is given the least number of agents, not zero and not all."""
        self.measured()
        vm = (
            'Mach Virtual Memory Statistics: (page size of 4096 bytes)\n'
            'Pages free:                               %d.\nPages active:                              99.\n'
            'Pages inactive:                           %d.\nPages speculative:                         %d.\n'
        ) % (2097152, 1048576, 1048576)  # pages of 4 KB: 8 + 4 + 4 GB

        def run(cmd, **kw):
            self.assertEqual(cmd, ['vm_stat'])
            return subprocess.CompletedProcess(cmd, 0, vm, '')

        root = tempfile.mkdtemp()
        # the memory is what is read; the CPUs and the free disk are given, so no verdict depends on this computer
        mine = dict(CFG, agent_budget={'host_cpus': 16, 'host_disk_mb': 100 * GB})
        with mock.patch.object(budget.Path, 'read_text', side_effect=OSError), mock.patch.object(budget, 'run', run):
            h = budget.host(mine, root)
            self.assertEqual(h['memory_mb'], 16 * GB)
            self.assertGreater(budget.capacity(mine, h)[0], 0)
        with (
            mock.patch.object(budget.Path, 'read_text', side_effect=OSError),
            mock.patch.object(budget, 'run', lambda cmd, **kw: subprocess.CompletedProcess(cmd, 127, '', '')),
        ):
            h = budget.host(mine, root)
            self.assertEqual(h['memory_mb'], 0)
            n, _caps, why = budget.capacity(dict(mine, parallel=4, agents_least=2), h)
            self.assertEqual(n, 2)
            self.assertIn('memory not readable, so the least', why)

    def test_free_memory_is_what_is_available_not_what_is_installed(self):
        self.measured()
        meminfo = 'MemTotal:       16000000 kB\nMemFree:          100000 kB\nMemAvailable:    5120000 kB\n'
        with mock.patch.object(budget.Path, 'read_text', return_value=meminfo):
            self.assertEqual(budget.host(CFG, tempfile.mkdtemp())['memory_mb'], 5000)

    def test_host_overrides_and_machine_readings(self):
        self.measured()
        root = tempfile.mkdtemp()
        h = budget.host(dict(CFG, agent_budget={'host_memory_mb': 9999, 'host_cpus': 3}), root)
        self.assertEqual((h['memory_mb'], h['cpus']), (9999, 3))
        meminfo = 'MemTotal:       16000000 kB\nMemAvailable:    5120000 kB\n'
        usage = shutil.disk_usage
        with (
            mock.patch.object(budget.Path, 'read_text', return_value=meminfo),
            mock.patch.object(budget.os, 'cpu_count', return_value=6),
            mock.patch.object(budget.shutil, 'disk_usage', lambda p: usage(p)._replace(free=7 * 1024 * 1024 * 1024)),
        ):
            h = budget.host(CFG, root)  # the readings, given: what this computer has is not what the test asserts
        self.assertEqual(
            {k: h[k] for k in ('memory_mb', 'cpus', 'disk_mb')}, {'memory_mb': 5000, 'cpus': 6, 'disk_mb': 7168}
        )


class SlotTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.cfg = dict(CFG, parallel=5)

    def test_slots_run_out_then_free_up(self):
        b = budget.Budget(self.cfg, self.root, HOST3)
        got = [b.acquire(i, 'builder') for i in range(1, 6)]
        self.assertEqual([g is not None for g in got], [True, True, True, False, False])
        self.assertIn('no free agent slot (3 running of 3 slots: memory for 3', b.why())
        got[0].release()
        self.assertIsNotNone(b.acquire(4, 'builder'))

    def slot_file(self, rec, age=0):
        d = self.root / '.factory' / 'slots'
        d.mkdir(parents=True, exist_ok=True)
        p = d / '0.json'
        p.write_text(rec if isinstance(rec, str) else json.dumps(rec))
        if age:
            t = time.time() - age
            os.utime(str(p), (t, t))
        return p

    def test_a_dead_runners_slot_is_taken_back(self):
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        p = subprocess.run(
            [sys.executable, '-c', 'import os; print(os.getpgrp())'],
            capture_output=True,
            text=True,
            start_new_session=True,
        )
        self.slot_file({'pid': int(p.stdout), 'pgid': int(p.stdout), 'card': 9, 'role': 'builder'})
        self.assertIsNotNone(b.acquire(1, 'builder'))

    def test_a_dead_runners_slot_is_kept_while_an_agent_it_started_still_runs(self):
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        agent = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
        self.addCleanup(agent.wait)
        self.addCleanup(agent.kill)
        self.slot_file({'pid': 999999, 'pgid': agent.pid, 'card': 9, 'role': 'builder'})  # runner gone, agent not
        self.assertIsNone(b.acquire(1, 'builder'))
        agent.kill()
        agent.wait()
        self.assertIsNotNone(b.acquire(1, 'builder'))

    def test_a_slot_file_cut_short_by_a_crash_is_taken_back_once_old(self):
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        self.slot_file('{"pid": 12')
        self.assertIsNone(b.acquire(1, 'builder'))  # may still be being written
        self.slot_file('', age=budget.STALE_SECONDS + 5)
        self.assertIsNotNone(b.acquire(1, 'builder'))

    def test_a_failed_waiting_list_write_never_holds_a_slot(self):
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        with mock.patch.object(budget, '_write_json', side_effect=OSError('disk full')):
            s = b.acquire(1, 'builder')
            self.assertIsNotNone(s)
            self.assertIsNone(b.acquire(2, 'builder'))
        s.release()
        self.assertIsNotNone(b.acquire(2, 'builder'))

    def test_live_slots_above_a_shrunk_capacity_still_count(self):
        d = self.root / '.factory' / 'slots'
        d.mkdir(parents=True)
        (d / '2.json').write_text(json.dumps({'pid': os.getpid(), 'pgid': os.getpgrp(), 'card': 9, 'role': 'builder'}))
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        self.assertIsNone(b.acquire(1, 'builder'))
        (d / '2.json').unlink()
        self.assertIsNotNone(b.acquire(1, 'builder'))

    def test_a_runner_under_a_supervisor_leads_its_own_group(self):
        code = (
            'import os, sys; sys.path.insert(0, %r); from sfk import budget; '
            'before = os.getpgrp(); budget.own_group(); print(before != os.getpid(), os.getpgrp() == os.getpid())'
        ) % str(Path(budget.__file__).resolve().parent.parent)
        out = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True).stdout.split()
        self.assertEqual(out, ['True', 'True'])  # it was in its parent's group, and now leads its own

    def test_capacity_is_measured_again_each_tick_and_status_reports_what_is_enforced(self):
        readings = [dict(HOST3), dict(HOST3, memory_mb=2048 + 1024)]
        with mock.patch.object(budget, 'host', lambda cfg, root: readings[0]):
            b = budget.Budget(self.cfg, self.root)
            self.assertEqual(b.n, 3)
            readings.pop(0)
            b.new_tick()
            self.assertEqual(b.n, 1)
            self.assertIn('of 1 slot: memory for 1', slotlines.report(self.cfg, self.root)[0])

    def test_a_live_process_keeps_its_slot_across_budgets(self):
        b1 = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        b2 = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        self.assertIsNotNone(b1.acquire(1, 'builder'))
        self.assertIsNone(b2.acquire(2, 'reviewer'))

    def test_report_names_running_and_waiting_cards(self):
        b = budget.Budget(dict(self.cfg, parallel=1), self.root, HOST3)
        b.acquire(1, 'builder')
        b.acquire(2, 'reviewer')
        lines = slotlines.report(dict(self.cfg, parallel=1), self.root, HOST3)
        self.assertEqual(lines[0], 'agents: 1 running of 1 slot: parallel 1')
        self.assertTrue(lines[1].startswith('  running #1 builder since '))
        self.assertIn('waiting #2 reviewer', lines[2])
        self.assertIn('no free agent slot', lines[2])
        b.new_tick()
        self.assertEqual(len(slotlines.report(dict(self.cfg, parallel=1), self.root, HOST3)), 2)


class RunnerStartLimitTest(unittest.TestCase):
    """Done when: with `parallel: 5` and memory for 3, exactly 3 start and `status` says why."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['parallel'] = 5
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        for n in range(1, 6):
            self.gh.add_issue(n, CARD)

    def test_parallel_5_memory_for_3_starts_exactly_3_and_status_says_why(self):
        b = budget.Budget(self.cfg, self.root, HOST3)
        started, go, lock = [], threading.Event(), threading.Lock()

        def launch(cfg, role, text, cwd, log_dir):
            with lock:
                started.append(Path(log_dir).name)
            go.wait(60)  # all three hold their slots until the other two cards have been turned away (a backstop)
            return True, None

        out = []
        t = threading.Thread(
            target=lambda: out.extend(runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate, budget=b))
        )
        t.start()
        waiting = self.root / '.factory' / 'slots' / 'waiting.json'
        deadline = time.time() + 60  # a backstop against a hang: the loop leaves as soon as the cards are placed
        while time.time() < deadline:
            w = json.loads(waiting.read_text()) if waiting.exists() else {}
            if len(w) == 2 and len(started) == 3:
                break
            time.sleep(0.02)
        status = slotlines.report(self.cfg, self.root, HOST3)
        go.set()
        t.join(60)
        self.assertEqual(len(started), 3, started)
        waits = [ln for ln in out if 'waits to run spec_writer: no free agent slot' in ln]
        self.assertEqual(len(waits), 2, out)
        self.assertIn('3 running of 3 slots: memory for 3 (7168 MB less 1024 MB reserve, 2048 MB each)', waits[0])
        # status, from another reader, while the three run: what binds the slots, who runs, who waits and why
        self.assertEqual(
            status[0],
            'agents: 3 running of 3 slots: memory for 3 (7168 MB less 1024 MB reserve, 2048 MB each) (parallel is 5)',
        )
        self.assertEqual(sum('running #' in ln for ln in status), 3)
        self.assertEqual(sum('waiting #' in ln and 'no free agent slot' in ln for ln in status), 2)
        # a turned-away card is not counted as failed and its label does not move
        for n in range(1, 6):
            if str(n) not in started:
                said = [c for c in self.gh.comments_.get(n) or [] if 'factory-state' not in c['body']]
                self.assertEqual(said, [])  # nothing but the record the card already had
        # the slots are free again once the agents finish
        self.assertEqual(budget.running(self.root / '.factory' / 'slots'), [])

    def test_without_a_budget_the_runner_is_unchanged(self):
        started = []
        runner.tick(self.gh, self.cfg, self.root, launch=lambda *a: started.append(1) or (True, None), gate=no_gate)
        self.assertEqual(len(started), 5)

    def test_loop_makes_a_budget_from_the_config(self):
        self.cfg['agent_budget'] = {'host_memory_mb': 2048 + 1024, 'host_cpus': 8, 'host_disk_mb': 100 * GB}
        started = []

        waiting = self.root / '.factory' / 'slots' / 'waiting.json'

        def launch(*a):
            started.append(1)
            deadline = time.time() + 60  # holds the one slot until the four other cards are turned away (a backstop)
            while time.time() < deadline and len(json.loads(waiting.read_text()) if waiting.exists() else {}) < 4:
                time.sleep(0.02)
            return True, None

        runner.loop(self.gh, self.cfg, self.root, once=True, out=lambda s: None, launch=launch, gate=no_gate)
        self.assertEqual(len(started), 1)
        self.assertFalse(os.path.exists(self.root / '.factory' / 'runner.lock'))


if __name__ == '__main__':
    unittest.main()
