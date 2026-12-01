"""W16 AD6: the summary names a card by the project's own id as well as its number, for what landed, what waits and
what is stuck."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import summary
from unfit import unfit

from fake import CFG
from sfk import flow


def card(n, title, plan_id='', **kw):
    row = {'n': n, 'title': title, 'plan_id': plan_id, 'blocker': '', 'owner': False, 'version': '', 'since': ''}
    row.update(kw)
    return row


class TheSummaryNamesTheProjectsOwnId(unittest.TestCase):
    def text(self):
        data = {
            'cards': [
                card(5, 'Export a report', 'PRJ-12'),
                card(6, 'Needs a look', 'PRJ-13', blocker='the tests fail twice'),
                card(7, 'Waits for you', 'PRJ-14', owner=True, version='v1', since='2030-01-01T00:00:00Z'),
            ],
            'landed': [flow.task_id(5)],
            'waiting': [],
            'asks': [],
            'first': [],
        }
        text, _ = summary.build(data, {}, dict(CFG), '2030-01-02')
        return text

    def test_a_landed_card_a_stuck_card_and_a_waiting_card_carry_the_project_id(self):
        text = self.text()
        self.assertIn('PRJ-12 Export a report', text)
        self.assertIn('PRJ-13 #6 Needs a look', text)
        self.assertIn('PRJ-14 Waits for you', text)

    def test_a_card_with_no_project_id_reads_as_before(self):
        data = {'cards': [card(6, 'Needs a look', blocker='x')], 'landed': [], 'waiting': [], 'asks': [], 'first': []}
        text, _ = summary.build(data, {}, dict(CFG), '2030-01-02')
        self.assertIn('- #6 Needs a look', text)


class TheRealPath(unittest.TestCase):
    """The id comes from the card's own "Wave task: <wave>/<id>" line, read by the page and handed to the summary."""

    def test_a_card_opened_the_way_the_queue_opens_it_is_named_by_its_wave_id_in_the_summary(self):
        import copy
        import json
        import os
        from unittest import mock

        from test_page import PAGE, commit

        from fake import FakeGitHub
        from helpers import repo_with_origin
        from sfk import page

        tmp, root = repo_with_origin()
        cfg = copy.deepcopy(CFG)
        gh = FakeGitHub()
        gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Factory page')
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        gh.add_issue(2, 'no sections\n\nWave task: 1/PRJ-12\n', labels=('factory',), title='Needs a look')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-02T09:00:00Z'}):
            _, data = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        row = next(x for x in data['cards'] if x['n'] == 2)
        self.assertEqual(row['plan_id'], 'PRJ-12')
        text, _ = summary.build(data, {}, cfg, '2030-01-02')
        self.assertIn('- PRJ-12 Needs a look', text)  # it waits for the owner, named by the project's own id

    def test_the_summarys_fallback_line_is_plain_words(self):

        data = {'cards': [], 'landed': [], 'waiting': [], 'asks': [], 'first': ['x']}
        text, _ = summary.build(data, {}, dict(CFG, page_address=''), '2030-01-02')
        line = next(x for x in text.splitlines() if 'No page address' in x)
        self.assertEqual(unfit(line.split('. ', 1)[1]), [])


if __name__ == '__main__':
    unittest.main()
