"""The digest of the kit's own code (what a kept answer of the plan check is only as good as) reads every folder of
the code, the core and each package beside it, so a package opened later is never left out of it."""

import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import queue


class KitIdentity(unittest.TestCase):
    def test_every_folder_of_the_code_is_read(self):
        read = []
        real = Path.read_bytes

        def spy(p):
            read.append(p.parent.name)
            return real(p)

        with mock.patch.object(Path, 'read_bytes', spy):
            queue.kit_identity()
        for folder in _paths.CODE_FOLDERS:
            self.assertIn(folder, read, '%s is not part of the digest of the kit' % folder)


if __name__ == '__main__':
    unittest.main()
