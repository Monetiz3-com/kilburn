"""A file that starts with a UTF-8 byte-order mark is read like any other: its language reader reads it, so its imports
and names are found and it is not read by the simple rules. Every test builds a real git project and goes through
`factory map ...`."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from codemap_helpers import Repo

BOM = '﻿'


class TheByteOrderMark(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = Repo()
        cls.r.commit(
            {
                'src/base.py': 'def base():\n    return 1\n',
                'src/user.py': BOM + 'from src.base import base\n\n\ndef user():\n    return base()\n',
                'web/a.ts': BOM + "import { b } from './b';\n\nexport function a() {\n  return b();\n}\n",
                'web/b.ts': 'export function b() {\n  return 1;\n}\n',
            }
        )
        assert cls.r.run('build')[0] == 0

    def test_a_python_file_with_a_mark_is_read_by_the_language_reader_with_its_imports_and_names(self):
        code, out = self.r.run('show', 'src/user.py')
        self.assertIn("read by the language's reader", out)
        self.assertNotIn('could not read it', out)
        self.assertIn('Public names: user', out)
        self.assertIn('Imports from this project: src/base.py', out)

    def test_who_imports_a_file_is_found_through_an_importer_that_starts_with_a_mark(self):
        code, out = self.r.run('reach', 'src/base.py')
        self.assertIn('src/user.py', out)

    def test_a_typescript_file_with_a_mark_has_its_import_found(self):
        code, out = self.r.run('reach', 'web/b.ts')
        self.assertIn('web/a.ts', out)


if __name__ == '__main__':
    unittest.main()
