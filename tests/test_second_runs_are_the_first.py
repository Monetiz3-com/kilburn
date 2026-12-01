"""A second run of a project's command runs exactly as the first did: the same servers, set-up, environment names,
judge and time limit (the merge job's grade, the set-up's proof of the gate, adoption's runs). Real git, the real merge
job, stand-in tests."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_mergejob
from test_gate_proof import PY_PROJECT, write
from test_release import script
from test_w14_adopt import project as adopting

from fake import CFG
from repo_helpers import Project, server
from sfk import gates

FEATURE = test_mergejob.FEATURE


class HiddenChecksGetTheGateEnvironment(unittest.TestCase):
    """The hidden checks are graded commands like the rest: `gate_env` names reach them."""

    hidden, grade = test_mergejob.HiddenChecks.hidden, test_mergejob.HiddenChecks.grade

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'GATE_VALUE_FOR_CHECKS': 'present'}).start()
        self.p = Project({'hidden_checks_dir': str(self.dir), 'gate_env': ['GATE_VALUE_FOR_CHECKS']}, files=FEATURE)

    def test_a_name_in_gate_env_reaches_a_hidden_check_as_it_reaches_the_gate(self):
        self.hidden('env.sh', 'test "$GATE_VALUE_FOR_CHECKS" = present\n')
        self.assertIn('merged: Task: T1', self.grade()[1][0])


class TheProofOfTheGateRunsTheGateAsTheGradeDoes(unittest.TestCase):
    """Set-up proves the gate with the same commands, names and set-up the grade runs it with."""

    def project(self, cmd, **more):
        d = Path(tempfile.mkdtemp())
        write(d, PY_PROJECT)
        self.addCleanup(mock.patch.stopall)
        return d, dict(CFG, test_timeout_minutes=2, **dict({'test_cmd': cmd}, **more))

    def test_a_name_in_gate_env_reaches_the_proof_as_it_reaches_the_gate(self):
        mock.patch.dict(os.environ, {'GATE_VALUE_FOR_PROOF': 'present'}).start()
        cmd = 'test "$GATE_VALUE_FOR_PROOF" = present && python3 -m unittest discover -s tests'
        d, cfg = self.project(cmd, gate_env=['GATE_VALUE_FOR_PROOF'])
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])

    def test_the_global_set_up_runs_before_the_gate_of_a_project_with_gates_as_the_grade_runs_it(self):
        gate = {
            'name': 'python',
            'paths': ['src/**', 'tests/**'],
            'cmd': 'test -f installed.flag && python3 -m unittest discover -s tests',
        }
        d, cfg = self.project('true', gates=[gate], grade_setup_cmd='touch installed.flag')
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])

    def test_the_servers_a_gate_names_for_itself_are_up_while_the_proof_runs_it(self):
        flag = Path(tempfile.mkdtemp()) / 'up'
        gate = {
            'name': 'python',
            'paths': ['src/**', 'tests/**'],
            'cmd': 'test -f "%s" && python3 -m unittest discover -s tests' % flag,
            'servers': ['db'],
        }
        recipe = server(
            script('touch "%s"; exec sleep 300' % flag), script('rm -f "%s"' % flag), ready='test -f "%s"' % flag
        )
        d, cfg = self.project('true', gates=[gate])
        write(d, {'.factory/packs/team/servers/db.json': json.dumps(recipe)})  # the pack's recipe, as on main
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])
        self.assertFalse(flag.exists())  # and they were stopped after

    def test_a_server_that_only_an_agent_is_given_is_not_started_for_the_proof_as_no_grade_starts_it(self):
        flag = Path(tempfile.mkdtemp()) / 'up'
        cmd = 'test -f "%s" || { echo "connection refused" >&2; exit 1; }; python3 -m unittest discover -s tests' % flag
        recipe = server(
            script('touch "%s"; exec sleep 300' % flag), script('rm -f "%s"' % flag), ready='test -f "%s"' % flag
        )
        d, cfg = self.project(cmd, agent_servers=['db'])
        write(d, {'.factory/packs/team/servers/db.json': json.dumps(recipe)})
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)  # the grade has no such server: not proved
        self.assertIn('could not reach the services they need', problem)
        cfg = dict(cfg, agent_servers=[], gate_servers=['db'])  # the same server named for the gate is proved
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])


class AdoptionRunsWhatItNamesAsTheGateRuns(unittest.TestCase):
    def test_the_must_keep_command_runs_with_the_servers_the_gate_has(self):
        from adoption import adopt

        flag = Path(tempfile.mkdtemp()) / 'up'
        p = adopting(
            dict(
                test_cmd='true',
                must_keep_cmd=script('test -f "%s" && echo test_needs_the_server' % flag),
                gate_servers=['db'],
                _servers={
                    'db': server(
                        script('touch "%s"; exec sleep 300' % flag),
                        script('rm -f "%s"' % flag),
                        ready='test -f "%s"' % flag,
                    )
                },
            )
        )
        adopt.run(p.root, p.cfg(), p.gh, out=lambda *_: None)
        facts = json.loads((p.root / adopt.AS_IS).read_text())
        self.assertEqual(facts['must_keep']['tests'], ['test_needs_the_server'], facts['must_keep'])
        self.assertFalse(flag.exists())  # and the servers were stopped after

    def test_both_timed_runs_of_the_gate_run_the_whole_gate_set_the_grade_runs(self):
        from adoption import adopt

        flag = Path(tempfile.mkdtemp()) / 'up'
        mock.patch.dict(os.environ, {'GATE_VALUE_FOR_ADOPT': 'present'}).start()
        self.addCleanup(mock.patch.stopall)
        gate = {  # its own set-up, its own server and the global set-up and fast check before it, as the grade runs it
            'name': 'all',
            'paths': ['**'],
            'cmd': 'test -f global.flag && test -f own.flag && test -f "%s" && test "$GATE_VALUE_FOR_ADOPT" = present'
            % flag,
            'setup_cmd': 'touch own.flag',
            'servers': ['db'],
        }
        recipe = server(
            script('touch "%s"; exec sleep 300' % flag), script('rm -f "%s"' % flag), ready='test -f "%s"' % flag
        )
        p = adopting(
            dict(
                test_cmd=gate['cmd'],  # the whole project's command, which the old runs ran alone
                gates=[gate],
                grade_setup_cmd='touch global.flag',
                fast_check_cmd='test -f global.flag',
                gate_env=['GATE_VALUE_FOR_ADOPT'],
                _servers={'db': recipe},
            )
        )
        sha = adopt.git(p.root, 'rev-parse', 'HEAD').stdout.strip()
        facts = adopt.gate(p.root, p.cfg(), sha)
        self.assertEqual([r['ok'] for r in facts['runs']], [True, True], facts)
        self.assertFalse(flag.exists())  # each run's servers stopped after it

    def test_a_grade_that_fails_after_every_command_passed_is_a_failing_gate_run_with_the_reason(self):
        from adoption import adopt

        why = 'the acceptance test of landed task 3 is gone from main'

        def grade(work, ref, rules, manifests, landed, cfg, log):
            log.extend(['$ python3 -m unittest', 'Ran 5 tests', 'exit 0'])
            return why

        p = adopting(dict(test_cmd='true'))
        sha = adopt.git(p.root, 'rev-parse', 'HEAD').stdout.strip()
        with mock.patch.object(adopt.mergejob, 'grade', grade):
            r, _ = adopt.timed(p.root, p.cfg(), sha, 'true')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(why, adopt._tail(r))


if __name__ == '__main__':
    unittest.main()
