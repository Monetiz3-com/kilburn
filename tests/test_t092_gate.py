"""0.9.2, track T: the `rerun` setting wired into the merge job. The kit's own second run of the tests, in a fresh copy
and read from a report file, sits beside the first: a judge that prints a pass for a test that fails, a suite whose code
ends the process, and a change that edits a file the runner loads by itself are refused in `acceptance` and `all`, and
only said in `report`, the default. An honest project passes in every mode."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_attacks_judge as judge

from repo_helpers import Project, manifest
from sfk import mergejob

FORGED = 'print("test_a (x.A.test_a) ... ok")\nprint()\nprint("Ran 1 test in 0.001s")\nprint()\nprint("OK")\n'
SUITE_TEST = (
    'import unittest\nimport src.feature as f\n\n\nclass A(unittest.TestCase):\n'
    '    def test_a(self):\n        self.assertEqual(f.value(), 2)\n'
)
HONEST = 'def value():\n    return 2\n'
ENDS = 'import os\n\nos._exit(0)\n'


class TheJudgeAndTheKitsOwnRun(unittest.TestCase):
    """A judge program of the project that prints a pass for a test that fails (the acceptance test is `False`)."""

    def build(self, mode, passing=False, edit=None):
        rules = dict(
            judge.H2TheBuildIsJudgedByEachAddedTest.RULES, judge_cmd='{python} -I {judge_dir}/tools/judge.py {test}'
        )
        if mode:
            rules['rerun'] = mode
        p = Project(rules)
        files = manifest('T5', ['src/**'], 'test -f src/feature_done.txt')
        files['tests/acceptance/T5/test_a.py'] = judge.H2TheBuildIsJudgedByEachAddedTest.TEST % (
            'True' if passing else 'False'
        )
        files['tools/judge.py'] = FORGED
        p.main_commit('Spec (#1)\n\nTask: T5.s', files)
        p.pr('T5', dict({'src/feature_done.txt': 'done\n'}, **(edit or {})))
        seen = []
        real = mergejob.rerun_problem
        with mock.patch.object(mergejob, 'rerun_problem', lambda *a: seen.append(real(*a)) or seen[-1]):
            out = p.run()[0][0]
        return p, out, seen

    def test_in_acceptance_mode_a_judge_that_prints_a_pass_for_a_failing_test_lands_nothing(self):
        p, out, seen = self.build('acceptance')
        self.assertEqual(p.gh.merges, [], out)
        self.assertIn("the kit's own second run", out)
        self.assertIn('did not pass', out)

    def test_in_report_mode_the_default_it_lands_as_it_did_and_says_what_it_would_have_refused(self):
        p, out, seen = self.build(None)
        self.assertEqual(len(p.gh.merges), 1, out)  # nothing is refused by default
        self.assertTrue(any('did not pass' in x for x in seen), seen)  # but the second run saw it

    def test_in_off_mode_there_is_no_second_run(self):
        p, out, seen = self.build('off')
        self.assertEqual((len(p.gh.merges), seen), (1, []))

    def test_an_honest_passing_test_lands_in_every_mode(self):
        for mode in (None, 'report', 'acceptance', 'all', 'off'):
            with self.subTest(mode):
                p, out, seen = self.build(mode, passing=True)
                self.assertEqual(len(p.gh.merges), 1, out)
                self.assertEqual([x for x in seen if x], [])

    def test_a_change_that_adds_a_conftest_is_refused_in_acceptance_mode_and_only_said_in_report_mode(self):
        edit = {'src/conftest.py': 'x = 1\n'}
        p, out, seen = self.build('acceptance', passing=True, edit=edit)
        self.assertEqual(p.gh.merges, [], out)
        self.assertIn('src/conftest.py', out)
        p, out, seen = self.build('report', passing=True, edit=edit)
        self.assertEqual(len(p.gh.merges), 1, out)
        self.assertTrue(any('src/conftest.py' in x for x in seen), seen)


class TheProjectsOwnSuiteRunTwice(unittest.TestCase):
    """`rerun: all`: the suite is run again from a fresh copy; code that ends the process in the first run's process
    leaves no report in the second."""

    def build(self, mode, product):
        files = dict(manifest('T1', ['src/**'], 'test -f src/feature.txt'), **{'tests/test_f.py': SUITE_TEST})
        files['src/__init__.py'] = ''
        rules = {'test_cmd': 'python3 -m unittest discover -s tests -p "test_*.py"'}
        if mode:
            rules['rerun'] = mode
        p = Project(rules, files=files)
        p.pr('T1', {'src/feature.py': product, 'src/feature.txt': 'x\n'})
        return p, p.run()[0][0]

    def test_code_that_ends_the_process_is_refused_when_the_suite_is_run_a_second_time(self):
        p, out = self.build('all', ENDS)
        self.assertEqual(p.gh.merges, [], out)
        self.assertIn('wrote no report', out)

    def test_it_lands_in_the_default_mode_as_it_did_before(self):
        p, out = self.build(None, ENDS)
        self.assertEqual(len(p.gh.merges), 1, out)

    def test_an_honest_flat_layout_project_lands_when_its_suite_is_run_a_second_time(self):
        for mode in ('all', 'acceptance', 'report'):
            with self.subTest(mode):
                p, out = self.build(mode, HONEST)
                self.assertEqual(len(p.gh.merges), 1, out)

    def test_a_suite_whose_first_run_was_slow_is_not_run_again_and_the_log_says_so(self):
        log = []
        cfg = {'rerun': 'all', 'rerun_max_seconds': 5, '_profiles': {'python-unittest': {'rerun': 'unittest'}}}
        self.assertEqual(mergejob.rerun_suite(cfg, '/x', 'sha', log, 6, ()), '')
        self.assertIn('the first run took 6 seconds', ' '.join(log))


class WhatTheSecondRunsFactsRefuse(unittest.TestCase):
    """`rerun_problem`: the decision from the facts, each rule on its own."""

    ok = {'t.test_a::test_x': 'passed'}

    def test_a_report_that_says_passed_with_an_exit_status_that_is_not_zero_is_refused(self):
        got = {'changed': [], 'code': 1, 'cases': self.ok}
        self.assertIn('its exit status (1) disagrees with its own report', mergejob.rerun_problem(got, ['t/test_a.py']))
        self.assertEqual(mergejob.rerun_problem(dict(got, code=0), ['t/test_a.py']), '')

    def test_a_report_with_no_case_of_the_named_file_is_refused(self):
        got = {'changed': [], 'code': 0, 'cases': {'other.test_b::test_y': 'passed'}}
        self.assertIn('it ran no case of t.test_a', mergejob.rerun_problem(got, ['t/test_a.py']))
        self.assertEqual(mergejob.rerun_problem(dict(got, cases=self.ok), ['t/test_a.py']), '')

    def test_a_skipped_or_failed_case_is_not_a_pass(self):
        for state in ('failed', 'error', 'skipped'):
            got = {'changed': [], 'code': 0, 'cases': {'t.test_a::test_x': state}}
            self.assertIn('did not pass', mergejob.rerun_problem(got, ['t/test_a.py']), state)

    def test_no_report_is_refused_except_for_a_suite_with_no_test_in_it(self):
        got = {'changed': [], 'code': 5, 'cases': {}}
        self.assertIn('wrote no report', mergejob.rerun_problem(got, ['t/test_a.py']))
        self.assertEqual(mergejob.rerun_problem(got, ['tests'], suite=True), '')
        self.assertIn('wrote no report', mergejob.rerun_problem(dict(got, code=0), ['tests'], suite=True))


if __name__ == '__main__':
    unittest.main()
