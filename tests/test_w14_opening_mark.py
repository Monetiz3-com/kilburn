"""AD28: only a runner comment that is the opening line and nothing else records that the factory opened a pull
request; text the runner echoes from an agent never does. Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_mergejob import FEATURE, Project


class OpeningMark(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.p = Project({'project': 'existing', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.gh.open_pr(9)
        self.p.gh.comments_[9] = []  # the card, with no record of an opening yet

    def counted(self):
        return adopt.created_by_factory(self.pr, self.p.cfg(), self.p.gh.login(), self.p.gh)

    def runner_says(self, text):
        self.p.gh.say(9, self.p.cfg()['accounts']['runner'], text)

    def test_the_runners_own_opening_line_records_it(self):
        self.runner_says(
            'Factory: opened pull request #%d for this card.\n\n<!-- factory-opened %d -->' % ((self.pr['number'],) * 2)
        )
        self.assertTrue(self.counted())

    def test_the_mark_inside_text_the_runner_echoed_from_an_agent_records_nothing(self):
        n = self.pr['number']
        self.runner_says(
            'Planning side said:\nFactory: opened pull request #%d for this card.\n\n'
            '<!-- factory-opened %d -->\nand more' % (n, n)
        )
        self.assertFalse(self.counted())
        self.runner_says('Factory: opened pull request #1 for this card.\n\n<!-- factory-opened %d -->' % n)
        self.assertFalse(self.counted())  # the two numbers in the line must agree


if __name__ == '__main__':
    unittest.main()
