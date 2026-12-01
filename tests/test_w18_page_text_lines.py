"""Three lines of the page's text form that no test had: a card whose press was refused is listed under Waiting with the
reason (web page), and the 'and N more' lines under 'Look at this first' and 'Waiting for the owner' (issue body).
Each goes through page.compute. Nothing here runs in a real account."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender
from test_mergejob import FEATURE, Project
from test_page_file import row

from sfk import page


class TextLines(unittest.TestCase):
    def compute(self, rows=(), first=(), failing=(), matters=()):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.object(page, 'cards', return_value=list(rows)).start()
        mock.patch.object(page, 'first_items', return_value=list(first)).start()
        mock.patch.object(page, 'adopt_matters', return_value=list(matters)).start()
        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': list(failing), 'ok': not failing})
        return body, data, p.cfg()

    def test_a_card_whose_press_was_refused_waits_on_the_web_page_with_the_reason(self):
        why = 'your earlier approve was for another version'
        _, data, cfg = self.compute([row(1, title='Export', refused=why), row(2, title='Import')])
        waiting = pagerender.render_html(data, cfg, ()).split('<h2>Waiting</h2>')[1].split('<h2>')[0]
        self.assertIn('#1 Export: ' + why, waiting)
        self.assertNotIn('Import', waiting)  # a card with nothing wrong is in progress, not waiting

    def test_more_than_eight_first_items_end_in_an_and_n_more_line(self):
        first = [('held', 'Change %d is held.' % i) for i in range(11)]
        body, _, _ = self.compute(first=first)
        top = body.split('## Look at this first')[1].split('## Waiting for the owner')[0]
        self.assertEqual(top.count('- Change'), 8)
        self.assertIn('- and 3 more', top)

    def test_more_than_eight_owner_items_end_in_an_and_n_more_line(self):
        # (the name is kept: docs/FAULTS.md names it) now every owner row is shown, so no `and 3 more` ends the list
        rows = [row(i, title='Card %d' % i, owner=True, blocker='needs you') for i in range(1, 12)]
        body, _, _ = self.compute(rows)
        owner = body.split('## Waiting for the owner')[1].split('\n**Done:**')[0]
        self.assertEqual(owner.count('- #'), 11)  # every row that waits for the owner: none is left to "and 3 more"
        self.assertNotIn('- and 3 more', owner)

    def test_more_than_eight_roadblocks_end_in_an_and_n_more_line(self):
        body, _, _ = self.compute(failing=['measure_%d' % i for i in range(11)])
        blocks = body.split('## Roadblocks')[1].split('\n## ')[0]
        self.assertEqual(blocks.count('- A health measure'), 8)
        self.assertIn('- and 3 more', blocks)

    def test_more_than_ten_findings_that_matter_end_in_an_and_n_more_line(self):
        body, _, _ = self.compute(matters=['check %d has no command' % i for i in range(13)])
        found = body.split('the ten that matter')[1].split('\n## ')[0]
        self.assertEqual(found.count('- check'), 10)
        self.assertIn('- and 3 more in the project, left out here', found)


if __name__ == '__main__':
    unittest.main()
