"""T33: the Master PRD's "Built today" column and docs/FLOW.md are filled by a script from the tests that prove each
step, and a test fails when they disagree."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from kitkeeping import flowtable

import fake  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / 'scripts' / 'factory.py'


class Table(unittest.TestCase):
    def test_every_step_names_tests_that_exist(self):
        self.assertEqual(flowtable.problems(ROOT), [])

    def test_a_step_that_names_a_test_that_does_not_exist_is_a_problem(self):
        steps = json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps']
        steps[0]['tests'] = steps[0]['tests'] + ['test_wizard.py::Setup::test_nothing_of_the_kind']
        out = flowtable.problems(ROOT, steps)
        self.assertEqual(len(out), 1)
        self.assertIn('test_nothing_of_the_kind', out[0])

    def test_the_prd_column_and_flow_md_are_what_the_script_computes(self):
        r = subprocess.run(
            [sys.executable, str(FACTORY), 'flow-table', '--check', '--no-run'],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_deliberate_mismatch_in_the_column_fails_the_check(self):
        text = (ROOT / 'docs' / 'program' / 'PRD.md').read_text()
        self.assertEqual(flowtable.column_problems(ROOT, text), [])
        edited = text.replace('| Built:', '| Not built:', 1)
        self.assertNotEqual(edited, text)
        out = flowtable.column_problems(ROOT, edited)
        self.assertEqual(len(out), 1)
        self.assertIn('step 0', out[0])

    def test_a_step_with_no_test_is_not_built_and_a_gap_makes_it_partly(self):
        step = {'id': 'X', 'name': 'n', 'who': 'w', 'does': 'd', 'tests': [], 'gaps': []}
        self.assertEqual(flowtable.status(ROOT, step), 'Not built')
        real = json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps'][0]
        self.assertTrue(flowtable.status(ROOT, real).startswith('Built: 3 tests'))
        partly = dict(real, gaps=['something is not built'])
        self.assertEqual(flowtable.status(ROOT, partly), 'Partly: 3 tests; not built: something is not built')

    def test_one_test_is_said_in_the_singular_and_the_printed_table_never_says_1_tests(self):
        real = json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps'][0]
        one = dict(real, tests=real['tests'][:1])
        self.assertEqual(flowtable.status(ROOT, one), 'Built: 1 test')
        self.assertEqual(flowtable.status(ROOT, dict(one, gaps=['x'])), 'Partly: 1 test; not built: x')
        r = subprocess.run([sys.executable, str(FACTORY), 'flow-table'], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn(' 1 tests', r.stdout)

    def test_flow_md_names_every_step_with_its_tests(self):
        text = (ROOT / 'docs' / 'FLOW.md').read_text()
        for step in json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps']:
            row = [x for x in text.splitlines() if x.startswith('| %s |' % step['id'])]
            self.assertEqual(len(row), 1, step['id'])
            for t in step['tests']:
                self.assertIn(t.split('::')[0], row[0], step['id'])

    def test_write_brings_both_files_up_to_date_and_leaves_the_rest_alone(self):
        tmp = Path(tempfile.mkdtemp())
        for rel in ('docs/flow-proof.json', 'docs/FLOW.md', 'docs/program/PRD.md'):
            (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, tmp / rel)
        shutil.copytree(ROOT / 'tests', tmp / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
        prd = tmp / 'docs' / 'program' / 'PRD.md'
        prd.write_text(prd.read_text().replace('| Built:', '| Wrong:'))
        before = prd.read_text().replace('Wrong:', 'Built:')
        flowtable.write(tmp)
        self.assertEqual(prd.read_text(), before)
        self.assertEqual(flowtable.check(tmp, out=lambda *_: None), 0)


class TestsThatPassed(unittest.TestCase):
    """A step is Built only by the tests that passed in the run that filled the column."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.root), True)
        (self.root / 'tests').mkdir()
        (self.root / 'tests' / 'test_fx.py').write_text(
            'import unittest\n\n\nclass Fx(unittest.TestCase):\n    def test_ok(self):\n        pass\n\n'
            '    def test_red(self):\n        self.assertEqual(1, 2)\n'
        )
        (self.root / 'docs' / 'program').mkdir(parents=True)
        steps = [{'id': '1', 'name': 'One', 'who': 'w', 'does': 'd', 'gaps': [], 'tests': self.tests}]
        (self.root / 'docs' / 'flow-proof.json').write_text(json.dumps({'steps': steps}))
        (self.root / 'docs' / 'program' / 'PRD.md').write_text('| 1 | One | w | d | e | Not built |\n')
        (self.root / 'docs' / 'FLOW.md').write_text('x\n<!-- flow-table -->\n<!-- /flow-table -->\n')

    tests = ['test_fx.py::Fx::test_ok', 'test_fx.py::Fx::test_red']

    def factory(self, *args):
        return subprocess.run(
            [sys.executable, str(FACTORY), 'flow-table', *args],
            cwd=self.root,
            env=dict(os.environ, FACTORY_ROOT=str(self.root)),
            capture_output=True,
            text=True,
        )

    def test_the_run_finds_the_test_that_is_red(self):
        self.assertEqual(flowtable.run_tests(self.root), {'test_fx.py::Fx::test_red'})

    def test_a_red_test_counts_for_nothing_and_the_check_fails_naming_it(self):
        step = flowtable.load(self.root)[0]
        self.assertEqual(flowtable.status(self.root, step, {'test_fx.py::Fx::test_red'}), 'Built: 1 test')
        r = self.factory('--check')
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('a test the flow table names is red: test_fx.py::Fx::test_red', r.stdout)

    def test_writing_after_a_run_fills_the_column_from_the_tests_that_passed(self):
        self.assertEqual(self.factory('--write').returncode, 0)
        self.assertIn('Built: 1 test', (self.root / 'docs' / 'program' / 'PRD.md').read_text())

    def test_a_step_whose_only_test_is_red_is_not_built(self):
        only = [{'id': '1', 'name': 'One', 'who': 'w', 'does': 'd', 'gaps': [], 'tests': ['test_fx.py::Fx::test_red']}]
        (self.root / 'docs' / 'flow-proof.json').write_text(json.dumps({'steps': only}))
        self.assertEqual(self.factory('--write').returncode, 0)
        self.assertIn('| Not built |', (self.root / 'docs' / 'program' / 'PRD.md').read_text())


class NamesInAPython39Log(unittest.TestCase):
    def test_a_failure_line_that_names_only_the_class_still_marks_the_test_red(self):
        """3.9 prints `FAIL: test_red (test_fx.Fx)`; 3.12 prints `FAIL: test_red (test_fx.Fx.test_red)`."""
        from unittest import mock

        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / 'tests').mkdir()
        (tmp / 'tests' / 'test_fx.py').write_text(
            'import unittest\n\n\nclass Fx(unittest.TestCase):\n    def test_red(self): pass\n'
        )
        steps = [{'tests': ['test_fx.py::Fx::test_red']}]
        for line in ('FAIL: test_red (test_fx.Fx)', 'FAIL: test_red (test_fx.Fx.test_red)'):
            done = subprocess.CompletedProcess([], 1, stdout='', stderr=line + '\n')
            with mock.patch.object(flowtable.subprocess, 'run', return_value=done):
                self.assertEqual(flowtable.run_tests(tmp, steps), {'test_fx.py::Fx::test_red'}, line)


if __name__ == '__main__':
    unittest.main()
