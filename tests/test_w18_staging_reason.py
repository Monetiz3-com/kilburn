"""A failed staging says why (a missing secret, say) on the page and in the owner's item, so the owner does not
press 'Try again' blind. Goes through the machine pass's release part. The hosting is a shell script; nothing runs in a
real account."""

import unittest

import release_fast

from sfk import release


class Reason(release_fast.Fast):
    def test_the_pause_and_the_owners_item_name_the_reason(self):
        self.cfg['services'] = [dict(self.cfg['services'][1], secret='DB_NOT_THERE')]  # the secret command exits 1
        self.land('1')
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)  # fails
        self.assertIn('DB_NOT_THERE', ' '.join(release.page_notes(self.gh, self.cfg, self.root)))
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)  # fails again by itself
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertIn('DB_NOT_THERE', item['sentence'])


if __name__ == '__main__':
    unittest.main()
