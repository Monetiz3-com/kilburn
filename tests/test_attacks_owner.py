"""The owner never meets a command, a hash or an instruction to read
GitHub. A halted team, a halted lander and a stuck card are page items with choices, and the owner's press is acted
on by the machine. Each attack is driven through the real entries (the page, the machine pass) and stays as a test."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_decisions
from reporting import pagerender
from test_owner_messages import assert_plain
from unfit import unfit

from repo_helpers import Project
from sfk import approvals, decisions, mergejob, page
from sfk.common import halt_file, merge_halt_file

NOW = test_decisions.NOW
RAW_TEAM = 'secret-path: git push --force origin main 0123456789abcdef0123'
RAW_LANDER = '#7: tree 89abcdef0123 differs from 0123456789ab: run factory merge-job --clear'


class Halts(unittest.TestCase):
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

    def page(self):
        return page.compute(self.p.root, self.p.cfg(), self.gh, {'failing': [], 'ok': True})

    def halt_team(self):
        halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        halt_file(self.p.root).write_text(json.dumps({'reason': RAW_TEAM, 'role': 'builder'}))

    def halt_lander(self):
        merge_halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        merge_halt_file(self.p.root).write_text(RAW_LANDER + '\n')

    def press(self, name, version):
        approvals.Store(self.store).put(
            {
                'item': approvals.item('halt', name),
                'version': version,
                'value': 'retry',
                'who': 'olive',
                'at': '2030-01-01T08:00:00Z',
                'via': 'page',
            }
        )

    def item(self, name):
        body, data = self.page()
        found = [i for i in data['waiting'] if i['item'] == approvals.item('halt', name)]
        return found[0] if found else None, body, data

    def test_a_halted_team_is_a_page_item_with_a_choice_in_plain_words(self):
        self.halt_team()
        found, body, data = self.item('team')
        self.assertIsNotNone(found, data['waiting'])
        self.assertEqual(found['values'], ['retry'])
        words, _, press = found['sentence'].partition(
            ' There are no buttons here'
        )  # plain words, then the line to copy
        assert_plain(self, [words])
        self.assertIn('approve-local --item halt/team --version %s --value retry' % found['version'], press)
        for raw in ('0123456789ab', 'git push', 'secret-path'):
            self.assertNotIn(raw, body + json.dumps(data))  # the reason stays where an agent wrote it

    def test_a_halted_lander_is_a_page_item_with_a_choice_in_plain_words(self):
        self.halt_lander()
        found, body, data = self.item('lander')
        self.assertIsNotNone(found, data['waiting'])
        self.assertEqual(found['values'], ['retry'])
        words, _, press = found['sentence'].partition(
            ' There are no buttons here'
        )  # plain words, then the line to copy
        assert_plain(self, [words])
        self.assertIn('approve-local --item halt/lander --version %s --value retry' % found['version'], press)
        for raw in ('89abcdef0123', 'merge-job', '#7'):
            self.assertNotIn(raw, body + json.dumps(data))
        self.assertNotIn('merge_job_halted', body)  # it is an item, not a health measure over its limit

    def test_the_html_page_shows_a_halt_as_one_button_that_starts_it_again(self):
        self.halt_team()
        cfg = dict(self.p.cfg(), approve_url='https://pages.example/approve')
        _, data = page.compute(self.p.root, cfg, self.gh, {'failing': [], 'ok': True})
        html = pagerender.render_html(data, cfg)
        self.assertIn('>Start again</button>', html)
        self.assertIn('value="halt/team"', html)

    def test_nothing_halted_nothing_offered(self):
        self.assertEqual([i for i in self.page()[1]['waiting'] if i['item'].startswith('halt/')], [])

    def test_the_owners_press_lifts_the_team_halt_on_the_next_machine_pass(self):
        self.halt_team()
        self.press('team', self.item('team')[0]['version'])
        mergejob.machine_once(self.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertFalse(halt_file(self.p.root).exists())
        self.assertIsNone(self.item('team')[0])

    def test_the_owners_press_lifts_the_lander_halt_even_though_nothing_else_runs_while_it_is_halted(self):
        self.halt_lander()
        self.press('lander', self.item('lander')[0]['version'])
        mergejob.machine_once(self.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertFalse(merge_halt_file(self.p.root).exists())

    def test_a_press_for_an_earlier_halt_does_not_lift_a_later_one(self):
        self.halt_team()
        old = self.item('team')[0]['version']
        halt_file(self.p.root).write_text(json.dumps({'reason': 'another block', 'role': 'reviewer'}))
        self.press('team', old)
        mergejob.machine_once(self.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertTrue(halt_file(self.p.root).exists())

    def test_a_press_by_someone_who_is_not_an_owner_does_nothing(self):
        self.halt_team()
        approvals.Store(self.store).put(
            {
                'item': approvals.item('halt', 'team'),
                'version': self.item('team')[0]['version'],
                'value': 'retry',
                'who': 'a-builder-account',
                'at': '2030-01-01T08:00:00Z',
                'via': 'page',
            }
        )
        mergejob.machine_once(self.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertTrue(halt_file(self.p.root).exists())


class EveryOwnerTextEndToEnd(unittest.TestCase):
    def test_the_stuck_card_roadblock_sends_nobody_to_github(self):
        import test_page

        t = test_page.Page('test_failing_readings_are_roadblocks')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.gh.add_issue(31, 'x', labels=('factory', 'stage/done'), title='Stuck')
        body, data = page.compute(t.root, t.cfg, t.gh, readings={'failing': [], 'ok': True})
        text = body.split('## Roadblocks')[1].split('##')[0] if '## Roadblocks' in body else ''
        self.assertEqual(unfit(text), [], text)
        self.assertIn('Card #31 is held', text)  # the card is there, in words, with no instruction to read it on GitHub
        self.assertNotIn('on GitHub', text)
        self.assertNotIn('last comment', text)

    def test_the_text_scanner_finds_what_an_owner_should_never_meet(self):
        for text in (
            'Run `factory doctor` now',
            'Open the card on GitHub and read its last comment',
            'Version 0123456789ab differs',
            'Add the label stage/human',
            'Set page_issue first',
            'factory merge-job --clear',
        ):
            self.assertTrue(unfit(text), text)
        self.assertEqual(unfit('Press the button on the page (version of 2030-01-01 09:00, 0123456789ab)'), [])
        self.assertEqual(unfit('Set it up again (accounts.runner)'), [])


del decisions


class TheWordsCheckCatchesWhatItMissed(unittest.TestCase):
    """The plain-words check passed "approve the pull request on GitHub" and a raw command line, and the
    page's first line carried a bare hash."""

    def test_a_send_to_github_by_any_of_its_verbs_is_unfit(self):
        for text in (
            'approve the pull request on GitHub',
            'Merge the pull request yourself',
            'go to the pull request and press approve',
            'Look at the last comment',
            'press Approve on the PR',
            'Click Merge on the PR page',
            'merge PR 12',
            'visit the pull request',
            'open https://github.com/o/r/pull/12',
            'approve it in the GitHub app',
            'Approve PR #12 on GitHub',
        ):
            with self.subTest(text=text):
                self.assertIn('a send to GitHub', unfit(text))

    def test_a_raw_command_line_is_unfit(self):
        for text in (
            'run python3 scripts/factory.py status to see',
            'Then ./scripts/run.sh now',
            'bash tools/deploy.sh and wait',
        ):
            with self.subTest(text=text):
                self.assertIn('a raw command line', unfit(text))

    def test_plain_sentences_stay_fit(self):
        for text in (
            'Press the button on the page',
            'Written from the latest version of main (abc1234def56).',
            'The factory carries on, but this needs a look',
        ):
            with self.subTest(text=text):
                self.assertEqual(unfit(text), [])

    def test_the_pages_first_line_is_fit_and_names_no_bare_hash(self):
        p = Project({'page_issue': 90})
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        self.assertEqual(unfit(body.splitlines()[0]), [])
        self.assertTrue(body.startswith('Written from the latest version of main ('))


if __name__ == '__main__':
    unittest.main()
