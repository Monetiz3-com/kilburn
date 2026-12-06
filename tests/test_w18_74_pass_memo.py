"""A pass reads one commit once. The count of git processes in one page pass is held under a ceiling, and the
memo lives for its pass only: a pass after main moved reads main's new settings."""

import json
import os
import re
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project, git_
from sfk import common, page

CEILING = 36  # git processes in one page pass over the project below: 29 with the memo, 56 without it
# (one more than before: the start rule's read of main, which the page now asks first)


class OnePageGitCount(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for i in range(3):
            self.p.pr('T%d' % (i + 1), {'src/feature%d.txt' % i: 'x\n'})

    def count(self):
        calls = []
        real = common.run

        def spy(cmd, *a, **k):
            if cmd and cmd[0] == 'git':
                calls.append(cmd)
            return real(cmd, *a, **k)

        with mock.patch.object(common, 'run', spy):
            page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        return calls

    def test_one_page_pass_starts_few_git_processes_and_the_settings_are_read_once(self):
        calls = self.count()
        reads = [c for c in calls if 'show' in c and any(x.endswith(':.factory/config.json') for x in c)]
        self.assertLessEqual(len(calls), CEILING, 'git processes in one page pass: %d' % len(calls))
        self.assertLessEqual(len(reads), 2, 'the settings were read %d times' % len(reads))

    def test_the_same_pass_with_a_limit_on_the_replans_of_a_goal_starts_no_more(self):
        """The plan is read once for the page's holds and a goal's item; the setting costs the pass nothing."""
        self.p = Project({'test_cmd': 'true', 'page_issue': 7, 'goal_replans_max': 2}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for i in range(3):
            self.p.pr('T%d' % (i + 1), {'src/feature%d.txt' % i: 'x\n'})
        self.assertLessEqual(len(self.count()), CEILING)

    def test_without_the_memo_the_same_pass_starts_many_more(self):
        with mock.patch.object(common, 'REFTOKEN', re.compile('(?!)')):  # nothing is kept
            calls = self.count()
        self.assertGreater(len(calls), CEILING, len(calls))

    def test_the_memo_does_not_outlive_its_pass_a_pass_after_main_moved_reads_the_new_settings(self):
        from sfk import tasks

        @common.one_pass
        def a_pass():
            ref = 'refs/remotes/origin/main'
            first = tasks.show(self.p.root, ref, '.factory/config.json')
            again = tasks.show(self.p.root, ref, '.factory/config.json')  # the second read is the memo's
            self.assertEqual(first, again)
            return json.loads(first).get('owner_items_max')

        before = a_pass()
        self.assertEqual(common.MEMO, [])  # nothing is kept after the pass
        self.p.main_commit('the settings change', {'.factory/config.json': dict(self.p.rules, owner_items_max=7)})
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.assertEqual(a_pass(), 7)
        self.assertNotEqual(before, 7)

    def test_a_fetch_inside_a_pass_forgets_what_was_read(self):
        self.p.main_commit('one')
        with mock.patch.object(common, 'MEMO', [{}]):
            before = common.git(self.p.root, 'rev-parse', 'refs/remotes/origin/main').stdout.strip()
            self.p.main_commit('two')  # origin moves under us
            common.git(self.p.root, 'fetch', '-q', 'origin', '+refs/heads/main:refs/remotes/origin/main')
            after = common.git(self.p.root, 'rev-parse', 'refs/remotes/origin/main').stdout.strip()
        self.assertNotEqual(before, after)

    def test_the_contents_read_after_a_fetch_inside_a_pass_are_those_of_the_new_commit(self):
        from sfk import tasks

        ref = 'refs/remotes/origin/main'
        with mock.patch.object(common, 'MEMO', [{}]):
            first = tasks.show(self.p.root, ref, '.factory/config.json')
            self.p.main_commit('the settings change', {'.factory/config.json': dict(self.p.rules, owner_items_max=7)})
            self.assertEqual(tasks.show(self.p.root, ref, '.factory/config.json'), first)  # no fetch yet: the same
            git_(self.p.root, 'fetch', '-q', 'origin')
            common.git(self.p.root, 'fetch', '-q', 'origin', '+refs/heads/main:' + ref)  # a fetch of the pass
            self.assertNotEqual(tasks.show(self.p.root, ref, '.factory/config.json'), first)

    def test_threads_reading_and_forgetting_inside_one_pass_never_break_the_memo(self):
        from concurrent.futures import ThreadPoolExecutor

        def work(i):
            for j in range(40):
                common.git(self.p.root, 'rev-parse', 'refs/remotes/origin/main')
                common.git(self.p.root, 'show', 'refs/remotes/origin/main:.factory/config.json', check=False)
                if (i + j) % 5 == 0:
                    common.git(self.p.root, 'status', '--short')  # not a read: forgets where refs point
            return True

        with mock.patch.object(common, 'MEMO', [{}]), ThreadPoolExecutor(6) as pool:
            self.assertEqual(list(pool.map(work, range(6))), [True] * 6)

    def test_a_key_forgotten_the_moment_after_it_is_kept_is_still_answered(self):
        class Forgetful(dict):  # another thread forgets every key right after this one stored its answer
            def __setitem__(self, key, value):
                super().__setitem__(key, value)
                self.clear()

        with mock.patch.object(common, 'MEMO', [Forgetful()]):
            sha = common.git(self.p.root, 'rev-parse', 'refs/remotes/origin/main').stdout.strip()
            shown = common.git(self.p.root, 'show', 'refs/remotes/origin/main:.factory/config.json', check=False)
        self.assertEqual(len(sha), 40)
        self.assertEqual(shown.returncode, 0)

    def test_a_local_branch_name_is_never_kept(self):
        with mock.patch.object(common, 'MEMO', [{}]):
            a = common.git(self.p.root, 'rev-parse', 'main').stdout.strip()
            self.p.main_commit('moves the local main too')
            git_(self.p.root, 'checkout', '-q', 'main')
            b = common.git(self.p.root, 'rev-parse', 'main').stdout.strip()
        self.assertNotEqual(a, b)


if __name__ == '__main__':
    unittest.main()
