"""When the settings on main cannot be read, the summary says so and fails; it does not blame a missing page
issue and exit quietly. Nothing here runs in a real account."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import summary
from test_mergejob import Project

from sfk import page
from sfk.common import FactoryError


class UnreadableSettings(unittest.TestCase):
    def test_the_summary_refuses_with_the_settings_not_a_missing_page_issue(self):
        p = Project({'page_issue': 7})
        cfg = p.cfg()  # read before the settings are broken: the summary reads main's
        p.main_commit('the settings are broken by hand', {'.factory/config.json': '{"repo": '})
        said = []
        with self.assertRaises(FactoryError) as caught:
            summary.run(p.root, cfg, p.gh, out=said.append)
        self.assertIn('not valid JSON', str(caught.exception))
        self.assertEqual([x for x in said if 'no page issue' in x], [])

    def test_a_main_without_the_page_issue_names_the_answer_that_was_missing(self):
        p = Project({'page_issue': 7})
        cfg = p.cfg()
        p.main_commit('the settings lose the page', {'.factory/config.json': '{"repo": "acme/widgets"}'})
        with self.assertRaises(FactoryError) as caught:
            page.page_issue(p.root, cfg)
        self.assertIn("answer y to 'Send the settings to GitHub now'", str(caught.exception))


if __name__ == '__main__':
    unittest.main()
