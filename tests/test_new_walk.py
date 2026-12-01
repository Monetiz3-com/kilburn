"""The walk of a new project, whole, in the fast set: from the first answer to production, the urgent fix, the held
card, the lesson and the parked card. It is the walk `factory demo` prints first. A rule added to what a plan, a spec or
a card must hold breaks this walk before it breaks anything else, so it runs before every push and not only in the
full set (the half-built walk is in tests/test_end_to_end.py)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the path)

from walk import Walk


class TheNewProjectWalkInTheFastSet(unittest.TestCase):
    def setUp(self):
        from helpers import need_openssl

        need_openssl()  # the walk signs the owner's approvals with the real openssl

    def test_every_step_of_the_new_project_walk_is_done(self):
        results = Walk().run()
        self.assertEqual([r for r in results if r[1] != 'done' and not r[1].startswith('waits for')], [], results)


if __name__ == '__main__':
    unittest.main()
