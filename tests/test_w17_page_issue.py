"""W17 lines 23, 30 and 64: the issue body, the web page and the daily summary tell one story about what waits for the
owner. Nothing here runs in a real account."""

import os
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from reporting import pagerender, summary
from test_mergejob import FEATURE, Project

from sfk import common, leaks, page, queue


class OneStory(unittest.TestCase):
    def compute(self, halted=False):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        self.p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        if halted:
            halt = common.halt_file(self.p.root)
            halt.parent.mkdir(parents=True, exist_ok=True)
            Path(halt).write_text('a safety block fired\n')
        return page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})

    def test_a_halt_waits_for_the_owner_in_the_issue_body_too(self):
        body, _ = self.compute(halted=True)
        self.assertIn('The team is stopped', body.split('## Waiting for the owner')[1].split('##')[0])

    def test_the_command_the_owner_copies_is_never_cut(self):
        import re

        body, data = self.compute(halted=True)
        waiting = body.split('## Waiting for the owner')[1].split('##')[0]
        self.assertRegex(
            waiting, r'\n```\n[^\n`]*approve-local --item halt/team --version halt:\w+ --value retry\n```'
        )  # whole
        self.assertNotIn('\\`', waiting)  # no escaped backtick: pasted into a shell it would run what it encloses
        self.assertEqual(
            leaks.safe('Do this: run `' + 'x ' * 300 + '` now', 100), 'Do this: run ' + leaks.COMMAND_CUT
        )  # too long: said, not cut
        self.assertTrue(re.search('halt/team', str(data)))

    def test_a_secret_only_the_runners_scan_found_is_the_first_thing_the_page_says(self):
        self.compute()
        pr = self.p.pr('T1', {'src/feature.txt': 'key ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8\n'})
        self.p.gh.post_status(pr['head']['sha'], 'factory/scan', 'failure', 'secret gh...(40 chars)')  # the runner's
        body, _ = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        first = body.split('## Look at this first')[1].split('##')[0]
        self.assertIn("#%d: the factory's scan found something" % pr['number'], first)

    def test_a_secret_finding_waits_for_the_owner_in_the_issue_body_and_the_summary_counts_it(self):
        found = {'main@abc': {'where': 'in what landed on main (abc)', 'landed': True}}
        with mock.patch.object(adopt, 'findings', return_value=found):
            body, data = self.compute()
        self.assertIn('looks like a secret', body.split('## Waiting for the owner')[1].split('##')[0])
        text, _ = summary.build(data, {}, self.p.cfg(), '2030-01-02')
        self.assertIn('Waiting for you: 1', text)

    def test_the_plan_to_write_is_said_on_the_web_page_and_counted_by_the_summary(self):
        with mock.patch.object(queue, 'unwritten', return_value='The plan is still blank: write it'):
            _, data = self.compute()
        html = pagerender.render_html(data, self.p.cfg(), ())
        self.assertIn('The plan is still blank', html)
        self.assertNotIn('Nothing waits for you', html)
        text, _ = summary.build(data, {}, self.p.cfg(), '2030-01-02')
        self.assertIn('Waiting for you: 1', text)


if __name__ == '__main__':
    unittest.main()
