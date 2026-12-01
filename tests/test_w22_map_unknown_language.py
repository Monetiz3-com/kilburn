"""Lines in a language the map does not know are counted on their own, never as documents and data. Each test builds a
real git project and goes through the real command (`factory map show`)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo


class Unknown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        cls.r.commit(
            {
                'only/a.py': 'x = 1\n',
                'only/b.json': '{"a": 1}\n',
                'only/c.zzq': 'one\ntwo\nthree\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def test_the_lines_of_an_unknown_language_are_said_apart_from_documents_and_data(self):
        code, top = self.r.run('show')
        self.assertIn('1 more line of documents and data', top)  # the json only: not the three unknown lines
        self.assertIn('About 3 lines in languages the map does not know.', top)

    def test_a_project_without_one_says_nothing_of_it(self):
        r = Repo()
        r.commit({'only/a.py': 'x = 1\n', 'only/b.json': '{"a": 1}\n'})
        assert r.run('build')[0] == 0
        self.assertNotIn('does not know', r.run('show')[1])


if __name__ == '__main__':
    unittest.main()
