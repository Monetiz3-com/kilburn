"""The marks of the first-day walk (`known_fault`): what the decorator does, and, in the slow set, the table of every
mark with whether it still fails at this tip (printed; the landing's exit rule is that no mark is left). A mark whose
test passes is stale: remove it."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from firstday_steps import MARKS, known_fault, marks_table


class TheDecorator(unittest.TestCase):
    def run_one(self, body):
        class T(unittest.TestCase):
            test_x = known_fault('a reason')(body)

        result = unittest.TestResult()
        before = len(MARKS)
        T('test_x').run(result)
        return result, MARKS[before:]

    def test_a_fault_still_there_passes_and_is_counted(self):
        def body(self):
            self.assertEqual(1, 2)

        result, counted = self.run_one(body)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual([(r, bad) for r, _, bad in counted], [('a reason', True)])

    def test_a_fault_already_fixed_passes_and_is_counted_as_stale(self):
        result, counted = self.run_one(lambda self: None)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual([(r, bad) for r, _, bad in counted], [('a reason', False)])

    def test_an_error_in_the_test_itself_is_not_swallowed(self):
        def body(self):
            raise KeyError('a bug of the test')

        result, _ = self.run_one(body)
        self.assertFalse(result.wasSuccessful())


@slow
class TheTable(unittest.TestCase):
    def test_the_table_of_marks_is_printed(self):
        table, stale = marks_table()
        print('\n' + table)
        self.assertIn('mark(s)', table)


class TheUploadsClosingLine(unittest.TestCase):
    def test_it_says_how_many_marks_stand_and_which_are_stale(self):
        import os
        import tempfile

        import push

        path = os.path.join(tempfile.mkdtemp(), 'marks')
        self.assertEqual(push.marks_line(path), 'first-day walk, known faults marked: 0 stand, 0 stale')
        with open(path, 'w') as f:
            f.write('fails a.B.test_one\nfails a.B.test_two\nstale a.B.test_three\n')
        self.assertEqual(
            push.marks_line(path),
            'first-day walk, known faults marked: 2 stand, 1 stale (remove the mark of: a.B.test_three)',
        )


class TheReleasedTree(unittest.TestCase):
    def test_in_a_released_tree_no_known_fault_mark_stands(self):
        """A release commit (docs/program/FREEZE names its parent) carries no `known_fault` mark: the mark reports
        success whether its fault is there or fixed, so a green total cannot show the tree is clean. In every other
        tree this holds trivially."""
        import subprocess
        from pathlib import Path

        root = Path(__file__).resolve().parent.parent
        marker = root / 'docs' / 'program' / 'FREEZE'
        parent = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD^1'], capture_output=True, text=True)
        if not (marker.is_file() and parent.stdout.strip() and marker.read_text().strip() == parent.stdout.strip()):
            self.skipTest('not a release commit')
        marked = [
            f.name
            for f in sorted((root / 'tests').glob('*.py'))
            if f.name != Path(__file__).name
            and any(
                x.lstrip().startswith('@known_fault(') or ' = known_fault(' in x for x in f.read_text().splitlines()
            )
        ]
        self.assertEqual(marked, [], '%d first-day faults are still marked: %s' % (len(marked), ', '.join(marked)))


if __name__ == '__main__':
    unittest.main()
