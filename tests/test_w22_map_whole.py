"""A map kept with a file cut short is not "kept" either: `map check` says there is none and `map build` makes it again.
Through `factory map ...` on a real git project."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo


class AMapWithAFileCutShort(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit(
            {
                'src/pkg/__init__.py': 'from .a import x\n',  # a barrel: it passes names on
                'src/pkg/a.py': 'x = 1\n',
                'src/use.py': 'from pkg import x\n\n\ndef f():\n    return x\n',
            }
        )
        self.assertEqual(self.r.run('build')[0], 0)

    def test_an_empty_or_cut_or_grown_file_is_not_kept_and_build_makes_it_again(self):
        for name in ('names.tsv', 'edges.tsv', 'index.tsv', 'passes.txt', 'top.md'):
            for how in ('emptied', 'cut', 'grown'):
                with self.subTest(name=name, how=how):
                    path = self.r.folder() / name
                    data = path.read_bytes()
                    path.write_bytes({'emptied': b'', 'cut': data[:-1], 'grown': data + b'x'}[how])
                    self.assertEqual(self.r.run('check')[0], 1)
                    code, out = self.r.run('build')
                    self.assertEqual((code, 'Map built' in out), (0, True))
                    self.assertEqual(self.r.run('check')[0], 0)

    def test_a_map_that_records_no_sizes_is_not_kept(self):
        import json

        path = self.r.folder() / 'map.json'
        m = json.loads(path.read_text())
        del m['sizes']
        path.write_text(json.dumps(m))
        self.assertEqual(self.r.run('check')[0], 1)


if __name__ == '__main__':
    unittest.main()
