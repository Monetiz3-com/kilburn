"""KI-23: more of the signs shared build servers set in the environment are read: each marker below refuses `run` and
`machine`, as the earlier ones do, and a marker that holds nothing, `0` or `false` refuses nothing."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import runner

MORE = (  # each: the variable, and the server that sets it
    'GO_PIPELINE_NAME',  # GoCD
    'GO_SERVER_URL',  # GoCD
    'bamboo_buildKey',  # Bamboo
    'BITRISE_IO',  # Bitrise
    'HARNESS_BUILD_ID',  # Harness
    'JB_SPACE_EXECUTION_NUMBER',  # JetBrains Space
    'GITEA_ACTIONS',  # Gitea and Forgejo actions
    'TASKCLUSTER_ROOT_URL',  # Taskcluster
    'EAS_BUILD',  # Expo
    'BUILD_BUILDID',  # Azure DevOps
    'NETLIFY',  # Netlify
    'VERCEL',  # Vercel
    'SCREWDRIVER',  # Screwdriver
    'NEVERCODE',  # Nevercode
    'HEROKU_TEST_RUN_ID',  # Heroku CI
)


class MoreBuildServersAreRefused(unittest.TestCase):
    def test_each_new_marker_refuses_and_names_itself(self):
        for mark in MORE:
            with self.subTest(mark=mark):
                said = runner.ci_refused({mark: 'true'})
                self.assertIsNotNone(said, mark)
                self.assertIn(mark, said)

    def test_a_marker_that_holds_nothing_zero_or_false_refuses_nothing(self):
        for mark in MORE:
            for value in ('', '0', 'false', 'False'):
                self.assertIsNone(runner.ci_refused({mark: value}), (mark, value))

    def test_a_variable_an_owners_own_machine_may_set_is_not_a_marker(self):
        for name in ('BUILD_NUMBER', 'BUILD_ID', 'HOME', 'USER', 'PATH', 'RENDER'):
            self.assertIsNone(runner.ci_refused({name: '1'}), name)

    def test_netlify_and_vercel_say_how_to_run_from_a_plain_shell_and_the_others_do_not(self):
        for name in ('NETLIFY', 'VERCEL'):
            self.assertIn('plain shell', runner.ci_refused({name: 'true'}), name)
        self.assertNotIn('plain shell', runner.ci_refused({'BITRISE_IO': 'true'}))


if __name__ == '__main__':
    unittest.main()
