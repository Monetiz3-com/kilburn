"""AD32: a change on a risky data path is a data change whatever its manifest says, and a first release that failed its
check always has a way out on the page. Nothing here runs in a real account: the hosting is a shell script."""

import json
import unittest

import test_release
from test_page import commit

from sfk import approvals, release


class DataPath(test_release.Release):
    def second_release_fails(self, path):
        first = self.verified('1')
        self.promote(first)
        commit(
            self.root,
            'docs/tasks/2/task.json',
            json.dumps({'id': '2', 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true'}),
            1_800_000_000,
        )
        commit(self.root, path, 'alter table users add column x;', 1_800_000_001)
        second = self.verified('2')
        self.flag.unlink()
        return first, second

    def test_a_change_on_a_database_path_is_a_data_change_though_its_manifest_says_none(self):
        first, second = self.second_release_fails('db/migrations/0002.sql')
        self.assertEqual(self.promote(second), 'needs a choice')  # not rolled back by itself
        self.assertNotIn('rollback %s' % second, self.log_lines())
        choice = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual([i['values'] for i in choice], [['drop', 'hold']])

    def test_a_change_off_the_data_paths_is_still_rolled_back_by_itself(self):
        first, second = self.second_release_fails('src/app.py')
        self.assertEqual(self.promote(second), 'rolled back')
        self.assertIn('rollback %s' % second, self.log_lines())


class FirstRelease(test_release.Release):
    def first_fails(self):
        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        return sha

    def test_a_first_failed_release_offers_try_again_and_hold_on_the_page(self):
        sha = self.first_fails()
        choice = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual([(i['version'], i['values']) for i in choice], [(sha, ['retry', 'hold'])])
        self.assertIn('nothing earlier', choice[0]['sentence'])
        self.assertNotIn(sha[:12], choice[0]['title'])  # named by what it holds, not by a commit hash
        self.assertIn('card 1', choice[0]['title'])

    def record(self, sha, value):
        return {
            'item': approvals.item(
                'release',
                sha[:12],
                'choice',
                release.tries(self.gh, self.cfg, sha, release.PRODUCTION, 'needs a choice'),
            ),
            'version': sha,
            'value': value,
            'who': 'olive',
            'at': 'x',
            'via': 'page',
        }

    def test_try_again_runs_the_steps_once_more_and_releases_when_the_check_now_passes(self):
        sha = self.first_fails()
        self.flag.write_text('')
        got = release.choose(self.gh, self.cfg, self.root, self.record(sha, 'retry'), out=self.out.append)
        self.assertEqual(got, 'released')
        self.assertEqual(release.production_status(self.gh, self.cfg, self.root)[1]['state'], 'success')

    def test_try_again_that_fails_again_asks_the_same_choice(self):
        sha = self.first_fails()
        got = release.choose(self.gh, self.cfg, self.root, self.record(sha, 'retry'), out=self.out.append)
        self.assertEqual(got, 'needs a choice')
        choice = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual([i['values'] for i in choice], [['retry', 'hold']])


def load_tests(loader, tests, pattern):  # only this file's own tests, not the ones the base class brings along
    suite = unittest.TestSuite()
    for case in (DataPath, FirstRelease, StaleFailedRelease):
        names = [n for n in vars(case) if n.startswith('test_')]
        suite.addTests(case(n) for n in names)
    return suite


class StaleFailedRelease(test_release.Release):
    def test_a_failed_first_release_is_still_offered_after_more_landings_than_the_page_looks_back(self):
        sha = self.verified('1')
        self.flag.unlink()
        self.assertEqual(self.promote(sha), 'needs a choice')
        for n in range(release.RECENT + 5):  # more landings than the lookback, none of them released
            commit(self.root, 'docs/more/%d.txt' % n, 'x', 1_800_000_100 + n)
        sh = __import__('helpers').sh
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        choice = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual([i['version'] for i in choice], [sha])
