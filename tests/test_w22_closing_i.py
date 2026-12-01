"""The full set picks up each of the six removal modules of the walk: the runner's own discovery finds them, each holds
tests, and every one of those is slow, so the fast set leaves them out and only the full set runs them."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import fast

SIX = ['test_end_to_end_removals_%d' % n for n in range(1, 7)]


class TheRemovalModulesAreInTheFullSet(unittest.TestCase):
    def test_each_of_the_six_is_found_holds_tests_and_is_left_out_of_the_fast_set(self):
        for name in SIX:
            tests = list(fast.flatten(unittest.defaultTestLoader.loadTestsFromName(name)))
            self.assertTrue(tests, name + ' holds no test, so the full set would run nothing of it')
            self.assertTrue(all(fast.is_slow(t) for t in tests), name + ' has a test the fast set would run')

    def test_the_runners_discovery_names_all_six(self):
        found = {fast.module_of(t) for t in fast.discovered()}
        self.assertEqual([n for n in SIX if n not in found], [])


if __name__ == '__main__':
    unittest.main()
