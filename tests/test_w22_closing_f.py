"""A name in `gate_env` is passed to a graded command only while its value on this machine does not look like a secret;
what is not passed is said in the command's log, and a harmless value still reaches the command."""

import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import mergejob
from sfk.common import DEFAULTS, merge

TOKEN = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'


class AGateEnvironmentValue(unittest.TestCase):
    def run_gate(self, values):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, values).start()
        cfg = merge(DEFAULTS, {'gate_env': sorted(values)})
        log = []
        cmd = 'echo "A=$GATE_VALUE_A B=$GATE_VALUE_B"'  # the command a grade, the proof and a release run through
        mergejob.run_cmd(cmd, tempfile.mkdtemp(), cfg, log)
        return '\n'.join(log)

    def test_a_value_that_looks_like_a_secret_is_not_passed_and_is_said(self):
        log = self.run_gate({'GATE_VALUE_A': '-Xmx2g', 'GATE_VALUE_B': TOKEN})
        self.assertIn('A=-Xmx2g B=\n', log + '\n')  # the harmless one reaches the command, the other does not
        self.assertIn('gate_env: GATE_VALUE_B is not passed: its value looks like a secret', log)
        self.assertNotIn(TOKEN, log)  # the value is never written down

    def test_harmless_values_are_all_passed_and_nothing_is_said(self):
        log = self.run_gate({'GATE_VALUE_A': '-Xmx2g', 'GATE_VALUE_B': '/opt/jdk'})
        self.assertIn('A=-Xmx2g B=/opt/jdk', log)
        self.assertNotIn('is not passed', log)


if __name__ == '__main__':
    unittest.main()
