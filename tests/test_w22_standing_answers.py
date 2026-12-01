"""The status page lists, under a short heading, the owner's standing answers that have no row (the deploy answer and
the yes on a plan of a fresh start): what was said, by whom, when, and what ends it. Nothing on the page can be
pressed for them; a record that is not the owner's marked one is not listed. A new home with no release says so."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

from freshstart import deploysigns, words
from reporting import pagerender
from test_mergejob import Project

from sfk import approvals, common, page, release, setupstops

FACTS = {'failing': [], 'ok': True}


class ThePage(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = Project(
            {
                'owners': ['olive'],
                'approval_source': 'records',
                'approval_store': str(self.tmp / 'records'),
                'page_issue': 7,
            }
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for m in (
            mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'XDG_CONFIG_HOME': str(self.tmp / 'xdg')}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
        ):
            m.start()
            self.addCleanup(m.stop)
        approvals.make_key(self.tmp / 'records')
        real = real_owner_checks()
        real.__enter__()
        self.addCleanup(real.__exit__, None, None, None)
        asked = mock.patch.object(common, 'owner_asks', lambda what, name: None)
        asked.start()
        self.addCleanup(asked.stop)

    def compute(self):
        return page.compute(self.p.root, self.p.cfg(), self.p.gh, FACTS)

    def test_no_answer_no_heading(self):
        body, data = self.compute()
        self.assertEqual(data['standing'], [])
        self.assertNotIn('What you have answered', body)

    def test_each_standing_answer_is_listed_with_its_date_and_what_ends_it_and_has_no_button(self):
        cfg = self.p.cfg()
        deploysigns.record_deploy_no(cfg, self.p.root)
        plan = {'source': 'a', 'commit': 'c' * 40, 'folder': str(self.tmp / 'new'), 'repo': 'acme/new'}
        setupstops.record_fresh_yes(cfg, self.p.root, plan)
        body, data = self.compute()
        items = [r['item'] for r in data['standing']]
        self.assertEqual(sorted(items), sorted([setupstops.DEPLOY_ITEM, setupstops.plan_key(plan)[0]]))
        self.assertIn('## What you have answered', body)
        self.assertIn('cccccccccccc_new_acme_new', body)  # the plan it names: commit, folder and repository
        self.assertEqual([i for i in data['waiting'] if i['item'] in items], [])  # nothing to press
        html = pagerender.render_html(data, cfg)
        self.assertEqual(html.count('What you have answered'), 1)
        self.assertNotIn('settings/fresh-yes', html)
        done = setupstops.pushed_note(self.p.cfg(), self.p.root, setupstops.plan_key(plan)[1])
        done.parent.mkdir(parents=True, exist_ok=True)
        done.write_text('x')  # what a push that landed leaves
        self.assertEqual([r['item'] for r in self.compute()[1]['standing']], [setupstops.DEPLOY_ITEM])

    def test_a_record_that_is_not_the_owners_marked_one_is_not_listed(self):
        rec = {'item': setupstops.FRESH_YES + 'x', 'version': 'v', 'value': 'approve', 'who': 'olive', 'via': 'local'}
        approvals.Store(self.tmp / 'records').put(dict(rec, at=common.fmt(common.now())))
        self.assertEqual(self.compute()[1]['standing'], [])


class TheNewHomeAndRelease(unittest.TestCase):
    def test_a_new_home_with_no_release_says_so_and_the_answers_that_settle_it_do(self):
        key = 'release_unset'
        self.assertEqual(release.release_unset({'new_home': True}), key)
        self.assertEqual(release.release_unset({}), '')  # a project that is not a new home is not asked
        self.assertEqual(release.release_unset({'new_home': True, 'release_none': True}), key)  # a setting alone: no
        self.assertEqual(release.release_unset({'new_home': True, 'production_cmd': 'x', 'verify_cmd': 'y'}), '')

    def test_the_page_carries_the_key(self):
        p = Project({'new_home': True, 'page_issue': 7})
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            self.assertIn(words.RELEASE_UNSET, page.compute(p.root, p.cfg(), p.gh, FACTS)[0])


if __name__ == '__main__':
    unittest.main()
