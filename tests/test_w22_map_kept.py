"""A map kept with a file missing is not "kept": `map check` says there is none and `map build` makes it again, so no
command says all is well about a map the plan check cannot use. Through `factory map ...` on a real git project."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo


class AMapWithAFileMissing(unittest.TestCase):
    def test_check_says_it_is_not_kept_and_build_makes_it_again(self):
        r = Repo()
        r.commit({'src/a.py': 'x = 1\n'})
        self.assertEqual(r.run('build')[0], 0)
        self.assertEqual(r.run('check')[0], 0)
        for name in ('names.tsv', 'edges.tsv', 'index.tsv', 'passes.txt', 'top.md'):
            with self.subTest(name):
                (r.folder() / name).unlink()
                self.assertEqual(r.run('check')[0], 1)
                code, out = r.run('build')
                self.assertEqual(code, 0)
                self.assertIn('Map built', out)  # not "already kept; nothing was done"
                self.assertEqual(r.run('check')[0], 0)
                self.assertTrue((r.folder() / name).is_file())


if __name__ == '__main__':
    unittest.main()
