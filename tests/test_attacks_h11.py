"""The factory reports its own failures. The machine opens one urgent card when main is red on its second
run and when a release rolls back, never a second for the same failure; only a card the machine opened takes the urgent
short path."""

import os
import unittest
from unittest import mock

import test_release
import test_short_manifest
import test_unplanned

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk import flow, mergejob, selfreport


class MainRed(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.p = Project({'test_cmd': 'exit 1'}, files=FEATURE)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def cards(self):
        return [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]

    def pass_(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def test_a_main_that_is_red_once_opens_nothing_and_red_twice_opens_exactly_one_urgent_card(self):
        self.pass_()  # the first failure: a flaky test is told apart from a broken main
        self.assertEqual(self.cards(), [])
        self.pass_()  # the second
        (card,) = self.cards()
        self.assertEqual(card['user']['login'], 'bot-merge')  # the machine's own account wrote it
        self.assertIn('Fixes: main', card['body'])
        self.assertIn('Main fails its own tests', card['body'])
        self.assertIn('Paths it may change:', card['body'])
        for _ in range(3):
            self.pass_()
        self.assertEqual(len(self.cards()), 1)  # never a second card for the same failure

    def test_the_card_is_urgent_with_no_sorter_and_with_no_label(self):
        self.pass_()
        self.pass_()
        (card,) = self.cards()
        from sfk import flow as f

        facts = f.facts(self.p.gh, self.p.cfg(), card, 'runner-person')
        self.assertEqual((facts['machine_opened'], facts['kind']), (True, ''))  # not yet recorded by the runner
        d = f.decide(facts, self.p.cfg())
        self.assertEqual((d['kind'], d['stage']), ('urgent', 'intake'))


class Rollback(unittest.TestCase):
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

    def test_a_release_that_rolls_back_opens_exactly_one_urgent_card_naming_the_version(self):
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger=self.gh.login())  # the account that runs the release
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second, 0), 'rolled back')
        (card,) = [i for i in self.gh.issues_.values() if selfreport.MARKER in i['body']]
        self.assertIn(second[:12], card['body'])
        self.assertIn('rolled back', card['body'])
        self.assertNotIn('Fixes: main', card['body'])
        self.assertEqual(self.promote(second, 1), 'rolled back')  # the same version rolled back again
        self.assertEqual(len([i for i in self.gh.issues_.values() if selfreport.MARKER in i['body']]), 1)


class UrgentIsTheMachines(unittest.TestCase):
    _U = test_unplanned.Unplanned
    setUp, world, sorter, tick, state, manifest = _U.setUp, _U.world, _U.sorter, _U.tick, _U.state, _U.manifest
    ticks, person_merges_specs = _U.ticks, _U.person_merges_specs

    def test_a_hand_opened_card_the_sorter_calls_urgent_is_sorted_as_a_defect(self):
        self.gh.add_issue(1, test_unplanned.CARD)
        w = self.world(sorter=self.sorter('urgent'))
        self.tick(w, 3)
        self.assertEqual(self.state()['kind'], 'defect')

    def test_a_hand_opened_card_labelled_urgent_has_no_kind(self):
        self.gh.add_issue(1, test_unplanned.CARD, labels=('factory', 'kind/urgent'))
        facts = flow.facts(self.gh, self.cfg, self.gh.issue(1), 'runner-person')
        self.assertEqual(facts['kind'], '')

    def merge_job_case(self, machine):
        t = test_short_manifest.MergeJob(
            'test_an_urgent_manifest_alone_lands_with_no_review_and_the_machine_gives_githubs_one_approval'
        )
        t.setUp()
        self.addCleanup(t.doCleanups)
        # kind recorded urgent by the runner's own state; the machine's own card is written by its account
        t.card(machine=machine)
        t.spec()
        return t.p.run()[0][0]

    def test_the_merge_job_gives_a_hand_opened_urgent_card_no_short_path(self):
        self.assertNotIn('merged', self.merge_job_case(machine=False))

    def test_the_merge_job_gives_the_machines_own_urgent_card_the_short_path(self):
        self.assertIn('merged: Task: 5.s', self.merge_job_case(machine=True))


if __name__ == '__main__':
    unittest.main()
