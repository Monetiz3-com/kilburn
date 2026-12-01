"""Real work whose owner chose to run on this computer: staging and promotion run in the machine pass as grading does
(one rule decides whether a wrapper is needed); a real project that needs a wrapper and has none says that release was
not run, in the pass's own lines, and does not skip it in silence."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob, release

HERE = {'sandbox': {'where': 'this-computer'}}


class ReleaseFollowsTheOneRule(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': ''}).start()

    def machine(self, **rules):
        base = {'test_cmd': 'true', 'page_issue': 7, 'staging_cmd': 'true', 'verify_cmd': 'true', 'mode': 'real'}
        p = Project(dict(base, **rules), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        out = []
        with mock.patch.object(release, 'pass_once', return_value=[]) as released:
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=out.append)
        return released, out

    def test_with_the_recorded_choice_of_this_computer_release_runs(self):
        released, out = self.machine(**HERE)
        self.assertTrue(released.called, out)
        self.assertFalse([x for x in out if 'release: not run' in x], out)

    def test_a_real_project_with_no_wrapper_and_no_such_choice_says_release_was_not_run(self):
        released, out = self.machine()
        self.assertFalse(released.called)
        said = [x for x in out if x.startswith('release: not run')]
        self.assertTrue(said and 'no container wrapper' in said[0], out)

    def test_a_practice_project_releases_with_no_wrapper_as_before(self):
        released, out = self.machine(mode='practice')
        self.assertTrue(released.called, out)

    def test_no_second_test_of_the_question_whether_real_work_needs_a_wrapper(self):
        """Grading, the page, doctor, staging and the infrastructure pass all ask `mergejob.wrapper_missing`: no line of
        the kit but that rule (which also reads the owner's recorded choice) puts a wrapper beside the mode."""
        import re
        from pathlib import Path

        found = []
        for path in sorted(Path(_paths.SCRIPTS).rglob('*.py')):
            for n, line in enumerate(path.read_text().splitlines(), 1):
                rule = r"_wrapper'\]?\)? *(and|or|and not|or not)[^\n]*mode|mode[^\n]*(and|or) [^\n]*_wrapper"
                if re.search(rule, line) and 'and not own' not in line:  # not the rule itself
                    found.append('%s:%d' % (path.name, n))
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
