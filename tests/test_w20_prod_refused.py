"""A production push that the prod branch refuses (a protected branch) is said on the page with its reason, and
repeated passes write nothing more. Through the machine pass and the page."""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import release_fast
from test_mergejob import FEATURE

from helpers import sh
from repo_helpers import Project
from sfk import approvals, mergejob, release


class ProdRefused(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.store = Path(tempfile.mkdtemp()) / 'records'
        rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'staging_cmd': 'true',
            'verify_cmd': 'true',
            'production_cmd': 'true',
            'approval_store': str(self.store),
            'owners': ['olive'],
        }
        self.p = Project(rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        origin = sh('git', '-C', str(self.p.root), 'remote', 'get-url', 'origin').strip()
        hook = Path(origin) / 'hooks' / 'pre-receive'  # what a protected branch does: refuse the push
        hook.write_text('#!/bin/sh\nwhile read old new ref; do [ "$ref" = refs/heads/prod ] && exit 1; done\nexit 0\n')
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR)

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_a_refused_push_says_why_and_a_repeated_refusal_writes_no_more(self):
        self.machine()  # stages the newest version
        (offer,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        approvals.Store(self.store).put(
            {'item': offer['item'], 'version': offer['version'], 'value': 'promote', 'who': 'olive',
             'at': '2030-01-01T09:00:00Z', 'via': 'page'}
        )  # fmt: skip
        self.machine()
        sha = offer['version']
        count = len([s for s in self.p.gh.statuses(sha) if s['context'] == release.PRODUCTION])
        for _ in range(3):
            self.machine()
        self.assertEqual(len([s for s in self.p.gh.statuses(sha) if s['context'] == release.PRODUCTION]), count)
        self.assertLessEqual(count, 2)
        body = self.p.gh.issues_[7]['body']
        self.assertIn('refused', body)  # the page gives the reason, not only 'releasing'
        self.assertIn('declined', body)  # git's own words
        self.assertIn("Let the machine's account push to the prod branch", body)  # and what to do about it
        self.assertNotIn('releasing', body)

    def test_a_push_refused_because_prod_moved_on_says_a_person_decides_not_that_it_is_protected(self):
        origin = sh('git', '-C', str(self.p.root), 'remote', 'get-url', 'origin').strip()
        (Path(origin) / 'hooks' / 'pre-receive').unlink()  # prod is not protected here: it has moved on without us
        self.machine()
        (offer,) = [
            i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']
        ]
        approvals.Store(self.store).put(
            {'item': offer['item'], 'version': offer['version'], 'value': 'promote', 'who': 'olive',
             'at': '2030-01-01T09:00:00Z', 'via': 'page'}
        )  # fmt: skip
        root = str(self.p.root)
        hotfix = sh(
            'git', '-C', root, '-c', 'user.name=x', '-c', 'user.email=x@x', 'commit-tree', 'HEAD^{tree}', '-m', 'hotfix'
        )
        sh(
            'git', '-C', root, 'push', '-q', 'origin', '%s:refs/heads/prod' % hotfix.strip()
        )  # not part of main's history
        with mock.patch.object(release, 'fetch_prod', return_value=''):  # prod is read just before it moves
            self.machine()
        body = self.p.gh.issues_[7]['body']
        self.assertIn('Production has moved on without the factory', body)
        self.assertNotIn("Let the machine's account push", body)  # prod is not protected here


if __name__ == '__main__':
    unittest.main()


class RefusedThenKilled(release_fast.Fast):
    def test_after_a_refusal_a_push_that_goes_through_and_is_cut_off_still_names_the_old_version(self):
        first = self.verified('1')
        self.assertEqual(self.promote(first), 'released')
        sha = self.verified('2')
        origin = sh('git', '-C', str(self.root), 'remote', 'get-url', 'origin').strip()
        hook = Path(origin) / 'hooks' / 'pre-receive'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR)
        with self.assertRaises(release.Refused):
            self.promote(sha)
        hook.unlink()  # the owner let the account push
        with mock.patch.object(release, 'failed_steps', side_effect=SystemExit('killed')):
            with self.assertRaises(SystemExit):
                self.promote(sha)
        self.assertEqual(self.prod(), sha)
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertEqual((item['version'], item['values']), (sha, ['drop', 'hold']))  # the old version is known
