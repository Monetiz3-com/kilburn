"""A6 (G9, audit): the same failure twice moves the card up the ladder without a third run. Through the runner and
the machine pass: the builder's version fails the test command with the same first failing line two times (a new
head each time); the card goes to the re-cut at once, and the builder is not run a third time first."""

import copy
import os
import unittest
from unittest import mock

from test_e2e import CARD, Agents

from repo_helpers import Project, git_
from sfk import mergejob, runner

# the project's tests: the export must say "good"; a wrong one fails with one fixed first line
TEST_CMD = (
    'test ! -f src/export.txt || grep -q good src/export.txt || '
    '{ echo "FAIL export is wrong"; echo "more detail"; exit 1; }'
)


class SameFailureTwice(unittest.TestCase):
    def setUp(self):
        self.p = Project(rules={'risk_policy': {'none': 'reviewer'}, 'test_cmd': TEST_CMD})
        self.job = self.p.gh
        self.gh = copy.copy(self.job)
        self.gh.me = self.p.cfg()['accounts']['runner']  # the runner acts as the account the settings name
        self.gh.add_issue(1, CARD)
        self.runner_root = self.p.tmp / 'runner-computer'  # the runner is on another computer
        git_(self.p.tmp, 'clone', '-q', git_(self.p.root, 'remote', 'get-url', 'origin'), str(self.runner_root))
        self.agents = Agents(self.job, self.p.root)
        self.builds = 0
        real = self.agents.builder

        def builder(text, cwd):
            self.builds += 1
            self.agents.build = {'src/export.txt': 'bad %d\n' % self.builds}  # a new head, the same failure
            real(text, cwd)

        self.agents.builder = builder
        self.agents.recut = lambda text, cwd: None

    def cycle(self, k):
        out = []
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        for _ in range(k):
            with mock.patch.dict(os.environ, env):
                out += runner.tick(
                    self.gh,
                    dict(self.p.cfg(), approval_applied=str(self.p.tmp / 'ra')),
                    self.runner_root,
                    launch=self.agents.launch,
                )
                out += mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)
        return out

    def test_the_same_first_failing_line_twice_goes_to_the_re_cut_with_no_third_builder_run(self):
        out = self.cycle(14)
        ran = self.agents.ran
        self.assertEqual(ran[3:6], ['builder', 'builder', 'recut'], ran)  # the re-cut follows the second run
        self.assertTrue(
            any(
                'ran recut: out of attempts, so the planning side re-cuts the task once: the same failure twice' in x
                for x in out
            ),
            out,
        )


if __name__ == '__main__':
    unittest.main()
