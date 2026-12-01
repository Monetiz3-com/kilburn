"""What the page says about a failed release: only the cards that were in the failed version, and the real reason when
there is nothing to go back with."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_release

from sfk import release


class Words(unittest.TestCase):
    _R = test_release.Release
    setUp, land, verified, main, promote, stage, prod, log_lines = (
        _R.setUp,
        _R.land,
        _R.verified,
        _R.main,
        _R.promote,
        _R.stage,
        _R.prod,
        _R.log_lines,
    )
    stopped_release, choice = _R.stopped_release, _R.choice

    def test_a_failed_staging_names_the_card_of_the_failed_version_not_the_ones_landed_before_it(self):
        self.verified('11')
        self.flag.unlink()
        self.assertEqual(self.stage(self.land('12')), 'failed')
        said = release.paused(self.gh, self.cfg, self.root)
        self.assertIn('for card 12', said)
        self.assertNotIn('11', said)

    def test_a_failed_staging_names_every_card_landed_since_the_last_version_that_verified(self):
        self.verified('11')
        self.flag.unlink()
        self.land('12')  # landed between passes: never staged, and as likely the cause
        self.assertEqual(self.stage(self.land('13')), 'failed')
        said = release.paused(self.gh, self.cfg, self.root)
        self.assertIn('cards 13, 12', said)
        self.assertNotIn('11', said)

    def test_a_rolled_back_release_names_only_the_card_that_was_rolled_back(self):
        self.promote(self.verified('11'))
        second = self.verified('12')
        self.flag.unlink()
        self.assertEqual(self.promote(second), 'rolled back')
        said = release.page_notes(self.gh, self.cfg, self.root)[0]
        self.assertIn('for card 12', said)
        self.assertNotIn('11', said)

    def test_a_stopped_release_with_no_rollback_command_names_that_setting_not_a_missing_earlier_version(self):
        del self.cfg['rollback_cmd']
        self.stopped_release()
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if 'retry' in i['values']]
        self.assertIn('rollback_cmd', item['sentence'])
        self.assertNotIn('nothing earlier', item['sentence'])


if __name__ == '__main__':
    unittest.main()
