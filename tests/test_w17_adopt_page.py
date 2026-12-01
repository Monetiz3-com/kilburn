"""What adoption found on main (a gate that disagrees with itself, a check that proves little) is on the web
page and in the summary, not only in the page issue. Nothing here runs in a real account."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from reporting import pagerender, summary
from test_mergejob import FEATURE, Project

from sfk import mergejob, page


class AdoptionFindingsReachEveryView(unittest.TestCase):
    def computed(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        found = {
            'gate': {'unstable': True},
            'landed': ['1'],
            'checks': [{'check': 'lint', 'class': 'scripted'}],
        }
        p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=dict(FEATURE, **{adopt.AS_IS: json.dumps(found)}))
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return p, page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})

    def test_the_unstable_gate_and_the_weak_check_are_in_the_page_data_the_web_page_and_the_summary(self):
        p, (_, data) = self.computed()
        self.assertTrue(any('passed once and failed once' in x for x in data['first']))
        self.assertEqual(data['matters'], ['lint only looks for a file'])
        shown = pagerender.render_html(data, p.cfg(), ())
        self.assertIn('passed once and failed once', shown)
        self.assertIn('lint only looks for a file', shown)
        text, _ = summary.build(data, {}, p.cfg(), '2030-01-02')
        self.assertIn('passed once and failed once', text)
        self.assertIn('Adoption found: lint only looks for a file', text)


if __name__ == '__main__':
    unittest.main()
