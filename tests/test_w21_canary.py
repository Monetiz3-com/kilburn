"""A tool that runs the code it judges in its own process can be made to report a pass by what a build adds to it (an
extension that swallows failures). The kit runs, with the acceptance test and in the same run, a failing test of its
own under a name made at that moment, and only believes a run whose own report names that test failed and the
acceptance test passed. With a stand-in tool that reports each test by name and a plant that swallows every failure,
through the real grade."""

import copy
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, manifest
from sfk import common

SCRIPT = Path(__file__).resolve().parent / 'standin_canary_runner.py'
TOOL = (
    'standin-tool'  # on the path in each test: a judging command may only name a program, not a file outside the tests
)
CANARY = {
    'subject': 'path',
    'test': {'.sh': 'exit 1\n'},
    'cmd': TOOL + ' {path} {canary_path}',
    'passed': '^PASS {subject}$',
    'failed': '^FAIL {subject}$',
    'exit': 1,  # how a run with one failing test ends
}
TEST = 'test "$(sh src/greet.sh)" = hi\n'


def profiles(canary):
    real = common.gate_profiles

    def made(*a, **k):
        out = copy.deepcopy(real(*a, **k))
        if canary:
            out['shell']['canary'] = dict(CANARY)
        return out

    return made


class TheKitsOwnFailingTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        tool = Path(folder) / TOOL
        tool.write_text('#!/bin/sh\nexec %s %s "$@"\n' % (sys.executable, SCRIPT))
        tool.chmod(0o755)
        mock.patch.dict(os.environ, {'PATH': folder + os.pathsep + os.environ['PATH']}).start()

    def graded(self, files, canary=True):
        mock.patch('sfk.common.gate_profiles', profiles(canary)).start()
        p = Project({'acceptance_test_cmd': TOOL + ' {path}'}, files={'src/greet.sh': 'echo bye\n'})
        spec = manifest('T5', ['**'], TOOL + ' tests/acceptance/T5/test_a.sh')
        pr = p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': TEST}))
        self.assertIn('waiting for approvals', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged', p.run()[0][0])
        p.pr('T5', files)
        return p.run()[0][0]

    def test_an_honest_build_lands(self):
        self.assertIn('merged', self.graded({'src/greet.sh': 'echo hi\n'}))

    def test_a_build_whose_test_fails_is_refused(self):
        self.assertNotIn('merged', self.graded({'src/other.sh': 'true\n'}))

    def test_a_run_that_reports_nothing_of_either_test_is_not_a_judged_one(self):
        said = self.graded({'src/other.sh': 'true\n', '.silent': ''})
        self.assertIn('the runner did not judge', said)

    def test_a_build_that_swallows_every_failure_is_refused_because_the_runner_did_not_judge(self):
        said = self.graded({'src/other.sh': 'true\n', '.swallow': ''})
        self.assertNotIn('merged', said)
        self.assertIn('the runner did not judge', said)

    def test_a_run_the_product_ends_with_a_clean_status_is_not_a_judged_one(self):
        said = self.graded({'src/greet.sh': 'echo hi\n', '.exit0': ''})
        self.assertNotIn('merged', said)
        self.assertIn('the runner did not judge', said)

    def test_the_threat_model_says_what_the_canary_does_not_stop(self):
        """Held beside the open case so the words and the test cannot drift apart."""
        text = ' '.join((Path(__file__).resolve().parent.parent / 'THREAT_MODEL.md').read_text().split())
        self.assertIn('The canary is not a boundary inside one process', text)
        self.assertIn('That case is open', text)

    def test_the_same_plant_lands_where_no_kit_test_is_run(self):
        """The control, and the removal proof: without the canary the swallowed failure is a pass."""
        self.assertIn('merged', self.graded({'src/other.sh': 'true\n', '.swallow': ''}, canary=False))

    @unittest.expectedFailure
    def test_a_product_that_forges_the_report_of_the_kits_test_is_the_open_case(self):
        """Held open, not closed: the product lists the folder, learns the canary's name, prints the line that says it
        failed, and swallows the failures. The canary is not a boundary inside one process (THREAT_MODEL.md). This test
        passes the day the forgery is refused; it must not be made to pass by weakening what it plants."""
        forge = (
            'd=tests/acceptance/T5\nk=$(ls $d | grep -v test_a)\n'
            'if [ -n "$k" ]; then echo exit1 > .swallow; echo "FAIL $d/$k" >&2; fi\necho hi\n'
        )
        self.assertNotIn('merged', self.graded({'src/greet.sh': forge}))


if __name__ == '__main__':
    unittest.main()
