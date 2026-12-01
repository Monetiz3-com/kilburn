"""Two texts that had no test: the web page's 'Waiting' section shows why a press was refused, and the
red-main item says the plain no-button sentence. Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender
from test_mergejob import FEATURE, Project
from test_page_file import data, row

from sfk import mergejob, page


class WebPage(unittest.TestCase):
    def test_a_card_whose_press_was_refused_is_listed_waiting_with_the_reason(self):
        rows = [row(1, title='Export', refused='your earlier approve was for another version')]
        html = pagerender.render_html(data(rows), {}, ())
        self.assertIn('your earlier approve was for another version', html.split('<h2>Waiting</h2>')[1])


class RedMain(unittest.TestCase):
    def test_a_main_red_twice_offers_a_press_that_says_the_command_where_there_are_no_buttons(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()
        p = Project({'page_issue': 7, 'test_cmd': 'false'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for _ in range(2):  # red on the first run, red again on the second
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        _, got = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        (item,) = [i for i in got['waiting'] if i['item'].startswith('main/')]
        self.assertIn('There are no buttons here', item['sentence'])
        self.assertIn(
            'approve-local --item %s --version %s --value retest' % (item['item'], item['version']), item['sentence']
        )
        self.assertNotIn('press the button', item['sentence'].lower())


if __name__ == '__main__':
    unittest.main()
