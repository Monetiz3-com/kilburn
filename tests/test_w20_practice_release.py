"""A practice project (no container wrapper) stages and releases after a landing, as a real one does; a real project
without the wrapper still does not. Through the machine pass."""

import os
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob


class Staging(unittest.TestCase):
    def machine(self, mode, wrapper):
        env = {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': wrapper}
        with mock.patch.dict(os.environ, env):
            log = Path(self.tmp) / 'log'
            p = Project(
                {
                    'test_cmd': 'true',
                    'mode': mode,
                    'staging_cmd': 'sh -c "echo staged >> %s"' % log,
                    'verify_cmd': 'true',
                },
                files=FEATURE,
            )
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
            return log.exists(), p

    def setUp(self):
        import tempfile

        self.tmp = tempfile.mkdtemp()

    def test_a_practice_project_with_no_wrapper_stages_the_landed_version(self):
        staged, _ = self.machine('practice', '')
        self.assertTrue(staged)

    def test_a_real_project_with_no_wrapper_stages_nothing(self):
        staged, _ = self.machine('real', '')
        self.assertFalse(staged)


if __name__ == '__main__':
    unittest.main()
