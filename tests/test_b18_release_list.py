"""A release step written as a list runs, as one written as text does (the one way to run a project's command)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_release
from test_release import script


class AListStep(unittest.TestCase):
    setUp = test_release.Release.setUp
    log_lines = test_release.Release.log_lines
    main = test_release.Release.main
    land = test_release.Release.land
    stage = test_release.Release.stage

    def test_a_staging_and_a_verify_command_written_as_lists_run_through_the_machine_pass(self):
        self.cfg['staging_cmd'] = [script('echo "staging-list $1" >> "%s"' % self.log), 'arg one']
        self.cfg['verify_cmd'] = [script('exit 0')]
        self.assertEqual(self.stage(self.land('T1')), 'verified')
        self.assertIn('staging-list arg one', self.log_lines())


if __name__ == '__main__':
    unittest.main()
