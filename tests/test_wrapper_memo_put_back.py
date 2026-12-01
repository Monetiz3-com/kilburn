"""What the merge job last heard of a wrapper is kept for thirty seconds (`mergejob.WRAPPER_ASKED`), and a test that
leaves a refusal there would decide the grade of the next test that sets the same wrapper, if it runs within them. Every
test is run so that the memory is as empty after it as it was before (tests/_paths.py)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import mergejob


class Leaves(unittest.TestCase):
    def test_it(self):
        mergejob.WRAPPER_ASKED[(('env',), ())] = (1e12, 'a refusal that a test left behind')


class TheMemoryOfAWrapperIsPutBack(unittest.TestCase):
    def test_a_refusal_a_test_leaves_is_gone_when_the_next_test_starts(self):
        mergejob.WRAPPER_ASKED.clear()
        result = unittest.TestResult()
        Leaves('test_it').run(result)
        self.assertEqual(result.errors + result.failures, [])
        self.assertEqual(mergejob.WRAPPER_ASKED, {})


if __name__ == '__main__':
    unittest.main()
