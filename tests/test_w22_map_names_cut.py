"""A file with more names than the reader keeps says so: in the record, in `map show FILE` and in `map find`. Each test
builds a real git project with a file of 450 functions and goes through the real command."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo
from readers import rules

BIG = {
    'py/big.py': ''.join('def fn%d():\n    return %d\n\n\n' % (i, i) for i in range(450)),  # the parser's reader
    'js/big.js': ''.join(
        'export function fn%d() {\n  return %d;\n}\n' % (i, i) for i in range(450)
    ),  # the rules' reader
    'py/small.py': 'def tiny():\n    return 1\n',
}


class NamesCut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        cls.r.commit(BIG)
        assert cls.r.run('build')[0] == 0

    def test_show_says_the_reader_kept_only_the_first_names_of_each_big_file(self):
        for path in ('py/big.py', 'js/big.js'):
            with self.subTest(path):
                code, out = self.r.run('show', path)
                self.assertIn('The reader kept the first %d names of this file' % rules.MAX_SYMBOLS, out)

    def test_show_says_nothing_of_a_cut_for_a_small_file(self):
        self.assertNotIn('kept the first', self.r.run('show', 'py/small.py')[1])

    def test_find_says_which_file_with_a_text_hit_had_its_names_cut(self):
        code, out = self.r.run('find', 'fn449')
        self.assertIn('The names of js/big.js, py/big.py were cut by the reader', out)
        self.assertNotIn('were cut', self.r.run('find', 'tiny')[1])


if __name__ == '__main__':
    unittest.main()
