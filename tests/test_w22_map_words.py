"""The words of `factory map` say what happened and read as one when a count is one. Each test builds a real git project
and goes through the real command (`factory map ...`)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo


class WhatHappened(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        files = {
            'alpha/m%d.py' % i: ''.join('def f%d_%d():\n    return 1\n\n\n' % (i, j) for j in range(60))
            for i in range(20)
        }
        files.update(
            {
                'tests/test_%d.py' % i: 'from alpha.m%d import f%d_0\n\n\n' % (i, i)
                + ''.join('def test_%d():\n    assert f%d_0() == 1\n\n\n' % (j, i) for j in range(60))
                for i in range(20)
            }
        )
        cls.r.commit(files)
        assert cls.r.run('build')[0] == 0

    def test_a_match_that_keeps_no_file_says_so_and_what_match_takes_not_a_page_past_the_end(self):
        code, out = self.r.run('show', 'alpha', '--area', '--match', 'zzz')
        self.assertIn('No file of this area matches zzz', out)
        self.assertIn('takes a path or a pattern, not part of a name', out)
        self.assertNotIn('--from 1 shows none', out)
        self.assertNotIn('there are only 0', out)

    def test_a_match_that_keeps_some_files_still_says_how_many_match(self):
        code, out = self.r.run('show', 'alpha', '--area', '--match', 'alpha/m1*')
        self.assertIn('that match', out)

    def test_one_change_is_one_change(self):
        code, area = self.r.run('show', 'alpha', '--area')
        self.assertIn('(1 change)', area)
        self.assertNotIn('1 changes', area)

    def test_the_help_says_what_match_takes(self):
        import io
        from contextlib import redirect_stdout

        import factory

        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            factory.main(['map', 'show', '--help'])
        self.assertIn('not part of a name', ' '.join(out.getvalue().split()))

    def test_an_area_of_nothing_but_tests_is_not_said_to_have_tests(self):
        code, top = self.r.run('show')
        sentence = top.split('. ')[1]
        self.assertIn('tests', sentence)
        self.assertNotIn('each has tests', top)
        self.assertIn('the areas that are not tests themselves have tests', top)
        code, area = self.r.run('show', 'tests', '--area')
        self.assertIn('No test was found for this area', area)  # the two now agree: it is the tests, nothing tests it


class OneReadsAsOne(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        cls.r.commit({'only/a.py': 'x = 1\n', 'only/b.md': 'one line\n'})
        assert cls.r.run('build')[0] == 0

    def test_a_count_of_one_line_is_one_line(self):
        code, top = self.r.run('show')
        self.assertIn('about 1 line of code', top)
        self.assertIn('1 more line of documents and data', top)
        self.assertNotIn('1 lines', top)
        code, found = self.r.run('lines', 'only/a.py')
        self.assertIn('1 line', found)
        self.assertNotIn('1 lines', found)

    def test_a_file_of_one_line_is_one_line(self):
        code, out = self.r.run('show', 'only/a.py')
        self.assertIn('1 line,', out)
        self.assertNotIn('1 lines', out)


if __name__ == '__main__':
    unittest.main()
