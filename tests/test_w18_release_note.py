"""The page's note on a production release that stopped names only what that release held (not a card released
before it) and never shows a commit hash. The hosting is a shell script; nothing runs in a real account."""

import re
import unittest

import release_fast

from sfk import release


class Note(release_fast.Fast):
    def stopped(self):
        first = self.verified('1')
        self.assertEqual(self.promote(first), 'released')
        self.cfg['rollback_cmd'] = ''  # nothing to roll back with: the release stays stopped
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second), 'needs a choice')
        return second

    def test_the_note_names_the_stopped_releases_card_only_and_shows_no_hash(self):
        self.stopped()
        (note,) = [x for x in release.page_notes(self.gh, self.cfg, self.root) if x.startswith('production release')]
        self.assertIn('the change for card 2', note)
        self.assertNotIn('cards', note)  # card 1 was released before: it is not listed again
        self.assertEqual(re.findall(r'\b[0-9a-f]{12,40}\b', note), [])

    def test_the_choice_title_names_the_stopped_releases_card_only(self):
        self.stopped()
        (choice,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertIn('the change for card 2', choice['title'])


if __name__ == '__main__':
    unittest.main()
