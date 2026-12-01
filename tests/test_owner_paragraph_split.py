"""The owner's paragraph about the code is two things: the page's, which never builds a map and says "not mapped" only
for what that truly means, and the build step set-up asks. Nothing else a reader does wrong is called "not mapped"."""

import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import codemap
from codemap import ownerwords


class Paragraph(unittest.TestCase):
    cfg = {'main': 'main'}

    def run_page(self, **why):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(ownerwords.kit, 'on', return_value=True):
            with mock.patch.object(ownerwords.kit, 'ask', side_effect=AssertionError('the page built a map')):
                with mock.patch.object(codemap, 'resolve_commit', **why):
                    return ownerwords.paragraph(root, self.cfg)

    def test_a_reader_that_cannot_say_is_not_mapped_and_nothing_is_built(self):
        self.assertEqual(self.run_page(side_effect=codemap.MapError('no such commit')), ownerwords.NOT_MAPPED)
        self.assertEqual(self.run_page(side_effect=OSError('broken')), ownerwords.NOT_MAPPED)

    def test_any_other_failure_is_said_as_a_failure(self):
        said = self.run_page(side_effect=KeyError('x'))
        self.assertIn('could not be read (KeyError)', said)
        self.assertNotIn('not been mapped', said)

    def test_the_map_off_says_nothing(self):
        with mock.patch.object(ownerwords.kit, 'on', return_value=False):
            self.assertEqual(ownerwords.paragraph('/x', self.cfg), '')
            self.assertEqual(ownerwords.built('/x', self.cfg), '')

    def test_the_build_step_asks_the_reader_for_the_text_of_main(self):
        with mock.patch.object(ownerwords.kit, 'on', return_value=True):
            with mock.patch.object(ownerwords.kit, 'ask', return_value='One  area.\n\nMore.') as ask:
                self.assertEqual(ownerwords.built('/x', self.cfg), 'One area.')
        ask.assert_called_once_with('/x', 'refs/remotes/origin/main', 'owner_text')


if __name__ == '__main__':
    unittest.main()
