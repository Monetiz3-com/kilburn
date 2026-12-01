"""Nothing on the issue page is cut with a bare ellipsis or silently left out, and a release is named by
what it holds, not by a commit hash. Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

from test_mergejob import FEATURE, Project

from sfk import page


class WhatThePageSays(unittest.TestCase):
    def body(self, notes=()):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        with mock.patch.object(page, 'first_items', lambda *a, **k: [('held', x) for x in notes]):
            return page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[0]

    def test_a_long_first_item_is_cut_where_a_word_ends_and_says_so(self):
        long_item = 'Something needs a look. ' + 'The check names this part of the work. ' * 60
        body = self.body(notes=[long_item])
        self.assertNotIn('…', body)
        self.assertIn('(cut short)', body)

    def test_more_than_eight_roadblocks_say_how_many_are_left_out(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        failing = ['measure_%d' % n for n in range(11)]
        body = page.compute(p.root, p.cfg(), p.gh, {'failing': failing, 'ok': False})[0]
        self.assertIn('- and 3 more', body.split('## Roadblocks')[1])

    def test_more_than_eight_first_items_say_how_many_are_left_out(self):
        body = self.body(notes=['item number %d needs a look' % n for n in range(11)])
        self.assertIn('- and 3 more', body.split('## Waiting for the owner')[0])


class AGateRedOnMainIsSaidOnThePage(unittest.TestCase):
    def test_adoption_that_found_the_tests_failing_puts_it_on_the_page(self):
        from adoption import adopt
        from test_page import commit

        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project({'page_issue': 7, 'test_cmd': 'false', 'project': 'existing'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        adopt.run(p.root, p.cfg(), p.gh, out=lambda *_: None)
        commit(
            p.root, adopt.AS_IS, (p.root / adopt.AS_IS).read_text(), 1_800_000_000
        )  # it reaches main like any plan file
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any("The project's own tests fail on main as it is" in x for x in data['first']), data['first'])


if __name__ == '__main__':
    unittest.main()
