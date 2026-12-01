"""What the spec writer is told about where its tests go and how they are run comes from the profile of the
gate that guards the task's code, not from the Python defaults; a writer of a compiled language is told about the
stub."""

import copy
import unittest

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG
from sfk import agents, common

ISSUE = {'number': 3, 'title': 't', 'body': 'b'}


def prompt(role='spec_writer', **raw):
    cfg = common.merge(copy.deepcopy(CFG), common.with_gate_profile(raw))
    for k in ('acceptance_tests', 'acceptance_test_cmd'):  # what the project's own settings left to its profile
        if k not in raw:
            cfg[k] = common.merge(
                common.DEFAULTS, cfg['_profiles'][raw.get('gate_profile', 'python-unittest')].get('settings', {})
            )[k]
    return ' '.join(agents.prompt(role, cfg, ISSUE, {}).split())


class SpecWriter(unittest.TestCase):
    def test_a_python_project_is_told_python_tests_and_no_stub(self):
        text = prompt()
        self.assertIn('named like tests/acceptance/**/test_*.py', text)
        self.assertIn('`python3 -m unittest {path}`', text)
        self.assertNotIn('smallest stub', text)

    def test_a_scala_project_is_told_scala_tests_the_sbt_command_and_the_stub(self):
        text = prompt(gate_profile='sbt')
        self.assertIn('src/test/scala/acceptance/**/*Spec.scala', text)
        self.assertIn('testOnly {class}', text)
        self.assertNotIn('test_*.py', text)
        self.assertIn('land the smallest stub of that class', text)
        self.assertIn('"stubs" in task.json', text)

    def test_a_typescript_project_is_told_its_own(self):
        text = prompt(gate_profile='ts-vitest')
        self.assertIn('tests/acceptance/**/*.test.ts', text)
        self.assertIn('npx vitest run {path}', text)
        self.assertNotIn('smallest stub', text)

    def test_a_project_with_several_gates_is_told_each_gates_tests_and_command_with_its_paths(self):
        gates = [
            {'name': 'jvm', 'paths': ['svc/**'], 'profile': 'sbt', 'cmd': 'sbt test'},
            {'name': 'web', 'paths': ['ui/**'], 'profile': 'ts-vitest', 'cmd': 'npx vitest run'},
            {'name': 'py', 'paths': ['jobs/**'], 'profile': 'python-pytest', 'cmd': 'pytest'},
        ]
        text = prompt(gate_profile='sbt', gates=gates)
        self.assertIn('src/test/scala/acceptance/**/*Spec.scala (for code in svc/**, gate jvm)', text)
        self.assertIn('tests/acceptance/**/*.test.ts (for code in ui/**, gate web)', text)
        self.assertIn('tests/acceptance/**/test_*.py (for code in jobs/**, gate py)', text)
        self.assertIn('`npx vitest run {path}` (gate web), `python3 -m pytest -q {path}`', text)
        self.assertIn('testOnly {class}"` (gate jvm), `npx vitest run {path}`', text)

    def test_the_recut_writer_is_told_the_same(self):
        self.assertIn('testOnly {class}', prompt('recut', gate_profile='sbt'))


if __name__ == '__main__':
    unittest.main()
