"""After a drop, the cards that depended on it are an owner item that names the work in words and offers the two
choices that exist: drop them too, or restore the dropped card. Through the runner, the page and the owner's choice."""

import unittest
from unittest import mock

import test_runner
from test_runner import CARD, no_gate

from sfk import decisions, flow, runner


class AfterADrop(unittest.TestCase):
    def setUp(self):
        rt = test_runner.RunnerTest()  # its fixtures and helpers; its own tests are not run here
        rt.setUp()
        self.addCleanup(rt.doCleanups)
        self.rt, self.gh, self.cfg, self.root = rt, rt.gh, rt.cfg, rt.root
        self.deps = {'2': {'depends': ['1']}}
        reader = mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: self.deps.get(tid))
        reader.start()
        self.addCleanup(reader.stop)

    def dropped_world(self):
        w, _ = self.rt.parked_builder()
        self.gh.add_issue(2, CARD, labels=('factory', 'stage/build'))
        self.gh.land_spec(2)
        runner.release(self.gh, self.cfg, 1, choice='drop', manifest=runner.manifest_reader(None, None))
        return w

    def state(self, n):
        return flow.read_state(self.gh.comments(n), self.gh.login())[1]

    def test_a_card_that_waited_on_the_dropped_one_is_an_owner_item_with_two_choices(self):
        w = self.dropped_world()
        before = list(w.ran)
        runner.tick(self.gh, self.cfg, self.root, card=2, launch=w.launch, gate=no_gate)
        self.assertEqual(w.ran, before)  # nothing runs, no attempt
        self.assertEqual(self.gh.stage(2), ['stage/human'])
        said = self.rt.said('needs a person', 2)[0]
        self.assertIn('#1', said)
        self.assertIn('dropped', said)
        self.assertIn('Drop it too', said)
        self.assertIn('Restore #1', said)
        st = self.state(2)
        self.assertEqual(flow.allowed_choices(st), ['drop', 'restore'])
        self.assertEqual(st.get('fails', 0), 0)

    def test_dropping_it_too_closes_the_card(self):
        w = self.dropped_world()
        runner.tick(self.gh, self.cfg, self.root, card=2, launch=w.launch, gate=no_gate)
        runner.release(self.gh, self.cfg, 2, choice='drop')
        self.assertEqual(self.gh.issues_[2]['state'], 'closed')
        self.assertIn('dropped', [lb['name'] for lb in self.gh.issues_[2]['labels']])

    def test_restoring_the_dropped_card_brings_it_back_and_the_waiting_card_goes_on(self):
        w = self.dropped_world()
        runner.tick(self.gh, self.cfg, self.root, card=2, launch=w.launch, gate=no_gate)
        runner.release(self.gh, self.cfg, 2, choice='restore', manifest=runner.manifest_reader(None, None))
        self.assertEqual(self.gh.issues_[1].get('state', 'open'), 'open')
        self.assertNotIn('dropped', [lb['name'] for lb in self.gh.issues_[1]['labels']])
        self.assertEqual(self.gh.stage(1), ['stage/human'])  # it comes back to the choice it had
        self.assertEqual(self.gh.stage(2), ['stage/build'])  # the card that waited is back where it was
        self.assertNotIn('dropped', self.state(1))

    def test_the_machine_writes_the_choice_for_a_waiting_card(self):
        self.assertIn('restore', decisions.CHOICES)


if __name__ == '__main__':
    unittest.main()
