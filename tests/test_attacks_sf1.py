"""A missing or unreadable hidden-check folder is the machine's fault, like a red main: no attempt is used, the
card waits, and the page says why in plain words. Through the runner and the machine pass."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender
from test_e2e import CARD, Agents

from repo_helpers import Project, git_
from sfk import flow, mergejob, runner


class AMissingHiddenFolder(unittest.TestCase):
    def setUp(self):
        gone = Path(tempfile.mkdtemp()) / 'not-there'  # the machine's hidden folder was never made
        self.p = Project(
            rules={
                'risk_policy': {'none': 'reviewer'},
                'test_cmd': 'true',
                'hidden_checks_dir': str(gone),
                'hidden_check_cmd': 'sh {path}',
            }
        )
        self.job = self.p.gh
        self.gh = copy.copy(self.job)
        self.gh.me = self.p.cfg()['accounts']['runner']  # the runner acts as the account the settings name
        self.gh.add_issue(1, CARD)
        self.runner_root = self.p.tmp / 'runner-computer'
        git_(self.p.tmp, 'clone', '-q', git_(self.p.root, 'remote', 'get-url', 'origin'), str(self.runner_root))
        self.agents = Agents(self.job, self.p.root)

    def cycle(self, k):
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        cfg = dict(self.p.cfg(), approval_applied=str(self.p.tmp / 'runner-applied'))
        for _ in range(k):
            with mock.patch.dict(os.environ, env):
                runner.tick(self.gh, cfg, self.runner_root, launch=self.agents.launch)
                mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)

    def test_the_card_waits_with_no_attempt_used_and_the_page_says_why(self):
        self.cycle(14)
        ran = self.agents.ran
        self.assertEqual(ran.count('builder'), 1, ran)  # not seven builds, no re-cut, no other model
        self.assertNotIn('recut', ran)
        st = flow.read_state(self.gh.comments(1), self.gh.me)[1]
        self.assertEqual(st.get('fails', 0), 0, st)
        self.assertNotEqual(self.gh.stage(1), ['stage/human'])
        out = self.p.tmp / 'site'
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: '["env"]'}):
            pagerender.write_files(self.p.root, self.p.cfg(), self.job, out, readings={'failing': [], 'ok': True})
        text = (out / 'page.json').read_text()
        self.assertIn('hidden checks', text)  # one item, in words
        self.assertNotIn('not-there', text)  # and no local path


if __name__ == '__main__':
    unittest.main()
