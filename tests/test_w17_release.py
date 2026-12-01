"""W17 lines 3, 25 and 26: a transient staging failure does not pause landings for ever; each failure of a stuck release
is a new occurrence with its own press; and a repeated rollback is counted. Nothing here runs in a real account: the
hosting is a shell script."""

import unittest
from unittest import mock

import test_release

from sfk import approvals, release


class Staging(test_release.Release):
    def record(self, item, sha, value='retry'):
        return {'item': item, 'version': sha, 'value': value, 'who': 'olive', 'at': 'x', 'via': 'page'}

    def stuck(self):
        sha = self.land('1')
        self.flag.unlink()
        self.assertEqual(self.stage(sha), 'failed')
        return sha

    def test_a_first_failure_is_tried_once_more_by_itself_and_a_blip_clears_the_pause(self):
        sha = self.stuck()
        self.assertIn('paused', release.paused(self.gh, self.cfg, self.root))
        self.flag.write_text('')  # the blip is over
        self.assertEqual(self.stage(sha), 'verified')
        self.assertEqual(release.paused(self.gh, self.cfg, self.root), '')

    def test_two_failures_stop_the_retries_and_offer_the_owner_a_press_which_tries_again(self):
        sha = self.stuck()
        self.assertEqual(self.stage(sha), 'failed')  # the second try fails too
        runs = len([x for x in self.log_lines() if x.startswith('staging')])
        self.assertEqual(self.stage(sha), 'failed')  # no third try by itself
        self.assertEqual(len([x for x in self.log_lines() if x.startswith('staging')]), runs)
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertEqual(item['values'], ['retry'])
        self.assertIn('/staging/2', item['item'])
        self.flag.write_text('')
        got = release.choose(self.gh, self.cfg, self.root, self.record(item['item'], sha), out=self.out.append)
        self.assertEqual(got, 'verified')
        self.assertEqual(release.paused(self.gh, self.cfg, self.root), '')

    def test_every_account_that_computes_the_page_names_the_same_staging_item(self):
        import copy

        sha = self.stuck()
        self.stage(sha)
        runner = copy.copy(self.gh)  # the runner's page is computed by another account
        runner.me = 'a-page-reader'  # not the machine's account
        self.assertEqual(
            [i['item'] for i in release.release_items(runner, self.cfg, self.root)],
            [i['item'] for i in release.release_items(self.gh, self.cfg, self.root)],
        )
        self.assertEqual(len(release.release_items(runner, self.cfg, self.root)), 1)

    def test_a_later_failure_of_the_same_version_is_a_new_press_not_the_old_one(self):
        sha = self.stuck()
        self.stage(sha)
        (first,) = release.release_items(self.gh, self.cfg, self.root)
        release.choose(
            self.gh, self.cfg, self.root, self.record(first['item'], sha), out=self.out.append
        )  # fails again
        (second,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertNotEqual(first['item'], second['item'])


class Repeats(test_release.Release):
    def test_a_second_identical_rollback_is_counted_so_the_next_press_is_a_new_one(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second, 0), 'rolled back')
        self.assertEqual(release.rollbacks(self.gh, second, self.cfg), 1)
        self.assertEqual(self.promote(second, 1), 'rolled back')
        self.assertEqual(release.rollbacks(self.gh, second, self.cfg), 2)  # not skipped as "the same status"
        items = [i for i in release.release_items(self.gh, self.cfg, self.root) if i['values'] == ['promote']]
        self.assertEqual([i['item'] for i in items], [approvals.item('release', second[:12], 2)])

    def test_the_choice_item_is_the_same_for_the_machine_and_for_the_runners_page(self):
        import copy

        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        runner = copy.copy(self.gh)
        runner.me = 'a-page-reader'  # not the machine's account

        def names(gh):
            return [i['item'] for i in release.release_items(gh, self.cfg, self.root) if '/choice/' in i['item']]

        self.assertEqual(names(runner), names(self.gh))
        self.assertEqual(len(names(runner)), 1)

    def test_with_no_merger_named_nothing_is_counted_not_even_a_status_with_no_creator(self):
        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        self.assertEqual(release.tries(self.gh, self.cfg, sha, release.PRODUCTION, 'needs a choice'), 1)
        for st in self.gh.statuses_[sha]:  # the stored ones: `statuses` answers with copies, in GitHub's shapes
            st['creator'] = None  # a null creator is nobody
        self.assertEqual(release.tries(self.gh, self.cfg, sha, release.PRODUCTION, 'needs a choice'), 0)
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger='')
        self.assertEqual(release.tries(self.gh, self.cfg, sha, release.PRODUCTION, 'needs a choice'), 0)

    def test_each_failure_of_a_first_release_is_a_new_choice(self):
        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        (one,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        rec = {'item': one['item'], 'version': sha, 'value': 'retry', 'who': 'olive', 'at': 'x', 'via': 'page'}
        self.assertEqual(release.choose(self.gh, self.cfg, self.root, rec, out=self.out.append), 'needs a choice')
        (two,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertNotEqual(one['item'], two['item'])  # a press after the fault is mended is not "already applied"
        self.flag.write_text('')
        rec = dict(rec, item=two['item'])
        self.assertEqual(release.choose(self.gh, self.cfg, self.root, rec, out=self.out.append), 'released')

    def test_an_interrupted_release_after_prod_moved_leaves_a_choice_not_nothing(self):
        sha = self.verified('1')
        with mock.patch.object(release, 'run_at', side_effect=OSError('No space left on device')):
            self.assertEqual(self.promote(sha), 'needs a choice')
        self.assertEqual(self.prod(), sha)  # prod moved first, as it always does
        (choice,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(choice['version'], sha)


CASES = (Staging, Repeats)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for case in CASES:
        suite.addTests(case(n) for n in vars(case) if n.startswith('test_'))
    return suite


if __name__ == '__main__':
    unittest.main()
