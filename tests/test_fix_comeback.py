"""The note for the next chat says the true next step for where the project is, and does not point at a button the page
does not have."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import handoff

from helpers import repo_with_origin


class TheNoteIsTrueToTheState(unittest.TestCase):
    def setUp(self):
        _, self.root = repo_with_origin()

    def note(self, cfg):
        handoff.write(self.root, cfg)
        return handoff.where(self.root).read_text()

    def test_a_button_is_promised_only_where_the_page_has_one(self):
        no_button = handoff.approval_path('real', {'mode': 'real'})
        self.assertIn('there are no buttons', no_button)
        self.assertIn('approve-local', no_button)
        with_button = handoff.approval_path('real', {'mode': 'real', 'approve_url': 'https://approve.example/x'})
        self.assertIn('is the button the page shows', with_button)
        self.assertIn('In practice mode there are no buttons', handoff.approval_path('practice', {}))
        self.assertIn('there are no buttons', self.note({'mode': 'real'}))
        self.assertTrue(isinstance(Path(self.root), Path))


if __name__ == '__main__':
    unittest.main()
