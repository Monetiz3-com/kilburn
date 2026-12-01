"""A build killed part way leaves a `.tmp-*` folder; the next build removes it, and never touches a live build's."""

import fcntl
import os
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap import store
from codemap_helpers import Repo


class StaleBuilds(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit({'a.py': 'x = 1\n'})
        assert self.r.run('build')[0] == 0
        self.where = self.r.folder().parent

    def leftover(self, name, locked=False):
        d = self.where / name
        d.mkdir()
        (d / 'map.json').write_text('{}')
        f = open(str(d) + '.lock', 'w')
        if locked:
            fcntl.flock(f, fcntl.LOCK_EX)
            return f
        f.close()

    def test_a_killed_builds_folder_is_removed_by_the_next_build(self):
        self.leftover('.tmp-killed')
        self.r.commit({'b.py': 'y = 2\n'})
        self.assertEqual(self.r.run('build')[0], 0)
        self.assertFalse(any(n.startswith('.tmp-') for n in os.listdir(self.where)))

    def test_a_folder_a_live_build_holds_is_left_alone(self):
        live = self.leftover('.tmp-live', locked=True)
        try:
            self.r.commit({'b.py': 'y = 2\n'})
            self.assertEqual(self.r.run('build')[0], 0)
            self.assertTrue((self.where / '.tmp-live' / 'map.json').exists())
            store.prune_stale(str(self.where))
            self.assertTrue((self.where / '.tmp-live').exists())
        finally:
            live.close()
        store.prune_stale(str(self.where))
        self.assertFalse((self.where / '.tmp-live').exists())


if __name__ == '__main__':
    unittest.main()
