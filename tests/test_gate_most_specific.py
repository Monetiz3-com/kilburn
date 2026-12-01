"""The gate of a file is the most specific gate that holds it, never the first listed: in a project whose root is a
Scala build with a Python folder and a web folder (the gates set-up writes for it), a Python acceptance test and a
TypeScript one are each in scope and judged by their own tool, a Scala one by sbt, and a tie is refused naming both."""

import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_gate_own_profile import ToolCase

from repo_helpers import Project, git_, manifest
from sfk import common, gateprofile

FAILING = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(False)\n'
PY = 'tests/acceptance/T5/test_x.py'
TS = 'tests/acceptance/T5/x.test.ts'
SCALA = 'src/test/scala/acceptance/T5/GreetSpec.scala'


def written_gates():
    """The gates set-up writes for a root Scala build with a Python folder and a web folder."""
    root = Path(tempfile.mkdtemp())
    for name, text in {
        'build.sbt': 'name := "x"\n',
        'py/pyproject.toml': '[tool.pytest.ini_options]\n',
        'web/package.json': '{"scripts": {"test": "vitest"}, "devDependencies": {"vitest": "1"}}\n',
        'web/package-lock.json': '{}\n',
    }.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    gates = wizard.find_gates(root)
    shutil.rmtree(root)
    return gates


class TheMostSpecificGateGuardsAFile(ToolCase):
    def project(self, gates=None):
        sbt = common.gate_profiles()['sbt']['settings']
        own = {k: v for k, v in sbt.items() if k in gateprofile.JUDGED}
        gates = [dict(g, cmd='true', setup_cmd='') for g in gates or written_gates()]
        return Project(dict(own, map='on', gate_profile='sbt', gates=gates, acceptance_tests=sbt['acceptance_tests']))

    def graded(self, tests, gates=None, paths=('src/**',), cmd='python3 -m unittest '):
        p = self.project(gates)
        p.main_commit('code', {'src/greet.py': 'def hello():\n    return "hi"\n'})
        first = next(iter(tests))
        p.pr('T5.s', dict(manifest('T5', list(paths), cmd + first), **tests))
        return p.run()[0][0]

    def test_the_root_gate_does_not_hold_what_a_narrower_gate_holds(self):
        cfg = self.project().cfg()
        self.assertEqual(gateprofile.gate_of(cfg, 'py/src/a.py')['name'], 'python-py')
        self.assertEqual(gateprofile.gate_of(cfg, 'web/src/a.ts')['name'], 'npm-web')
        self.assertEqual(gateprofile.gate_of(cfg, 'src/main/A.scala')['name'], 'sbt')

    def test_a_python_acceptance_test_is_in_scope_and_judged_by_pytest(self):
        self.assertIn('waiting for approvals', self.graded({PY: FAILING}, cmd='python3 -m pytest -q '))

    def test_a_typescript_acceptance_test_is_judged_by_its_own_tool(self):
        self.out.write_text(' Tests  1 failed (1)\n')
        out = self.graded({TS: 'test("x", () => {});\n'}, cmd='npx vitest run ')
        self.assertIn('waiting for approvals', out)
        self.assertIn('npx vitest run ' + TS, self.asked())

    def test_a_scala_test_is_still_judged_by_sbt(self):
        cfg = self.project().cfg()
        self.assertEqual(gateprofile.gate_of(cfg, SCALA)['name'], 'sbt')
        self.assertEqual(gateprofile.settings_of(cfg, SCALA)['gate_profile'], 'sbt')

    def test_a_python_change_runs_its_gate_and_the_root_gate_whose_paths_hold_it(self):
        p = self.project()
        p.main_commit('code', {'py/a.py': 'x = 1\n'})
        git_(p.root, 'fetch', '-q', 'origin')
        names = [g['name'] for g in gateprofile.touched_gates(p.cfg(), p.root, ['py/a.py'], 'origin/main')]
        self.assertEqual(names, ['sbt', 'python-py'])  # a gate's paths mean what they say

    def test_two_gates_that_name_a_test_equally_are_a_tie_refused_naming_both(self):
        gates = [
            {'name': 'one', 'paths': ['svc/**'], 'profile': 'python-pytest', 'cmd': 'true'},
            {'name': 'two', 'paths': ['svc/**'], 'profile': 'python-pytest', 'cmd': 'true'},
        ]
        out = self.graded({PY: FAILING}, gates)
        self.assertIn('belongs to gates one and two equally', out)


if __name__ == '__main__':
    unittest.main()
