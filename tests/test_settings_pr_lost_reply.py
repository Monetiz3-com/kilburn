"""A settings pull request whose opening reply is lost on the way back: the pull request is on GitHub, the kit is told
it failed. The same command run again finds that pull request by its branch and uses it: one pull request, never two,
and its number is the one the rerun reports."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import publish

from fake import FakeGitHub
from sfk.common import FactoryError

PATH = '.factory/config.json'


class ALostReplyIsNotALostPullRequest(unittest.TestCase):
    def setUp(self):
        self.gh, self.said = FakeGitHub(), []
        self.gh.create_branch('main', 'x')
        self.gh.pushed['main'][PATH] = json.dumps({'main': 'main'}) + '\\n'
        self.files = [(PATH, json.dumps({'main': 'main', 'a': 1}) + '\\n')]

    def go(self):
        return publish.open_settings_pr(self.gh, 'main', self.files, self.said.append)

    def test_the_rerun_after_a_lost_reply_finds_the_pull_request_it_made_and_opens_no_second(self):
        self.gh.fail('create_pr', 'HTTP 502 Bad Gateway', times=1, after=True)
        with self.assertRaises(FactoryError):
            self.go()
        made = [p for p in self.gh.prs_for_branch('factory/setup') if p.get('state', 'open') == 'open']
        self.assertEqual(len(made), 1)  # it is on GitHub, though the kit was told it failed
        number = self.go()
        self.assertEqual(number, made[0]['number'])  # the rerun reports that one
        after = [p for p in self.gh.prs_for_branch('factory/setup') if p.get('state', 'open') == 'open']
        self.assertEqual([p['number'] for p in after], [made[0]['number']])
        self.assertTrue(any('is already open' in x for x in self.said), self.said)

    def test_control_without_a_lost_reply_the_number_is_the_one_opened(self):
        number = self.go()
        self.assertEqual(number, self.gh.prs_for_branch('factory/setup')[0]['number'])


if __name__ == '__main__':
    unittest.main()
