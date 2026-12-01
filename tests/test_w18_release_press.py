"""On a page with no buttons every release item (promote, staging retry, release choice) carries the one command
the owner copies, with its item, version and value; with buttons it points to them. The hosting is a shell script;
nothing runs in a real account."""

import unittest

import release_fast

from sfk import release


class Press(release_fast.Fast):
    def command(self, item, value):
        return 'approve-local --item %s --version %s --value %s' % (item['item'], item['version'], value)

    def test_the_promote_offer_carries_the_command_to_copy(self):
        self.verified('1')
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertIn(self.command(item, 'promote'), item['sentence'])

    def test_the_staging_retry_carries_it_too(self):
        self.land('1')
        self.flag.unlink()
        for _ in range(2):
            release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)
        (stuck,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertIn(self.command(stuck, 'retry'), stuck['sentence'])

    def test_the_release_choice_carries_it_with_the_values_to_pick_from(self):
        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        (choice,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertIn(self.command(choice, 'VALUE') + '`, VALUE being one of retry, hold', choice['sentence'])

    def test_where_the_page_has_buttons_the_sentence_points_to_them(self):
        self.cfg['approve_url'] = 'https://pages.example/approve'
        self.verified('1')
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertIn('Use the buttons on this page.', item['sentence'])
        self.assertNotIn('approve-local', item['sentence'])


if __name__ == '__main__':
    unittest.main()
