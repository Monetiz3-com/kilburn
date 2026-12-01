"""Where the page has no buttons (practice mode, no approve_url) no halt or red-main item tells the owner to
press one; it says the command to run. Through the page's own data. Nothing here runs in a real account."""

import os
import unittest
from pathlib import Path
from unittest import mock

from test_mergejob import FEATURE, Project

from sfk import common, page


class NoButtons(unittest.TestCase):
    def data(self, **rules):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project(dict({'page_issue': 7, 'test_cmd': 'true'}, **rules), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        common.halt_file(p.root).parent.mkdir(parents=True, exist_ok=True)
        Path(common.halt_file(p.root)).write_text('a safety block fired\n')
        return page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})

    def halt_sentence(self, data):
        (item,) = [i for i in data[1]['waiting'] if i['item'].startswith('halt/team')]
        return item['sentence']

    def test_without_buttons_the_halt_item_says_the_command_not_a_button(self):
        text = self.halt_sentence(self.data())
        self.assertNotIn('Press the button', text)
        self.assertIn('There are no buttons here', text)
        self.assertIn('approve-local --item halt/team --version', text)  # the one command to copy

    def test_with_buttons_it_points_to_them(self):
        text = self.halt_sentence(self.data(approve_url='https://approve.example.org/press'))
        self.assertIn('Use the buttons on this page.', text)

    def test_a_secret_finding_and_a_merge_without_approval_say_the_same_plain_thing(self):
        from adoption import adopt

        found = {'main@abc': {'where': 'in what landed on main (abc)', 'landed': True}}
        merged = [('T1', {'number': 5, 'head': {'sha': 'a' * 40}}, 'a-person', False)]
        with mock.patch.object(adopt, 'findings', return_value=found):
            with mock.patch.object(adopt, 'merged_without_approval', return_value=merged):
                data = self.data()[1]
        said = [i['sentence'] for i in data['waiting'] if i['item'].startswith(('finding/', 'merged/'))]
        self.assertEqual(len(said), 2, data['waiting'])
        for text in said:
            self.assertNotIn('press the button', text.lower())
            self.assertIn('There are no buttons here', text)


if __name__ == '__main__':
    unittest.main()
