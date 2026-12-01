"""The release tests' set-up (a repository, a staging and a production that are shell scripts) for tests that belong to
the fast set: `test_release.Release` is marked slow and carries its own twenty tests, which a subclass would run again.
Here one Release is built per test and its methods are lent to the case. Nothing runs in a real account."""

import unittest

import test_release


class Fast(unittest.TestCase):
    def setUp(self):
        self._release = test_release.Release('test_a_landing_with_a_passing_verify_is_marked_verified_on_that_version')
        self._release.setUp()

    def __getattr__(self, name):  # only what the case itself does not have: the harness's attributes and helpers
        if '_release' not in self.__dict__:
            raise AttributeError(name)
        return getattr(self._release, name)
