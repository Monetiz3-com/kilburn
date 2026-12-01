"""The runner's pass writes the stopped page inside its never-fatal guard: a GitHub error writing it is said, not
raised. Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

from test_mergejob import FEATURE, Project

from sfk import release, runner
from sfk.common import FactoryError, load_config


class AfterPassStopped(unittest.TestCase):
    def test_a_github_error_while_writing_the_stopped_page_is_said_not_raised(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        p = Project({'checks_on': 'runner', 'page_issue': 7}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.main_commit('broken rules', {'.factory/config.json': {'risk_policy': {'security': 'nonsense'}}})
        local, said = dict(load_config(p.root), checks_on='runner', page_issue=7), []
        with mock.patch.object(p.gh, 'set_issue_body', side_effect=FactoryError('GitHub is down')):
            runner.after_pass(p.gh, local, p.root, out=said.append)  # does not raise
        self.assertTrue(any('stopped page was not written' in x for x in said), said)

    def test_release_rollbacks_needs_its_settings(self):
        with self.assertRaises(TypeError):
            release.rollbacks(None, 'a' * 40)


if __name__ == '__main__':
    unittest.main()
