"""Closing an inbox item only with something the machine can read back, and reading it again at every pass."""

import os
import tempfile
import unittest
import unittest.mock
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from inbox import close

from helpers import shown_on_page
from repo_helpers import Project
from sfk import approvals, plan

PRD = tp.PRD
RETIRED = tp.PRD.replace('- R-1: a user', '- R-1 (retired): a user')
HASH = 'abc123abc123'


def project(**rules):
    p = Project(dict({'label': 'factory'}, **rules), files={plan.PRD: PRD})
    p.gh.add_issue(31, 'an idea\n', labels=('factory-inbox',), title='Inbox item')
    return p


def row(n=31, state='open', pointer=''):
    return {'n': n, 'state': state, 'pointer': pointer, 'proposal': {'hash': HASH}}


def marks(p, n=31):
    return [c['body'] for c in p.gh.comments(n) if 'factory-inbox-closed' in c['body']]


class AnItemClosesOnlyWithSomethingTrue(unittest.TestCase):
    def test_a_requirement_of_the_plan_on_main_closes_it_and_the_closing_line_says_how(self):
        p = project()
        done, line = close.close(p.gh, p.cfg(), p.root, row(), 'requirement:R-1')
        self.assertTrue(done, line)
        self.assertEqual(p.gh.issues_[31]['state'], 'closed')
        self.assertEqual(marks(p), ['%s\n\n<!-- factory-inbox-closed requirement:R-1 -->' % line])
        self.assertIn('It became requirement R-1 in your plan', line)

    def test_a_requirement_the_plan_does_not_hold_leaves_the_item_open_and_says_why_in_words(self):
        p = project()
        for pointer in ('requirement:R-9', 'requirement:', '', 'nonsense', 'card:77', 'answer:5'):
            done, why = close.close(p.gh, p.cfg(), p.root, row(), pointer)
            self.assertFalse(done, pointer)
            self.assertIn('I did not close this item', why)
        self.assertEqual(p.gh.issues_[31].get('state', 'open'), 'open')
        self.assertEqual(marks(p), [])

    def test_a_retired_requirement_does_not_close_it(self):
        p = project()
        p.main_commit('retire R-1', {plan.PRD: RETIRED})
        done, _ = close.close(p.gh, p.cfg(), p.root, row(), 'requirement:R-1')
        self.assertFalse(done)

    def test_an_answer_counts_only_when_the_machine_wrote_it_on_that_item(self):
        p = project()
        p.gh.say(31, 'some-agent', 'the answer is 42')  # an agent's account is not the machine's
        p.gh.comment(31, 'the answer is 41')
        by = {c['user']['login']: c['id'] for c in p.gh.comments(31)}
        self.assertFalse(close.close(p.gh, p.cfg(), p.root, row(), 'answer:%s' % by['some-agent'])[0])
        self.assertTrue(close.close(p.gh, p.cfg(), p.root, row(), 'answer:%s' % by[p.gh.login()])[0])

    def test_the_owners_drop_record_for_that_exact_item_and_proposal_counts_and_no_other_does(self):
        store = Path(tempfile.mkdtemp()) / 'records'
        p = project(owners=['olive'], approval_source='records', approval_store=str(store))
        cfg = p.cfg()
        self.assertFalse(close.close(p.gh, cfg, p.root, row(), 'dropped:%s' % HASH)[0])  # no record yet
        with unittest.mock.patch.dict(os.environ, {'FACTORY_AGENT': ''}):
            shown_on_page(p.root, 'inbox/31/%s' % HASH, HASH, ('drop',))
            approvals.write_local(cfg, p.root, 'inbox/31/%s' % HASH, HASH, 'drop', 'olive')
        self.assertTrue(close.close(p.gh, cfg, p.root, row(), 'dropped:%s' % HASH)[0])
        _, ledger = approvals.open_store(cfg, p.root)
        for rec in approvals.records_of(approvals.open_store(cfg, p.root)[0], cfg, 'inbox/31/%s' % HASH):
            ledger.mark(rec)  # the machine has acted on the record: it is history, and the item stays dropped
        self.assertEqual(close.reread(p.gh, cfg, p.root, [row(state='closed', pointer='dropped:%s' % HASH)]), [])
        self.assertFalse(close.close(p.gh, cfg, p.root, row(n=32), 'dropped:%s' % HASH)[0])  # another item's name

    def test_a_card_counts_when_the_queue_opened_it(self):
        p = project()
        p.gh.add_issue(12, '## Goal\nx\n\nWave task: wave-1/T1\n', labels=('factory',), title='Card')
        self.assertTrue(close.close(p.gh, p.cfg(), p.root, row(), 'card:12')[0])


class EveryPassReadsTheClosedItemsAgain(unittest.TestCase):
    def closed(self, p, pointer='requirement:R-1'):
        done, line = close.close(p.gh, p.cfg(), p.root, row(), pointer)
        self.assertTrue(done, line)
        return row(state='closed', pointer=pointer)

    def test_an_item_closed_with_a_requirement_stays_closed_while_it_is_in_the_plan(self):
        p = project()
        said = []
        self.assertEqual(close.reread(p.gh, p.cfg(), p.root, [self.closed(p)], said.append), [])
        self.assertEqual((p.gh.issues_[31]['state'], said), ('closed', []))

    def test_it_is_opened_again_with_a_note_the_pass_after_the_requirement_is_retired(self):
        p = project()
        item = self.closed(p)
        p.main_commit('retire R-1', {plan.PRD: RETIRED})
        said = []
        self.assertEqual(close.reread(p.gh, p.cfg(), p.root, [item], said.append), [31])
        self.assertEqual(p.gh.issues_[31]['state'], 'open')
        note = p.gh.comments(31)[-1]['body']
        self.assertIn('I opened this again: The requirement it became (R-1) is no longer in your plan', note)
        self.assertEqual(said, [note])

    def test_an_item_whose_card_is_gone_or_whose_answer_is_gone_is_opened_again_too(self):
        p = project()
        p.gh.add_issue(12, 'x\n\nWave task: wave-1/T1\n', labels=('factory',))
        item = self.closed(p, 'card:12')
        del p.gh.issues_[12]
        self.assertEqual(close.reread(p.gh, p.cfg(), p.root, [item], lambda *_: None), [31])

    def test_an_open_item_and_a_closed_one_with_no_pointer_are_left_alone(self):
        p = project()
        self.assertEqual(close.reread(p.gh, p.cfg(), p.root, [row(), row(state='closed')], lambda *_: None), [])


if __name__ == '__main__':
    unittest.main()
