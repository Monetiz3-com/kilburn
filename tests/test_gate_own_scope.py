"""A gate's own profile says which of its files are acceptance tests: in a project with a Scala gate and a Python gate,
a task under the Python gate writes and is judged by a Python test, and the wrong tool's file under a gate is refused
in words that name the gate. Through the real grade of a spec's new acceptance test."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, manifest
from sfk import common, gateprofile

FAILING = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(False)\n'
PY = 'tests/acceptance/T5/test_x.py'
SCALA = 'tests/acceptance/T5/src/test/scala/acceptance/GreetSpec.scala'


class TheScopeIsTheGatesOwn(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def project(self):
        gates = [
            {'name': 'jvm', 'paths': ['jvm/**'], 'profile': 'sbt', 'cmd': 'true'},
            {'name': 'py', 'paths': ['tests/acceptance/**'], 'profile': 'python-unittest', 'cmd': 'true'},
        ]
        sbt = common.gate_profiles()['sbt']['settings']  # the project's own profile is sbt's: its tests are Scala
        own = {k: v for k, v in sbt.items() if k in gateprofile.JUDGED}
        return Project(dict(own, gate_profile='sbt', gates=gates, acceptance_tests=sbt['acceptance_tests']))

    def graded(self, tests):
        p = self.project()
        p.main_commit('code', {'src/greet.py': 'def hello():\n    return "hi"\n'})
        first = next(iter(tests))
        p.pr('T5.s', dict(manifest('T5', ['src/**'], 'python3 -m unittest ' + first), **tests))
        return p.run()[0][0]

    def test_a_python_test_under_the_python_gate_is_in_scope_and_judged_by_unittest(self):
        out = self.graded({PY: FAILING})
        self.assertIn(
            'waiting for approvals', out
        )  # in scope, ran by unittest and failed by running: a proper new test

    def test_the_wrong_tools_file_under_a_gate_is_refused_naming_the_gate(self):
        out = self.graded({SCALA: 'class GreetSpec\n'})
        self.assertIn('belongs to gate py, whose test tool is python-unittest', out)
        self.assertIn(SCALA, out)

    def test_the_scope_is_the_union_of_every_gates_tests_and_each_gates_own_is_kept_apart(self):
        cfg = self.project().cfg()
        self.assertIn('tests/acceptance/**/test_*.py', cfg['acceptance_tests'])  # the Python gate's
        self.assertIn('**/src/test/scala/acceptance/**/*Spec.scala', cfg['acceptance_tests'])  # the project's own
        self.assertEqual(gateprofile.own_tests(cfg, PY), common.DEFAULTS['acceptance_tests'])
        self.assertEqual(gateprofile.own_tests(cfg, 'jvm/x'), cfg['_project_tests'])


if __name__ == '__main__':
    unittest.main()
