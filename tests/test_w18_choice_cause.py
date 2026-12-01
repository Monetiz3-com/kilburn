"""The choice on a release that was not rolled back says the real reason (a data change, a slow deploy, a
rollback that failed), not always 'it may have changed data'. The hosting is a shell script; nothing runs in a real
account."""

import unittest
from unittest import mock

import release_fast
import test_w14_release_data

from sfk import release


class Cause(release_fast.Fast):
    second_release_fails = test_w14_release_data.DataPath.second_release_fails

    def sentence(self):
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        return item['sentence']

    def test_a_data_change_is_said_to_be_one(self):
        _, second = self.second_release_fails('db/migrations/0002.sql')
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertIn('it may have changed data', self.sentence())

    def test_a_slow_deploy_is_said_to_be_slow_not_a_data_change(self):
        _, second = self.second_release_fails('src/app.py')
        self.cfg['rollback_minutes'] = -1  # the time allowed for going back has already passed
        self.assertEqual(self.promote(second), 'needs a choice')
        said = self.sentence()
        self.assertIn('it took over -1 minutes', said)
        self.assertNotIn('data', said)

    def test_a_rollback_that_failed_is_said_to_have_failed(self):
        _, second = self.second_release_fails('src/app.py')
        self.cfg['rollback_cmd'] = 'false'
        self.assertEqual(self.promote(second), 'needs a choice')
        said = self.sentence()
        self.assertIn('the rollback command failed', said)
        self.assertNotIn('data', said)

    def test_a_long_reason_is_cut_not_the_earlier_version_so_drop_is_still_offered(self):
        _, second = self.second_release_fails('src/app.py')
        self.cfg['rollback_minutes'] = -1
        with mock.patch.object(release, 'failed_steps', return_value='the read-back says ' + 'x' * 120):
            self.assertEqual(self.promote(second), 'needs a choice')
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(item['values'], ['drop', 'hold'])  # there is an earlier version to go back to

    def test_the_stopped_release_is_offered_through_the_machine_pass(self):
        _, second = self.second_release_fails('src/app.py')
        self.cfg['rollback_minutes'] = -1
        self.assertEqual(self.promote(second), 'needs a choice')
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertIn('it took over', item['sentence'])


if __name__ == '__main__':
    unittest.main()
