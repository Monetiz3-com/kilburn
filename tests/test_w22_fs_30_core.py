"""`run` says the practice line at every start in practice mode and not in real mode; `run` and `machine` refuse to
start where a marker of a shared build server is set. Through the runner's loop and the command's own entry."""

import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _paths  # noqa: F401

from chatstart import family
from commandline import dispatch

from fake import CFG, FakeGitHub
from sfk import approvals, runner
from sfk.common import FactoryError

LINE = approvals.PRACTICE_LINE  # the core's one sentence


def started(mode):
    lines = []
    cfg = dict(copy.deepcopy(CFG), mode=mode)
    runner.loop(FakeGitHub(), cfg, Path(tempfile.mkdtemp()), once=True, out=lines.append, gate=lambda *a: False)
    return lines


class Practice(unittest.TestCase):
    def test_a_practice_run_says_the_line_once_at_its_start(self):
        self.assertEqual(sum(LINE in x for x in started('practice')), 1)

    def test_a_real_run_does_not(self):
        self.assertFalse(any(LINE in x for x in started('real')))


class SharedComputer(unittest.TestCase):
    def refused(self, cmd, env):
        with mock.patch.dict('os.environ', env, clear=False), mock.patch.object(runner, 'loop') as loop:
            with self.assertRaises(FactoryError) as e:
                dispatch.run(SimpleNamespace(cmd=cmd), Path('.'), {}, None, None, None)
        loop.assert_not_called()
        return str(e.exception)

    def test_run_and_machine_refuse_where_a_marker_is_set(self):
        for cmd in ('run', 'machine'):
            for mark in family.CI_MARKERS:
                self.assertIn('not for shared computers', self.refused(cmd, {mark: 'true'}), (cmd, mark))

    def test_the_markers_the_review_named_are_read(self):
        named = 'CODEBUILD_BUILD_ID BITBUCKET_BUILD_NUMBER TEAMCITY_VERSION SYSTEM_TEAMFOUNDATIONCOLLECTIONURI DRONE'
        for mark in (named + ' SEMAPHORE').split():
            self.assertIn(mark, runner.ci_refused({mark: '1'}))

    def test_a_build_number_alone_is_not_a_marker_an_owners_own_machine_may_set_it(self):
        self.assertIsNone(runner.ci_refused({'BUILD_NUMBER': '7'}))

    def test_the_sentence_says_it_is_a_sign_read_from_the_environment(self):
        said = runner.ci_refused({'TEAMCITY_VERSION': '1'})
        self.assertIn('a sign read from the environment, not a measure of who shares this computer', said)
        self.assertIn('TEAMCITY_VERSION', said)

    def test_a_marker_that_says_no_is_not_a_marker(self):
        for value in ('', '0', 'false', 'False'):
            self.assertIsNone(runner.ci_refused({'CI': value}))
        self.assertIsNone(runner.ci_refused({}))


if __name__ == '__main__':
    unittest.main()
