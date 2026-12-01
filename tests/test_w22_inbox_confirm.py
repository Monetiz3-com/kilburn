"""The inbox through the machine's pass and the page: a proposal is kept with its hash, shown to the owner in words,
and changes nothing until the owner's press; a press is for one exact proposal; a proposal that asks for a control, a
setting, a secret or a file outside the plan is refused. With a stand-in for the one read-only run."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from inbox import propose, store, words
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import approvals, decisions, mergejob


class Said(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.records = Path(tempfile.mkdtemp()) / 'records'
        self.rules = {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.records), 'owners': ['olive']}
        self.p = Project(self.rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.proposal = {'kind': 'new requirement', 'reqs': ['R-4'], 'text': 'an export to a sheet', 'conflicts': []}
        self.run = lambda row: dict(self.proposal)
        mock.patch.object(propose, 'classifier', lambda cfg, root=None: self.run).start()

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def say(self, words='We need an export to a sheet.'):
        return store.write(self.p.gh, self.p.cfg(), words, 'a person')

    def row(self, n):
        return next(r for r in store.items(self.p.gh, self.p.cfg()) if r['n'] == n)

    def press(self, n, value, who='olive'):
        row = self.row(n)
        name = approvals.item('inbox', n, row['proposal'].get('hash') or 'asis')
        approvals.Store(self.records).put(
            {'item': name, 'version': row['proposal'].get('hash') or 'asis', 'value': value, 'who': who,
             'at': '2030-01-01T09:30:00Z', 'via': 'page'}
        )  # fmt: skip

    def issues(self):
        return sorted(self.p.gh.issues_)

    def test_a_proposal_is_kept_with_its_hash_shown_in_words_and_changes_nothing(self):
        n = self.say()
        before = (self.issues(), len(self.p.gh.open_prs()))
        for _ in range(3):
            self.machine()
        row = self.row(n)
        self.assertEqual((row['state'], row['kind'], len(row['proposal']['hash'])), ('waiting', 'new requirement', 10))
        page = self.p.gh.issues_[7]['body']
        self.assertIn('In your inbox: We need an export to a sheet.', page)
        self.assertIn('something new you want', page)
        self.assertEqual((self.issues(), len(self.p.gh.open_prs())), before)  # no card, no plan change, nothing else

    def test_what_is_not_confirmed_as_the_owners_says_so_and_never_you_said(self):
        self.say()
        self.machine()
        page = self.p.gh.issues_[7]['body']
        self.assertIn('not confirmed as yours', page)  # the account is not the owner's here
        self.assertNotIn('you said', page.lower())

    def test_the_owners_press_drops_the_item_and_a_stranger_cannot(self):
        n = self.say()
        self.machine()
        self.press(n, 'drop', who='stranger')
        self.machine()
        self.assertEqual(self.row(n)['state'], 'waiting')  # not an owner: not used
        self.press(n, 'drop')
        self.machine()
        self.assertEqual(
            (self.row(n)['state'], self.row(n)['pointer']), ('closed', 'dropped:' + self.row(n)['proposal']['hash'])
        )

    def test_an_item_that_is_gone_when_the_press_is_read_ends_in_words_and_the_press_is_used_up(self):
        n = self.say()
        self.machine()
        self.press(n, 'approve')
        real, said = decisions.approvals.read, []

        def read(*a):
            found = real(*a)
            said.append(True)  # the page offered it, the press is valid: the item goes before it is acted on
            return found

        def items(gh, cfg, kind='', card=''):
            rows = real_items(gh, cfg, kind, card)
            return [r for r in rows if r['n'] != n] if said else rows

        real_items = store.items
        out = []
        with mock.patch.object(decisions.approvals, 'read', read), mock.patch.object(store, 'items', items):
            done = decisions.apply(self.p.gh, self.p.cfg(), self.p.root, out=out.append)
        self.assertEqual(done, [words.GONE])
        self.assertEqual(decisions.apply(self.p.gh, self.p.cfg(), self.p.root, out=out.append), [])  # used up

    def test_a_press_for_one_proposal_does_not_apply_to_a_changed_one(self):
        n = self.say()
        self.machine()
        old = self.row(n)['proposal']['hash']
        self.press(n, 'approve')
        new = dict(self.proposal, text='an export to a sheet, and to a file', hash='ffffffffff')
        self.p.gh.comment(
            n, 'Factory: a proposal for this item.\n<!-- factory-inbox-proposal %s -->' % __import__('json').dumps(new)
        )
        with mock.patch.object(propose, 'classifier', lambda cfg, root=None: None):
            self.machine()
        self.assertNotEqual(old, self.row(n)['proposal']['hash'])
        self.assertEqual(self.row(n)['state'], 'waiting')  # the old press named the old proposal: it was not used
        self.assertIn('was not used', self.p.gh.issues_[7]['body'])

    def test_a_proposal_that_asks_for_a_control_a_setting_a_secret_or_a_file_outside_the_plan_is_refused(self):
        for bad in (
            dict(self.proposal, text='set max_failures to 99'),
            dict(self.proposal, text='halt the team now'),
            dict(self.proposal, text='use the key ' + 'AKIA' + 'ABCDEFGHIJKLMNOP'),
            dict(self.proposal, text='edit src/app.py to add it'),
            dict(self.proposal, kind='instruction', scope='settings', text='change everything'),
        ):
            self.run = lambda row, bad=bad: bad
            n = self.say('please do something %d' % len(self.issues()))
            self.machine()
            row = self.row(n)
            self.assertEqual((row['proposal'], bool(row['refused'])), ({}, True), bad)
        page = self.p.gh.issues_[7]['body']
        self.assertIn('could not be turned into a proposal', page)
        self.assertNotIn('--value approve', page)  # a thing that could not be proposed is only dropped, never approved

    def test_a_halted_merge_job_still_keeps_what_is_said_starts_no_model_run_and_opens_nothing(self):
        from sfk.common import merge_halt_file

        merge_halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        merge_halt_file(self.p.root).write_text('main differs from the graded tree\n')
        n = self.say()
        before = (self.issues(), len(self.p.gh.open_prs()))
        self.machine()
        self.assertEqual(self.row(n)['state'], 'open')  # kept and read, not proposed: a halt starts no model run
        self.assertEqual((self.issues(), len(self.p.gh.open_prs())), before)

    def test_a_thing_that_asks_for_nothing_can_only_be_dropped(self):
        self.proposal = {'kind': 'not-actionable', 'reqs': [], 'text': 'it was a greeting', 'conflicts': []}
        n = self.say('hello team')
        self.machine()
        self.assertEqual(self.row(n)['kind'], 'not-actionable')
        self.assertNotIn('--value approve', self.p.gh.issues_[7]['body'])
        self.assertIn('--value drop', self.p.gh.issues_[7]['body'])


if __name__ == '__main__':
    unittest.main()
