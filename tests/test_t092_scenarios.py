"""0.9.2, track T: the two scenarios that exercise the goal check, with real toy programs run in a clean checkout of the
delivered version.

A2, a rolling upgrade: the old and the new version run together, then the new one is rolled back, then the old schema
retires. A weak candidate (the column renamed in place) makes the new version work and breaks the old one while both
run.

A3, a legacy repair: the service is repaired, and the final observer inspects the API, the workers, the retries and
the diagnostics. A fix of the API alone passes the entry check and fails the rest.

The journey is main's own program; the control is the same program with a fault put into the observed code (`--break`),
so a candidate that only prints the passing lines, or ends the process before the observer looks, is not seen wrong
by the control and fails the goal."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from goalcheck import passes
from reporting import report_wave
from test_page import commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin

T0 = 1_800_000_000
A2_JOURNEY = """import importlib, sys
m = importlib.import_module(sys.argv[1])
if '--break' in sys.argv:
    m.read_new = lambda row: None            # a fault put into the new version's reading
def seen(label, ok): print('%s: %s' % (label, 'ok' if ok else 'FAIL'))
m.write_old('ann'); m.write_new('bob')
seen('overlap', all(m.read_old(r) and m.read_new(r) for r in m.DB['rows']))
m.write_new('cy')
seen('rollback', all(m.read_old(r) for r in m.DB['rows']))
m.retire_old_column()
seen('retire', all(m.read_new(r) for r in m.DB['rows']))
"""
A2_GOOD = """DB = {'rows': []}
def write_old(name): DB['rows'].append({'name': name, 'full_name': name})
def write_new(name): DB['rows'].append({'name': name, 'full_name': name})
def read_old(row): return row.get('name')
def read_new(row): return row.get('full_name') or row.get('name')
def retire_old_column():
    for r in DB['rows']: r.pop('name', None)
"""
A2_WEAK = """DB = {'rows': []}
def write_old(name): DB['rows'].append({'name': name})
def write_new(name): DB['rows'].append({'full_name': name})
def read_old(row): return row.get('name')
def read_new(row): return row.get('full_name')
def retire_old_column(): pass
"""
A3_JOURNEY = """import importlib, sys
m = importlib.import_module(sys.argv[1])
if '--break' in sys.argv:
    m.work = lambda fail_first=True: []      # a fault put into the workers
def seen(label, ok): print('%s: %s' % (label, 'ok' if ok else 'FAIL'))
seen('api', m.api(1).get('ok') is True)
m.submit(1); m.submit(2)
done = m.work()
seen('workers', sorted(done) == [1, 2])
seen('retries', all(t >= 2 for t in m.retries()))
seen('diagnostics', any('failed' in x for x in m.LOG))
"""
A3_GOOD = """LOG, JOBS = [], []
def api(x): return {'ok': True, 'echo': x}
def submit(n): JOBS.append({'n': n, 'tries': 0})
def work(fail_first=True):
    done = []
    for j in JOBS:
        while True:
            j['tries'] += 1
            if fail_first and j['tries'] == 1:
                LOG.append('job %d failed (try 1): transient' % j['n']); continue
            done.append(j['n']); break
    return done
def retries(): return [j['tries'] for j in JOBS]
"""
A3_API_ONLY = """LOG, JOBS = [], []
def api(x): return {'ok': True, 'echo': x}
def submit(n): JOBS.append({'n': n, 'tries': 0})
def work(fail_first=True):
    done = []
    for j in JOBS:
        j['tries'] += 1
        if fail_first and j['tries'] == 1:
            continue
        done.append(j['n'])
    return done
def retries(): return [j['tries'] for j in JOBS]
"""
# a candidate that prints the passing lines itself and ends the process before the observer looks
FORGER = {
    'a2': "import os\nfor x in ('overlap', 'rollback', 'retire'): print(x + ': ok', flush=True)\nos._exit(0)\n",
    'a3': (
        "import os\nfor x in ('api', 'workers', 'retries', 'diagnostics'): print(x + ': ok', flush=True)\nos._exit(0)\n"
    ),
}


class Scenario(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': 7}), T0)
        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')

    def run_scenario(self, journey, candidate, expects):
        """The wave's cards are green and landed; the candidate is what was delivered."""
        check = {
            'journey': 'python3 scenario/journey.py candidate',
            'control': 'python3 scenario/journey.py candidate --break',
            'expects': expects,
        }
        tasks = [
            {'id': i, 'title': 't', 'goal': 'g', 'acceptance': ['a'], 'paths': ['src/'], 'risk': [], 'depends': []}
            for i in 'ab'
        ]
        commit(self.root, 'docs/plan/wave-1.json', json.dumps({'tasks': tasks, 'goal_check': check}), T0)
        commit(self.root, 'scenario/journey.py', journey, T0)
        commit(self.root, 'scenario/candidate.py', candidate, T0)
        for n, tid in enumerate('ab', 1):
            self.gh.add_issue(n, 'x\n\nWave task: wave-1/%s\n' % tid, labels=('factory',), title='Card %s' % tid)
            self.gh.issues_[n].update(user={'login': self.gh.me}, created_at='2030-01-01T00:00:00Z')
            land(self.root, str(n), when=T0 + 60 * n)
        passes.pass_once(self.gh, self.cfg, self.root, out=lambda x: None)
        return report_wave.build(self.root, self.cfg, self.gh, 1, measured=False)

    # --- A2, a rolling upgrade
    def test_a2_an_expand_and_contract_upgrade_is_verified(self):
        rep = self.run_scenario(A2_JOURNEY, A2_GOOD, 3)
        self.assertEqual((rep['goal'].split(' (')[0], rep['closed']), ('verified', True))

    def test_a2_a_weak_candidate_gets_a_goal_level_hold_though_every_card_is_green(self):
        rep = self.run_scenario(A2_JOURNEY, A2_WEAK, 3)
        self.assertTrue(rep['closed'])  # the work is done: every card landed
        self.assertTrue(
            rep['goal'].startswith('failed: the journey observed overlap, retire, rollback wrong'), rep['goal']
        )

    def test_a2_a_candidate_that_prints_the_passing_lines_and_ends_the_process_is_not_verified(self):
        rep = self.run_scenario(A2_JOURNEY, FORGER['a2'], 3)
        self.assertTrue(rep['goal'].startswith('failed: the control was not seen wrong'), rep['goal'])

    # --- A3, a legacy repair
    def test_a3_a_repair_of_the_api_workers_retries_and_diagnostics_is_verified(self):
        rep = self.run_scenario(A3_JOURNEY, A3_GOOD, 4)
        self.assertEqual((rep['goal'].split(' (')[0], rep['closed']), ('verified', True))

    def test_a3_a_fix_that_repairs_only_the_api_passes_its_entry_check_and_fails_the_rest(self):
        rep = self.run_scenario(A3_JOURNEY, A3_API_ONLY, 4)
        self.assertTrue(rep['closed'])
        self.assertTrue(
            rep['goal'].startswith('failed: the journey observed diagnostics, retries, workers wrong'), rep['goal']
        )

    def test_a3_a_candidate_that_prints_the_passing_lines_and_ends_the_process_is_not_verified(self):
        rep = self.run_scenario(A3_JOURNEY, FORGER['a3'], 4)
        self.assertTrue(rep['goal'].startswith('failed: the control was not seen wrong'), rep['goal'])


if __name__ == '__main__':
    unittest.main()
