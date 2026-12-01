"""A settings file with a key of the project's own, before set-up has run, is refused with the way on: set-up keeps the
key. Through the command line (`map`, and install before set-up)."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory


class AKeyOfTheProjectsOwn(unittest.TestCase):
    def run_it(self, settings, *argv):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps(settings))
        err = io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
            contextlib.redirect_stderr(err),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = factory.main(list(argv))
        return code, err.getvalue()

    def test_map_and_install_before_set_up_name_set_up_as_the_way_on(self):
        for argv in (('map',), ('install', '--tool', 'claude', '--before-set-up')):
            with self.subTest(argv):
                code, said = self.run_it({'repo': 'acme/widgets', 'my_own_key': 1}, *argv)
                self.assertEqual(code, 1)
                self.assertIn('my_own_key is not a setting the kit knows', said)
                self.assertIn('If it is a misspelling of a setting, correct the spelling first', said)
                self.assertIn('run set-up, which keeps a setting of your own', said)
                self.assertNotIn('correct that answer', said)

    def test_another_unusable_setting_keeps_its_words(self):
        code, said = self.run_it({'repo': 'acme/widgets', 'test_cmd': 5}, 'map')
        self.assertEqual(code, 1)
        self.assertIn('correct that answer', said)


if __name__ == '__main__':
    unittest.main()
