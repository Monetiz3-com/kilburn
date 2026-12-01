"""Every entry that reads a project's settings from main leaves the plan's id pattern as it found it, so what runs
next in the same process never reads the ids of this project."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project
from sfk import plan


class AnEntryThatReadsTheSettingsPutsTheIdPatternBack(unittest.TestCase):
    def around(self, entry, rules=None):
        """Run `entry(project)` after the kit's own ids are set; the project's `PRJ-<n>` must not stay set."""
        p = Project(dict({'id_pattern': r'PRJ-\d+'}, **(rules or {})))
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        cfg = p.cfg()  # reading the rules sets the pattern too: put it back, so the entry has to be the one to set it
        plan.use_id_pattern('')
        self.addCleanup(plan.use_id_pattern, '')
        before = plan.REQ_LINE
        entry(p, cfg)
        self.assertIs(plan.REQ_LINE, before)

    def test_the_test_of_main_before_the_runner_grades(self):
        from sfk import gates

        with mock.patch('sfk.mergejob.main_is_red', return_value=('', None)):
            self.around(
                lambda p, cfg: gates.main_red(p.gh, dict(cfg, merge_mode='person', checks_on='runner'), p.root, 'me')
            )

    def test_the_summary(self):
        from reporting import summary

        self.around(lambda p, cfg: summary.run(p.root, cfg, p.gh, out=lambda *_: None), {'page_issue': 7})

    def test_the_look_for_cut_over_steps_that_are_no_longer_true(self):
        from adoption import cutover

        self.around(lambda p, cfg: cutover.regressions(p.gh, cfg, p.root), {'page_issue': 7})

    def test_a_step_of_the_cut_over(self):
        from adoption import cutover

        self.around(lambda p, cfg: cutover.run(p.gh, cfg, p.root, out=lambda *_: None), {'page_issue': 7})


if __name__ == '__main__':
    unittest.main()
