"""No test waits for a person: a test run started by hand in a terminal gives every test an empty standard input, as
any other run does, so a test that reaches a typed question gets no answer at once instead of waiting forever."""

import os
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHILD = 'import os, sys; sys.path.insert(0, %r); import _paths; print(os.isatty(0), sys.stdin.isatty())' % str(HERE)


@unittest.skipUnless(hasattr(os, 'openpty'), 'needs a terminal of its own')
class InATerminal(unittest.TestCase):
    def run_with_a_terminal(self, code):
        main, side = os.openpty()
        try:
            r = subprocess.run([sys.executable, '-c', code], stdin=side, capture_output=True, text=True, timeout=60)
        finally:
            os.close(main)
            os.close(side)
        return r.stdout.split()

    def test_a_test_started_in_a_terminal_reads_an_empty_input(self):
        self.assertEqual(self.run_with_a_terminal(CHILD), ['False', 'False'])

    def test_without_the_test_setup_the_same_input_is_a_terminal(self):  # the control: the terminal is real
        self.assertEqual(
            self.run_with_a_terminal('import os, sys; print(os.isatty(0), sys.stdin.isatty())'), ['True', 'True']
        )


if __name__ == '__main__':
    unittest.main()
