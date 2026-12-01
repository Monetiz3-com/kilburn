"""T19: the owner's choices on a parked card travel from the page's record to the card through the machine pass and
the runner's tick, on the in-memory GitHub: nothing is applied by hand, and nothing needs a terminal command."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_runner

from repo_helpers import Project
from sfk import approvals, decisions, flow, mergejob, page, runner

NOW = {'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_SCAN_NO_LOCAL': '1', mergejob.WRAPPER_ENV: '["env"]'}


class Choices(unittest.TestCase):
    # the runner test's own machinery, without its tests
    person_merges_specs = test_runner.RunnerTest.person_merges_specs
    ticks = test_runner.RunnerTest.ticks
    failing = test_runner.RunnerTest.failing

    def setUp(self):
        test_runner.RunnerTest.setUp(self)
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.p = Project(
            rules={
                'owners': ['olive'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(Path(tempfile.mkdtemp()) / 'applied'),
                'page_issue': 1,
            }
        )
        self.machine = self.p.gh
        self.machine.add_issue(90, 'page', labels=('factory-page',), title='Page')
        self.gh = copy.copy(self.machine)  # the runner's view of the same GitHub
        self.gh.me = 'runner-person'
        self.cfg = copy.deepcopy(self.p.cfg())
        env = mock.patch.dict(os.environ, NOW)
        env.start()
        self.addCleanup(env.stop)  # the clock, the scan and the grade wrapper are put back: no later test sees them

    def parked(self):
        self.gh.add_issue(1, test_runner.CARD)
        self.gh.land_spec(1)
        w = test_runner.World(self.gh)
        w.behave['builder'] = self.failing(w, spec=False)
        self.ticks(w, 30)
        for pr in self.gh.prs:  # the failed attempts are closed; the machine grades nothing here
            pr['state'] = 'closed'
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        return w

    def offered(self):
        _, data = page.compute(self.p.root, self.p.cfg(), self.machine, {'failing': [], 'ok': True})
        return {i['item']: i for i in data['waiting']}, data

    def press(self, value, who='olive', version=None):
        item = approvals.item('card', 1)
        version = version or self.offered()[0][item]['version']
        approvals.Store(self.store).put(
            {'item': item, 'version': version, 'value': value, 'who': who, 'at': '2030-01-01T08:00:00Z', 'via': 'page'}
        )

    def machine_pass(self):
        return mergejob.machine_once(self.machine, self.p.cfg(), self.p.root, out=lambda *_: None)

    def runner_pass(self, w):
        return runner.tick(
            self.gh,
            dict(self.cfg, approval_applied=str(Path(self.root).parent / 'runner-applied')),
            self.root,
            launch=w.launch,
            gate=test_runner.no_gate,
        )

    def chosen(self):
        return [c['body'] for c in self.gh.comments(1) if 'factory-choice' in c['body']]

    def test_the_page_offers_the_choices_of_a_parked_card_with_a_version_of_its_park(self):
        self.parked()
        item = self.offered()[0][approvals.item('card', 1)]
        self.assertEqual(item['values'], ['drop', 'simpler', 'more'])
        self.assertTrue(item['version'].startswith('state:'))

    def test_more_is_applied_by_the_next_machine_pass_then_the_runner_and_not_before(self):
        w = self.parked()
        self.press('more')
        before = list(w.ran)
        self.runner_pass(w)
        self.assertEqual(w.ran, before)  # the record alone does nothing
        self.assertEqual(self.chosen(), [])
        self.machine_pass()
        self.assertEqual(len(self.chosen()), 1)
        self.assertEqual(self.gh.stage(1), ['stage/human'])  # the machine only writes the choice to the card
        self.runner_pass(w)
        self.assertNotEqual(self.gh.stage(1), ['stage/human'])
        _, state = flow.read_state(self.gh.comments(1), self.gh.login())
        self.assertTrue(state['more_used'])
        self.assertEqual(state['releases'][-1]['choice'], 'more')

    def test_applying_twice_changes_nothing_the_second_time(self):
        w = self.parked()
        self.press('more')
        self.machine_pass()
        self.runner_pass(w)
        _, once = flow.read_state(self.gh.comments(1), self.gh.login())
        self.machine_pass()
        self.runner_pass(w)
        self.assertEqual(len(self.chosen()), 1)
        _, twice = flow.read_state(self.gh.comments(1), self.gh.login())
        self.assertEqual(len(twice['releases']), len(once['releases']))

    def test_a_crash_between_the_comment_and_the_ledger_writes_the_comment_once(self):
        self.parked()
        self.press('drop')
        real = approvals.Applied.mark
        with mock.patch.object(approvals.Applied, 'mark', side_effect=OSError('disk gone')):
            result = self.machine_pass()
        self.assertTrue(any('decisions' in e for e in result.errors))
        self.assertEqual(len(self.chosen()), 1)
        with mock.patch.object(approvals.Applied, 'mark', real):
            self.machine_pass()
            self.machine_pass()
        self.assertEqual(len(self.chosen()), 1)

    def test_drop_closes_the_card_through_the_runner(self):
        w = self.parked()
        self.press('drop')
        self.machine_pass()
        self.runner_pass(w)
        self.assertEqual(self.gh.issues_[1]['state'], 'closed')

    def test_a_record_for_a_park_the_card_has_left_is_refused_and_the_page_says_why(self):
        w = self.parked()
        self.press('drop')
        runner.release(self.gh, self.cfg, 1, choice='more')  # the card runs again and parks again, changed
        self.ticks(w, 30)
        for pr in self.gh.prs:
            pr['state'] = 'closed'
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.machine_pass()
        self.assertEqual(self.chosen(), [])
        self.assertTrue(any('the change moved on after you pressed' in n for n in self.offered()[1]['notes']))
        self.runner_pass(w)
        self.assertEqual(self.gh.issues_[1].get('state', 'open'), 'open')

    def test_a_record_by_someone_who_is_not_an_owner_is_refused_with_its_reason(self):
        self.parked()
        self.press('drop', who='mallory')
        self.machine_pass()
        self.assertEqual(self.chosen(), [])
        self.assertTrue(any('could not be believed as yours' in n for n in self.offered()[1]['notes']))

    def test_a_choice_comment_by_anyone_but_the_machine_is_not_acted_on(self):
        w = self.parked()
        version = self.offered()[0][approvals.item('card', 1)]['version']
        self.gh.say(1, 'some-person', 'Factory: chose\n\n<!-- factory-choice drop %s -->' % version[len('state:') :])
        self.runner_pass(w)
        self.assertEqual(self.gh.issues_[1].get('state', 'open'), 'open')

    def test_a_choice_the_runner_cannot_honour_is_said_once_on_the_card(self):
        w = self.parked()
        self.press('more')
        self.machine_pass()
        with mock.patch.object(runner, 'release', side_effect=runner.FactoryError('no longer allowed')):
            first = self.runner_pass(w)
            self.runner_pass(w)
        self.assertIn('was refused', first[0])
        refusals = [c for c in self.gh.comments(1) if 'factory-refused' in c['body']]
        self.assertEqual(len(refusals), 1)
        self.assertIn('no longer allowed', refusals[0]['body'])

    def test_a_relative_store_is_read_from_the_project_by_every_reader_whatever_the_folder_the_machine_started_in(self):
        from sfk import release

        rel = dict(self.p.cfg(), approval_store='records', approval_applied='')
        approvals.Store(Path(self.p.root) / 'records').put(
            {
                'item': approvals.item('card', 1),
                'version': 'state:abc',
                'value': 'drop',
                'who': 'olive',
                'at': '2030-01-01T08:00:00Z',
                'via': 'page',
            }
        )
        elsewhere = tempfile.mkdtemp()
        here = os.getcwd()
        os.chdir(elsewhere)
        self.addCleanup(os.chdir, here)
        want = Path(self.p.root) / 'records'
        self.assertEqual(approvals.open_store(rel, self.p.root)[0].dir, want)
        self.assertEqual(len(approvals.open_store(rel, self.p.root)[0].files()), 1)
        self.assertIsNotNone(release.owner_records(self.machine, rel, self.p.root)[1])
        self.assertEqual(
            release.owner_records(self.machine, rel, self.p.root)[1].dir.parent, Path(self.p.root) / '.factory'
        )
        self.assertEqual(
            mergejob.owner_records(rel, self.p.root, 'x', 'v')[2].dir.parent, Path(self.p.root) / '.factory'
        )

    def test_with_no_store_set_nothing_is_read_or_written(self):
        self.parked()
        cfg = dict(self.p.cfg(), approval_store='')
        self.assertEqual(decisions.apply(self.machine, cfg, self.p.root), [])


if __name__ == '__main__':
    unittest.main()
