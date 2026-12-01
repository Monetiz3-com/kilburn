"""A gate's own profile judges its tests: on a project of a web gate and an API gate with different test tools, what
says a test ran, did not run or did not compile, and the command that runs one test, are the profile of the gate the
test belongs to, never the project's one `gate_profile`. Through the real grade of a spec's new acceptance test."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, manifest
from sfk import common, gateprofile

JEST_FAILED = 'FAIL tests/acceptance/api/greet.test.ts\n  greets\n    x says hi\nTests:       1 failed, 1 total\n'
JEST_NOT_RUN = (
    "FAIL tests/acceptance/api/greet.test.ts\n  Test suite failed to run\n    Cannot find module '../../src/greet'\n"
    'Tests:       0 total\n'
)
VITEST_FAILED = (
    ' FAIL  tests/acceptance/web/greet.test.ts > greets\nAssertionError: x\n      Tests  1 failed | 0 passed (1)\n'
)
SBT_NOT_COMPILED = (
    '[info] compiling 1 Scala source ...\n'
    '[error] /w/src/test/scala/acceptance/GreetSpec.scala:3:12: object acme is not a member\n'
    '[error] (Test / compileIncremental) Compilation failed\n'
    '[error] Total time: 2 s\n'
)
WEB, API = 'tests/acceptance/T5/web.test.ts', 'tests/acceptance/T5/api.test.ts'
SCALA = 'api/src/test/scala/acceptance/T5/GreetSpec.scala'


class ToolCase(unittest.TestCase):
    def setUp(self):
        self.bin, self.log, self.out = (
            Path(tempfile.mkdtemp()),
            Path(tempfile.mkdtemp()) / 'argv',
            Path(tempfile.mkdtemp()) / 'out',
        )
        for tool in ('npx', 'sbt'):  # stand-in test tools: they say what they were asked and print what the test says
            (self.bin / tool).write_text(
                '#!/bin/sh\necho "%s $*" >> %s\nfor last; do :; done\n'
                'case "$(cat "$last" 2>/dev/null)" in *stub*) exit 0;; esac\ncat %s\nexit 1\n'
                % (tool, self.log, self.out)
            )
            (self.bin / tool).chmod(0o755)
        env = {
            'FACTORY_SCAN_NO_LOCAL': '1',
            'FACTORY_GRADE_WRAPPER': '["env"]',
            'PATH': '%s:%s' % (self.bin, os.environ['PATH']),
        }
        mock.patch.dict(os.environ, env).start()
        self.addCleanup(mock.patch.stopall)

    def asked(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class TheGateOwnProfileJudges(ToolCase):
    def graded(self, test, output, api_profile='ts-jest'):
        """The line the merge job says of a spec that adds `test` (in the web gate or the API gate): the project's own
        profile is vitest's, the API gate names another."""
        self.out.write_text(output)
        gates = [
            {'name': 'web', 'paths': ['**/web.test.ts'], 'profile': 'ts-vitest', 'cmd': 'true'},
            {'name': 'api', 'paths': ['**/api.test.ts', 'api/**'], 'profile': api_profile, 'cmd': 'true'},
        ]
        own = {k: v for k, v in common.gate_profiles()['ts-vitest']['settings'].items() if k in gateprofile.JUDGED}
        rules = (
            dict(  # the project's profile is vitest's: the test rules shared by the project helpers must not hide it
                own,
                gate_profile='ts-vitest',
                gates=gates,
                acceptance_tests=['tests/acceptance/**/*.test.ts', '**/src/test/scala/acceptance/**/*Spec.scala'],
            )
        )
        p = Project(rules)
        p.main_commit('code', {'src/greet.ts': 'export const hello = () => "hi";\n'})
        cmd = 'npx vitest run %s' % test if test == WEB else 'npx jest %s' % test
        spec = manifest('T5', ['src/**'], cmd)
        p.pr('T5.s', dict(spec, **{test: "import { test } from 'x';\ntest('x', () => {});\n"}))
        return p.run()[0][0]

    def test_the_command_that_runs_a_test_is_its_gates(self):
        self.graded(WEB, VITEST_FAILED)
        self.assertIn('npx vitest run %s' % WEB, self.asked())
        self.log.unlink()
        self.graded(API, JEST_FAILED)
        self.assertIn('npx jest %s' % API, self.asked())
        self.assertFalse([x for x in self.asked() if 'vitest' in x])  # never the project's command for the API gate

    def test_what_says_a_test_ran_is_its_gates(self):
        self.assertIn(
            'waiting for approvals', self.graded(API, JEST_FAILED)
        )  # jest's line is a result for the API gate
        out = self.graded(WEB, JEST_FAILED)  # the same lines mean nothing to the web gate's tool
        self.assertIn('did not run to a verdict', out)

    def test_what_says_a_test_did_not_run_is_its_gates(self):
        out = self.graded(API, JEST_NOT_RUN)
        self.assertIn('did not run', out)
        self.assertIn('Test suite failed to run', out)
        self.assertNotIn('did not run to a verdict', out)  # not vitest's patterns missing jest's words

    def test_what_says_a_test_did_not_compile_is_its_gates(self):
        out = self.graded(SCALA, SBT_NOT_COMPILED, api_profile='sbt')
        self.assertIn('did not run', out)
        self.assertIn('Compilation failed', out)
        self.assertNotIn('did not run to a verdict', out)  # not the project's patterns missing sbt's words


class OneSpecOneTestTool(ToolCase):
    """A spec has one judging command: its tests may not belong to gates that use different test tools."""

    def spec_of(self, tests, output):
        self.out.write_text(output)
        gates = [
            {'name': 'web', 'paths': ['**/web.test.ts'], 'profile': 'ts-vitest', 'cmd': 'true'},
            {'name': 'api', 'paths': ['**/api.test.ts', '**/api2.test.ts'], 'profile': 'ts-jest', 'cmd': 'true'},
            {'name': 'api2', 'paths': ['**/api3.test.ts'], 'profile': 'ts-jest', 'cmd': 'true'},
        ]
        own = {k: v for k, v in common.gate_profiles()['ts-vitest']['settings'].items() if k in gateprofile.JUDGED}
        p = Project(
            dict(own, gate_profile='ts-vitest', gates=gates, acceptance_tests=['tests/acceptance/**/*.test.ts'])
        )
        p.main_commit('code', {'src/greet.ts': 'export const hello = () => "hi";\n'})
        spec = manifest('T5', ['src/**'], 'npx vitest run ' + tests[0])
        files = {t: "import { test } from 'x';\ntest('x', () => {});\n" for t in tests}
        p.pr('T5.s', dict(spec, **files))
        return p.run()[0][0]

    BOTH = VITEST_FAILED + JEST_FAILED

    def test_tests_under_gates_of_different_tools_are_refused_in_the_plan_checks_words(self):
        out = self.spec_of([WEB, API], self.BOTH)
        self.assertIn('its tests belong to gates that use different test tools (ts-jest, ts-vitest)', out)
        self.assertIn('cut the task by gate', out)

    def test_tests_under_two_gates_of_the_same_tool_are_not_refused(self):
        out = self.spec_of([API, 'tests/acceptance/T5/api3.test.ts'], JEST_FAILED)
        self.assertNotIn('different test tools', out)


if __name__ == '__main__':
    unittest.main()
