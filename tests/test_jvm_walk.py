"""The walk of a mature project with a JVM build, whole, in the fast set: set-up proves two gates, adoption and the
cut-over, a functional specification given ids and traced to the code, a spec held to the code map and to the stub
rule, a build that passes its own gate and is landed by the factory, the full run, a team pack whose server is
started, checked and stopped in the grade before the owner is asked, and a release that waits for the full run of
every gate and stops when the web gate fails. It is the third walk `factory demo` prints; each
rule in it has a removal case in tests/test_end_to_end.py."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the path)

from walk_jvm import JvmWalk


class TheJvmProjectWalkInTheFastSet(unittest.TestCase):
    def setUp(self):
        from helpers import need_openssl

        need_openssl()  # the walk signs the owner's approvals with the real openssl

    def test_every_step_of_the_jvm_project_walk_is_done(self):
        results = JvmWalk().run()
        self.assertEqual([r for r in results if r[1] != 'done'], [], results)


if __name__ == '__main__':
    unittest.main()
