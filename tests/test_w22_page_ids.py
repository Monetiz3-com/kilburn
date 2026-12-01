"""The web page names a card by the project's own id as the issue page and the summary do (`id_pattern` is there to
keep the project's ids). The page is computed from a real repository and drawn by the real renderer."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import pagerender
from test_page import PAGE, commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page


class TheWebPageNamesTheProjectsOwnId(unittest.TestCase):
    def data(self):
        _, root = repo_with_origin()
        self.cfg, gh = copy.deepcopy(CFG), FakeGitHub()
        gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Factory page')
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        gh.add_issue(2, 'about\n\nWave task: 1/PRJ-12\n', labels=('factory',), title='Export a report')
        gh.add_issue(3, 'about\n\nWave task: 1/PRJ-13\n', labels=('factory',), title='A card with no id of its own')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-02T09:00:00Z'}):
            return page.compute(root, self.cfg, gh, readings={'failing': [], 'ok': True})[1]

    def test_a_card_in_progress_and_a_card_that_waits_carry_the_id_before_their_number(self):
        data = self.data()
        for row in data['cards']:
            if row['n'] == 3:
                row['plan_id'], row['wait'] = 'PRJ-13', 'the tests fail twice'  # it waits, in the second list
            if row['n'] == 2:
                row['wait'], row['blocker'] = '', ''  # it is in progress, in the first
        html = pagerender.render_html(data, self.cfg)
        self.assertIn('<li>PRJ-12 #2 Export a report', html)
        self.assertIn('<li>PRJ-13 #3 ', html)

    def test_a_card_without_an_id_of_its_own_reads_as_before(self):
        data = self.data()
        for row in data['cards']:
            row['plan_id'] = ''
        html = pagerender.render_html(data, self.cfg)
        self.assertIn('<li>#2 Export a report', html)
        self.assertNotIn('PRJ-12', html)

    def test_an_id_with_markup_in_it_is_shown_as_text(self):
        data = self.data()
        for row in data['cards']:
            if row['n'] == 2:
                row['plan_id'] = '<b>PRJ</b>'
        html = pagerender.render_html(data, self.cfg)
        self.assertNotIn('<b>PRJ</b>', html)
        self.assertIn('&lt;b&gt;PRJ&lt;/b&gt; #2', html)


if __name__ == '__main__':
    unittest.main()
