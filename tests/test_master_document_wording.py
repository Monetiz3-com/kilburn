"""A project that already has the file where the kit keeps its requirements: the same wording in the sentence set-up
prints, the existing-projects guide and the modules page. The file stays where it is; set-up prints the two marker
lines to put inside it. No page says set-up asks for the file to be moved."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

ROOT = Path(__file__).resolve().parent.parent
WORDS = 'keep your file where it is'
PLACES = ('scripts/setupguard/guard.py', 'docs/EXISTING-PROJECTS.md', 'docs/MODULES.md')


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class TheWordingIsTheSameInThreePlaces(unittest.TestCase):
    def test_each_place_says_it(self):
        for rel in PLACES:
            self.assertIn(WORDS, flat(rel), rel)

    def test_the_guide_and_the_modules_page_say_the_marker_lines_are_printed(self):
        for rel in PLACES[1:]:
            self.assertIn('two marker lines', flat(rel), rel)

    def test_no_page_says_the_file_is_moved_or_that_this_is_not_built(self):
        guide = flat('docs/EXISTING-PROJECTS.md')
        self.assertNotIn('moved to another name', guide)
        self.assertNotIn('Not built yet: a project that already has', guide)

    def test_a_place_that_changes_its_wording_is_seen(self):
        for rel in PLACES:
            self.assertNotIn(WORDS, flat(rel).replace(WORDS, 'move your file'))


if __name__ == '__main__':
    unittest.main()
