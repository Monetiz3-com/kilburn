"""A halt typed while the merge job grades a pull request holds for that pull request's merge too (the owner's
emergency stop: every outward write reads the halts again just before it writes)."""

import contextlib
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob


class AHaltTypedWhileItGrades(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def run_with_halt_after_grading(self, halt):
        """The halt is typed once the job has composed the tree it graded (the last composition before the merge)."""
        last = self.compositions
        real = mergejob.composed
        calls = []

        @contextlib.contextmanager
        def composed(*a, **k):
            calls.append(1)
            with real(*a, **k) as work:
                yield work
            if len(calls) == last:
                halt()

        with mock.patch.object(mergejob, 'composed', composed):
            return self.p.run()

    @property
    def compositions(self):
        if not hasattr(self, '_n'):
            other = Project(files=FEATURE)
            other.pr('T1', {'src/feature.txt': 'done\n'})
            n = []
            real = mergejob.composed

            @contextlib.contextmanager
            def count(*a, **k):
                n.append(1)
                with real(*a, **k) as work:
                    yield work

            with mock.patch.object(mergejob, 'composed', count):
                other.run()
            self._n = len(n)
        return self._n

    def landing_halt(self):
        mergejob.merge_halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        mergejob.merge_halt_file(self.p.root).write_text('the owner halted the factory\n')

    def owners_halt(self):  # what `factory halt` leaves: the landing halt and the team's
        from sfk.common import halt_file

        self.landing_halt()
        halt_file(self.p.root).write_text('{"reason": "the owner halted the factory", "role": "owner"}')

    def test_the_landing_halt_stops_the_merge_and_leaves_the_change_as_it_was(self):
        lines, _ = self.run_with_halt_after_grading(self.landing_halt)
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('halted before landing', lines[0])
        self.assertNotIn('T1', self.p.landed())
        self.assertEqual(
            [x for x in self.p.gh.open_prs() if x['number'] == self.pr['number']][0]['head']['sha'],
            self.pr['head']['sha'],
        )

    def test_the_owners_halt_stops_it_and_the_pass_after_the_lift_lands_it(self):
        lines, _ = self.run_with_halt_after_grading(self.owners_halt)
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('halted before landing', lines[0])
        self.assertEqual(len(lines), 2)  # and the rest of the pass is not processed
        from sfk.common import halt_file

        halt_file(self.p.root).unlink(missing_ok=True)
        mergejob.merge_halt_file(self.p.root).unlink()
        self.assertIn('merged: Task: T1', self.p.run()[0][0])
        self.assertIn('T1', self.p.landed())

    def test_the_one_comment_that_says_the_factory_is_halted_still_goes_out(self):
        real = self.p.gh.merge_pr

        def merge_and_more(*a):  # GitHub writes a tree other than the composed one: the job halts itself and says so
            real(*a)
            return {'merged': True, 'sha': self.p.main_commit('extra', {'src/extra.txt': 'x\n'})}

        with mock.patch.object(self.p.gh, 'merge_pr', merge_and_more):
            lines, _ = self.p.run()
        self.assertIn('merged, then HALTED', lines[0])
        self.assertTrue(any('stopped itself' in (c.get('body') or '') for c in self.p.gh.comments(self.pr['number'])))

    def test_a_write_of_the_settings_change_is_stopped_the_same_way(self):
        w = mergejob.Writer(self.p.gh, False, lambda *_: None, self.p.root)
        self.landing_halt()
        with self.assertRaises(mergejob.HaltedBefore):
            w.do('squash-merge #9 as a settings change', self.p.gh.merge_pr, 9, 'x', 't', 'm')
        with self.assertRaises(mergejob.HaltedBefore):
            w.status('a' * 40, 'factory/test', 'success', 'x')
        with self.assertRaises(mergejob.HaltedBefore):
            w.comment(1, 'hello')
        w.comment(1, 'halted', halted_note=True) if False else None  # the notice is tested through the job above
        self.assertEqual(self.p.gh.merges, [])


class AHaltPressedOnThePageOrRaisedElsewhere(AHaltTypedWhileItGrades):
    """The halt is a record (a page press) or a mark on GitHub, not a file here yet: it is read before the merge."""

    def setUp(self):
        import shutil
        import tempfile
        from pathlib import Path

        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project(
            {'page_issue': 7, 'approval_store': str(self.outside / 'records'), 'owners': ['olive']}, files=FEATURE
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def pressed(self):  # the page's press: a record in the store, no file anywhere yet
        from sfk import approvals

        approvals.Store(self.outside / 'records').put(
            {
                'item': 'control/halt',
                'version': '1',
                'value': 'halt',
                'who': 'olive',
                'at': '2030-01-01T08:00:00Z',
                'via': 'page',
            }
        )

    def test_a_halt_pressed_on_the_page_stops_the_merge(self):
        with mock.patch.dict('os.environ', {'FACTORY_NOW': '2030-01-01T09:00:00Z'}):
            lines, _ = self.run_with_halt_after_grading(self.pressed)
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('halted before landing', lines[0])

    def test_a_halt_mark_on_github_when_the_file_is_not_here_stops_the_merge(self):
        from sfk import halts

        def mark():  # raised from another computer: the mark is on the page issue, this computer has no file
            halts.sync(self.p.gh, self.p.cfg(), self.p.root)
            self.landing_halt()
            halts.sync(self.p.gh, self.p.cfg(), self.p.root)  # writes the mark
            mergejob.merge_halt_file(self.p.root).unlink()

        lines, _ = self.run_with_halt_after_grading(mark)
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('halted before landing', lines[0])

    def test_halts_that_cannot_be_read_stop_the_merge_too(self):
        from sfk import halts
        from sfk.common import FactoryError

        def unreadable():  # GitHub cannot be asked now: the merge does not go on a guess
            patch = mock.patch.object(halts, 'marks', side_effect=FactoryError('GitHub did not carry out a request'))
            patch.start()
            self.addCleanup(patch.stop)

        lines, _ = self.run_with_halt_after_grading(unreadable)
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('halted before landing', lines[0])
        self.assertIn('cannot be read', lines[0])

    test_the_landing_halt_stops_the_merge_and_leaves_the_change_as_it_was = None  # (the base class's own tests)
    test_the_owners_halt_stops_it_and_the_pass_after_the_lift_lands_it = None
    test_the_one_comment_that_says_the_factory_is_halted_still_goes_out = None
    test_a_write_of_the_settings_change_is_stopped_the_same_way = None


if __name__ == '__main__':
    unittest.main()
