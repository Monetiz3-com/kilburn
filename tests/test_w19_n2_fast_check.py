"""One quick check a builder runs first and before it pushes; the grade runs it before the full tests, so a
build that breaks it is told before the gate runs. A project with no such command loses nothing."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from fake import CFG
from repo_helpers import Project
from sfk import agents


class Grade(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.marker = Path(tempfile.mkdtemp()) / 'full-tests-ran'

    def graded(self, **rules):
        p = Project(dict({'test_cmd': 'touch %s' % self.marker}, **rules), files=FEATURE)
        p.pr('T1', {'src/feature.txt': 'done\n'})
        return p.run()[0][0]

    def test_a_build_that_breaks_the_fast_check_is_told_before_the_full_tests_run(self):
        line = self.graded(fast_check_cmd='exit 3')
        self.assertIn('the fast check failed (exit 3)', line)
        self.assertFalse(self.marker.exists(), 'the full tests ran although the fast check failed')

    def test_a_build_that_passes_the_fast_check_goes_on_to_the_full_tests(self):
        line = self.graded(fast_check_cmd='true')
        self.assertNotIn('fast check', line)
        self.assertTrue(self.marker.exists())

    def test_a_project_with_no_fast_check_loses_nothing(self):
        line = self.graded()
        self.assertNotIn('fast check', line)
        self.assertTrue(self.marker.exists())


class ReadFromMain(unittest.TestCase):
    def test_the_fast_check_is_the_one_main_holds_and_not_the_one_a_change_or_the_local_file_says(self):
        from repo_helpers import RULES
        from sfk import mergejob

        p = Project(dict(RULES, fast_check_cmd='sh quick.sh'), files=FEATURE)
        local = dict(p.cfg(), fast_check_cmd='exit 0')  # the local file says another command
        got = mergejob.rules_config(p.root, 'origin/main', local)
        self.assertEqual(got['fast_check_cmd'], 'sh quick.sh')


class Prompt(unittest.TestCase):
    def prompt(self, **cfg):
        issue = {'number': 1, 'title': 'T', 'body': 'Goal\n'}
        f = {'number': 1, 'task': '1', 'spec_landed': True, 'pr': {}, 'active': None}
        return agents.prompt('builder', dict(CFG, **cfg), issue, f)

    def test_the_builder_is_told_to_run_the_fast_check_first_and_before_it_pushes(self):
        text = self.prompt(fast_check_cmd='make quick')
        self.assertIn('Run `make quick` first, and again before you push', str(text))

    def test_with_no_fast_check_the_prompt_says_nothing_of_one(self):
        self.assertNotIn('quick check', str(self.prompt()))


if __name__ == '__main__':
    unittest.main()
