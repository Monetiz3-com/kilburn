"""The search of the code that `plan check`, `plan open` and the grading run for each requirement the trace calls new
(`planning/contradiction.py`, over `mapquery/find.py`'s `git grep`) is bounded in time: git itself is ended at the
deadline, and the whole check has one deadline, past which it says how many requirements it searched. It once looked at
the clock only when git printed a line, so a `git grep` that printed nothing ran to its end, once for each phrase."""

import sys
import time
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap import gitio
from mapquery import find as finder
from planning import contradiction


def slow_git(seconds):
    """A stand-in for `git grep` that prints nothing for a long time, as a search of a large main that finds no line."""

    def start(root, *args, **kw):
        import subprocess

        return subprocess.Popen(
            [sys.executable, '-c', 'import time; time.sleep(%s)' % seconds], stdout=subprocess.PIPE, **kw
        )

    return start


class TheTimeLimitOfOneSearch(unittest.TestCase):
    def test_git_is_ended_at_the_deadline_though_it_prints_nothing_and_the_cut_is_said(self):
        began = time.monotonic()
        with mock.patch.object(gitio, 'start', slow_git(30)), mock.patch.object(finder, 'MAX_SECONDS', 0.5):
            hits, cut = finder.text_hits('/nowhere', 'abc', ['invoice'], {})
        self.assertEqual((hits, cut), ([], 'time'))
        self.assertLess(time.monotonic() - began, 10)  # not the thirty seconds git would have taken

    def test_a_search_that_ends_in_time_is_not_called_cut(self):
        with mock.patch.object(gitio, 'start', slow_git(0)), mock.patch.object(finder, 'MAX_SECONDS', 20):
            self.assertEqual(finder.text_hits('/nowhere', 'abc', ['invoice'], {}), ([], ''))


class TheTimeLimitOfTheWholeCheck(unittest.TestCase):
    def claims(self, n):
        return {'R-%d' % i: 'export rows, send mail' for i in range(1, n + 1)}

    def test_past_the_deadline_no_more_is_searched_and_the_note_says_how_many_were_checked(self):
        now, asked = [0.0], []

        def ask(root, ref, kind, words):
            asked.append(words)
            now[0] += 25  # each search takes twenty-five seconds
            return {'hits': []}

        with (
            mock.patch.object(contradiction.time, 'monotonic', lambda: now[0]),
            mock.patch.object(contradiction.codemap, 'ask', ask),
        ):
            out = contradiction.notes('/x', 'ref', self.claims(10))
        self.assertEqual(len(asked), 4)  # two requirements of two phrases each (fifty seconds each), then the limit
        (note,) = out
        self.assertIn('stopped at its time limit of 60 seconds after 2 of 10 requirements', note)
        self.assertIn('proves nothing either way', note)

    def test_a_check_that_ends_in_time_says_nothing_of_a_limit(self):
        with mock.patch.object(contradiction.codemap, 'ask', lambda *a: {'hits': []}):
            self.assertEqual(contradiction.notes('/x', 'ref', self.claims(10)), [])


if __name__ == '__main__':
    unittest.main()
