"""The reader of a runner's output (`ran no test`, `did not run`) answers every supported Python's real unittest output
and pytest's the same way: a failing test ran; an empty run, an import or syntax error and a runner that is not
installed did not. The outputs are recorded fixtures (tests/runner_outputs.py), so a next format change is caught
without that Python installed."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from runner_outputs import MISSING_RUNNER, PYTEST, UNITTEST

from sfk import mergejob
from sfk.common import DEFAULTS


def ran(lines):
    return any(re.search(p, x) for p in DEFAULTS['acceptance_ran_patterns'] for x in lines)


def did_not_run(lines):
    return mergejob.norun_line(lines, DEFAULTS['acceptance_norun_patterns'])


class EveryRunnersOwnWords(unittest.TestCase):
    def table(self):
        return list(UNITTEST.items()) + list(PYTEST.items())

    def test_a_failing_test_ran_and_failed_by_running_on_every_python_and_runner(self):
        for name, row in self.table():
            with self.subTest(name):
                self.assertTrue(ran(row['failing']), row['failing'])
                self.assertEqual(did_not_run(row['failing']), '')

    def test_an_empty_run_an_import_error_and_a_syntax_error_did_not_run(self):
        for name, row in self.table():
            for case in ('empty', 'import', 'syntax'):
                with self.subTest('%s %s' % (name, case)):
                    self.assertTrue(did_not_run(row[case]), row[case])

    def test_a_runner_that_is_not_installed_did_not_run_and_is_named_so(self):
        self.assertTrue(did_not_run(MISSING_RUNNER))
        self.assertFalse(ran(MISSING_RUNNER))


if __name__ == '__main__':
    unittest.main()
