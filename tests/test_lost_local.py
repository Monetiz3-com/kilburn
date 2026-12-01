"""What this computer had and no longer has (the owner's private words, the approval records) is said on the page, once
the project is known to have had it: through the page's own entry."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_decisions

from repo_helpers import Project
from sfk import halts, page

NOW = test_decisions.NOW
TERMS = '.factory/local-leak-terms.txt'


class Lost(unittest.TestCase):
    def setUp(self):
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.p = Project(
            rules={
                'owners': ['olive'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(Path(tempfile.mkdtemp()) / 'applied'),
                'page_issue': 90,
            }
        )
        self.gh = self.p.gh
        self.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, NOW).start()
        self.addCleanup(mock.patch.stopall)

    def said(self):
        data = page.compute(self.p.root, self.p.cfg(), self.gh, {'failing': [], 'ok': True})[1]
        return ' '.join(data['owner_notes'])

    def terms(self, text=None):
        f = self.p.root / TERMS
        f.parent.mkdir(parents=True, exist_ok=True)
        f.unlink(missing_ok=True) if text is None else f.write_text(text)

    def test_a_project_that_never_had_the_file_says_nothing(self):
        self.assertNotIn('private words', self.said())

    def test_a_file_that_was_here_and_is_gone_is_said_until_it_is_back_or_made_empty(self):
        self.terms('Acme\n')
        self.assertNotIn('private words', self.said())  # here: remembered on GitHub
        self.terms(None)  # a new disk, a fresh clone
        self.assertIn("no longer has the file of the owner's private words", self.said())
        self.terms('')  # made empty on purpose: it says "none"
        self.assertNotIn('private words', self.said())

    def test_the_approval_records_that_were_here_and_are_gone_are_said(self):
        self.store.mkdir(parents=True)
        (self.store / 'a-record').write_text('x')
        self.assertNotIn('approval records', self.said())
        (self.store / 'a-record').unlink()
        self.assertIn("no longer has the owner's approval records", self.said())

    def test_a_whole_records_folder_that_is_gone_is_said_too_and_a_folder_never_made_says_nothing(self):
        self.assertNotIn('approval records', self.said())  # the folder was never made
        self.store.mkdir(parents=True)
        (self.store / 'a-record').write_text('x')
        self.assertNotIn('approval records', self.said())
        shutil.rmtree(self.store)  # the folder itself is gone, as on a new disk
        self.assertIn("no longer has the owner's approval records", self.said())

    def test_a_runner_that_starts_on_a_computer_that_kept_nothing_says_what_was_rebuilt_for_a_day(self):
        cfg = self.p.cfg()
        with halts.holding(self.gh, cfg, self.p.root):  # a runner runs here, and stops cleanly
            halts.hold(self.gh, cfg, self.p.root)
        self.assertNotIn('rebuilt', self.said())  # a first start rebuilds nothing
        shutil.rmtree(self.p.root / '.factory')  # a new disk
        self.assertEqual(halts.hold(self.gh, cfg, self.p.root), '')  # it starts
        self.assertIn('rebuilt it from GitHub', self.said())
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-02T09:00:01Z'}):  # a day and a second later
            self.assertNotIn('rebuilt', self.said())

    def test_the_mark_is_the_factorys_own_so_a_forged_one_remembers_nothing(self):
        self.gh.say(90, 'a-stranger', '<!-- factory-had {"terms": true} -->\nKept on a computer.')
        self.assertNotIn('private words', self.said())


if __name__ == '__main__':
    unittest.main()
