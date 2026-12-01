"""A second run of the same Gradle test prints `> Task :test UP-TO-DATE` (or `FROM-CACHE` with the build cache on, even
after `cleanTest`) and runs no test, so the grade would refuse an honest build. Every command of the Gradle profile
carries `--rerun-tasks`, which makes the test task run whatever was run before; the two outputs are kept as recorded
and read as "did not run". Nothing here runs in a real account."""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import gateprofile, mergejob
from sfk.common import DEFAULTS, merge

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
GRADLE = json.loads((PROFILES / 'gradle.json').read_text())
FLAG = '--rerun-tasks'


def config():
    return merge(DEFAULTS, dict(GRADLE['settings'], gate_profile='gradle', _profiles={'gradle': GRADLE}))


def recorded(case):
    return (PROFILES / GRADLE['fixtures'][case]).read_text().splitlines()[1:]


class EveryGradleCommandReRunsTheTests(unittest.TestCase):
    def test_the_profiles_three_commands_carry_the_flag(self):
        commands = {
            'acceptance_test_cmd': GRADLE['settings']['acceptance_test_cmd'],
            'all_cmd': GRADLE['all_cmd'],
            'the canary': GRADLE['canary']['cmd'],
        }
        for name, cmd in commands.items():
            self.assertIn(' %s ' % FLAG, cmd, name)

    def test_the_command_the_gate_runs_for_a_test_file_carries_it(self):
        path = 'src/test/java/acceptance/T5/GreetTest.java'
        got = gateprofile.test_command(config(), path)
        self.assertEqual(got, 'gradle --no-daemon --console=plain %s test --tests acceptance.T5.GreetTest' % FLAG)

    def test_a_run_that_printed_up_to_date_or_from_cache_is_read_as_did_not_run_even_with_exit_zero(self):
        for case in ('empty-up-to-date', 'empty-from-cache'):
            lines = recorded(case)
            self.assertTrue(
                any(x.startswith('BUILD SUCCESSFUL') for x in lines), case
            )  # Gradle itself calls it a success
            self.assertEqual(mergejob.verdict(lines, 0, config()), 'did not run', case)

    def test_a_run_of_the_test_task_is_read_as_ran(self):
        lines = (PROFILES / 'fixtures' / 'gradle' / 'passed.txt').read_text().splitlines()[1:]
        self.assertEqual(mergejob.verdict(lines, 0, config()), 'passed')


if __name__ == '__main__':
    unittest.main()
