"""Every test that runs a loop to its own end has a pass limit and fails with a message, so a
loop that stopped ending would fail the suite instead of hanging it."""

import re
import unittest
from pathlib import Path

from helpers import pass_limit

TESTS = Path(__file__).resolve().parent
CALL = re.compile(r'\b(?:machine|runner|mergejob)\.loop\((.{0,200})', re.S)
LIMIT = re.compile(r'more than \d+ passes and it has not stopped|pass_limit\(')


class A17EveryLoopTestHasAPassLimit(unittest.TestCase):
    def test_a_loop_test_that_does_not_use_once_names_a_pass_limit_and_its_message(self):
        bad = []
        for path in sorted(TESTS.glob('test_*.py')):
            if path.name == Path(__file__).name:
                continue
            text = path.read_text()
            for m in CALL.finditer(text):
                if 'once=True' in m.group(1):
                    continue
                if not LIMIT.search(text):
                    bad.append('%s: %s' % (path.name, m.group(0).splitlines()[0]))
        self.assertEqual(bad, [], 'a loop test without a pass limit would hang the suite if the loop stopped ending')

    def test_the_helper_fails_with_a_message_after_the_limit(self):
        calls = []
        sleep = pass_limit(calls.append, 3, 'the loop')
        for _ in range(3):
            sleep(1)
        with self.assertRaises(AssertionError) as caught:
            sleep(1)
        self.assertIn('the loop: more than 3 passes and it has not stopped', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
