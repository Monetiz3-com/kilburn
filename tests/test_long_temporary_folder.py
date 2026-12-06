"""A long folder name, as a Mac's temporary folder is, never breaks what the kit says (found by a Mac run of the
fast set): the uninstall list of one path whose undo is long, and the runner's own line behind a long folder."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import uninstall

from sfk.common import DEFAULTS, norun_line

LONG = '/var/folders/' + 'a-long-temporary-folder-for-the-path-test/' * 8


class OnePathWithALongUndo(unittest.TestCase):
    def item(self, path, undo):
        return uninstall.Item('project', 'a file the kit made', undo, True, path, Path(LONG))

    def test_one_path_says_its_whole_command(self):
        undo = 'rm %sfactory.json' % LONG
        self.assertGreater(len(undo), 240)
        said = uninstall.say(self.item(Path(LONG) / 'factory.json', undo))
        self.assertIn('Undo: ' + undo, said)

    def test_a_group_with_a_long_command_is_said_by_its_count(self):
        paths = [Path(LONG) / ('f%d' % n) for n in range(3)]
        said = uninstall.say(self.item(paths, 'rm ' + ' '.join(map(str, paths))))
        self.assertIn('it takes them all (3 paths)', said)


class TheRunnersOwnLineBehindALongFolder(unittest.TestCase):
    def norun(self, lines):
        return norun_line(lines, DEFAULTS['acceptance_norun_patterns'])

    def test_the_words_that_say_why_are_kept(self):
        line = '%snomodule-x/python3: No module named pytest' % LONG
        self.assertGreater(len(line), 200)
        shown = self.norun(['FAIL: test_a', line])
        self.assertIn('No module named pytest', shown)
        self.assertLessEqual(len(shown), 200)
        self.assertTrue(shown.startswith('...'))

    def test_a_short_line_is_given_whole(self):
        line = '/tmp/x/python3: No module named pytest'
        self.assertEqual(self.norun([line + '  ']), line)

    def test_a_long_line_with_the_words_in_front_is_cut_at_its_end(self):
        line = 'ERROR: test_a ' + 'x' * 300
        shown = self.norun([line])
        self.assertTrue(shown.startswith('ERROR: test_a'))
        self.assertTrue(shown.endswith('...'))
        self.assertEqual(len(shown), 200)


if __name__ == '__main__':
    unittest.main()
