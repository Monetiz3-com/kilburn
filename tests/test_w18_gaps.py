"""The lines of the documents' claims that no test reached."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import factory
from test_mergejob import manifest
from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from repo_helpers import Project
from sfk import agents, common, flow, runner


class BuildStageOneFamilyRefusal(unittest.TestCase):
    """59b: a card with no risk label whose changed files make the merge job ask for two looks reaches the refusal
    at the build stage (the early refusal in `decide` only catches a card that carries a risk label)."""

    def test_the_build_stage_refuses_in_the_same_words_when_the_merge_job_asks_for_two_looks(self):
        gh, cfg = FakeGitHub(), copy.deepcopy(CFG)
        cfg['merge_mode'] = 'job'  # the merge job's own report is read
        cfg['accounts'].update(reviewer2='', merger='bot-merge')
        cfg['models']['secondary']['family'] = cfg['models']['primary']['family']  # one family
        gh.add_issue(1, 'x', labels=('factory', 'stage/review'))  # no risk label
        gh.land_spec(1)
        pr = gh.open_pr(1, head='b' * 40)
        gh.set_checks('b' * 40)
        gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        gh.post_status('b' * 40, 'factory/grader', 'success', 'graded', creator=cfg['accounts']['merger'])
        gh.post_status(
            'b' * 40,
            'factory/review',
            'pending',
            'need=two waiting for a second look',
            creator=cfg['accounts']['merger'],
        )
        d = flow.decide(flow.facts(gh, cfg, gh.issue(1), gh.me), cfg)
        self.assertEqual(d['stage'], 'human', d)
        self.assertEqual(d['note'], flow.ONE_ACCOUNT_REFUSED)
        cfg['models']['secondary']['family'] = 'other'  # two families: no refusal
        d = flow.decide(flow.facts(gh, cfg, gh.issue(1), gh.me), cfg)
        self.assertNotEqual(d['note'], flow.ONE_ACCOUNT_REFUSED)


class AMisspeltLanderLandsNothingAndProtectsNothing(unittest.TestCase):
    """59a: `lander` names who lands work. A misspelling on main stops the machine pass before anything is merged, and
    in the settings it stops `factory protect` before any call to GitHub, instead of reading as one of the two."""

    def test_the_machine_pass_merges_nothing_when_main_holds_a_misspelt_lander(self):
        for value in ('Factory', 'fatory', ''):
            p = Project(files=manifest('T1', ['src/**'], 'true'))
            pr = p.pr('T1', {'src/x': '1'})
            base = json.loads((p.root / '.factory/config.json').read_text())
            p.main_commit('lander', {'.factory/config.json': dict(base, lander=value)})
            with self.assertRaises(common.FactoryError, msg=value) as e:
                p.run()
            self.assertIn('lander', str(e.exception))
            self.assertEqual(p.gh.pr(pr['number'])['state'], 'open', value)  # nothing landed
        p = Project(files=manifest('T1', ['src/**'], 'true'))  # the control: a valid lander lands it
        p.pr('T1', {'src/x': '1'})
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_protect_makes_no_call_to_github_when_the_lander_is_misspelt(self):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps({'repo': 'acme/widgets', 'lander': 'Factory'}))
        err = io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
            mock.patch('sfk.github.run', side_effect=AssertionError('GitHub was called')),
            contextlib.redirect_stderr(err),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(factory.main(['protect', '--apply']), 1)
        self.assertIn('lander', err.getvalue())


class ACardAPersonOpenedWaitsForALiveCardOnTheSamePaths(unittest.TestCase):
    """59e: at its build start a card is compared with the other live cards' manifests, not only the queue's cards."""

    def setUp(self):
        self.gh, self.cfg, self.root = FakeGitHub(), copy.deepcopy(CFG), Path(tempfile.mkdtemp())
        self.paths = {'1': ['src/a/**'], '2': ['src/a/b/**']}
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': self.paths[tid]}),
        ):
            p.start()
            self.addCleanup(p.stop)
        for n in (1, 2):  # both opened by a person: no queue compared them
            self.gh.add_issue(n, CARD, labels=('factory', 'stage/build'))
            self.gh.land_spec(n)
        self.gh.open_pr(1, head='a' * 40)  # card 1 has begun: its build pull request is open
        self.w = World(self.gh)

    def tick2(self):
        return runner.tick(self.gh, self.cfg, self.root, card=2, launch=self.w.launch, gate=no_gate)

    def test_the_card_waits_naming_the_other_and_builds_once_the_other_is_gone(self):
        lines = self.tick2()
        self.assertEqual(self.w.ran, [])  # no builder starts beside a card on paths that overlap
        self.assertIn('#2 build waits on #1 (its paths overlap at src/a/b/**)', lines[0])
        self.paths['2'] = ['src/c/**']  # a card on other paths is not held
        self.tick2()
        self.assertEqual(self.w.ran, ['builder'])

    def test_a_card_waiting_for_the_owner_with_its_pull_request_open_still_holds_the_paths(self):
        runner.set_stage(self.gh, self.gh.issue(1), 'human')  # its build waits for the owner to approve and merge
        lines = self.tick2()
        self.assertEqual(self.w.ran, [])  # the second is not built beside it on the same files
        self.assertIn('#2 build waits on #1', lines[0])
        self.gh.prs.clear()  # card 1 parked with no pull request: nothing of it is live
        self.tick2()
        self.assertEqual(self.w.ran, ['builder'])

    def test_the_hold_ends_by_itself_when_the_other_card_closes(self):
        self.tick2()
        self.assertEqual(self.w.ran, [])
        self.gh.close_issue(1)  # it landed or was closed: no longer live
        self.tick2()
        self.assertEqual(self.w.ran, ['builder'])

    def test_two_cards_that_have_not_begun_never_hold_on_each_other(self):
        self.gh.prs.clear()  # neither has a pull request: the lower number goes first
        first = runner.tick(self.gh, self.cfg, self.root, card=1, launch=self.w.launch, gate=no_gate)
        self.assertNotIn('waits on', first[0])
        self.assertIn('waits on #1', self.tick2()[0])

    def test_a_strangers_pull_request_does_not_make_two_cards_hold_on_each_other(self):
        # a project being adopted: only a pull request the runner recorded is the card's
        self.cfg.update(project='existing', trusted_cards=[1, 2])
        self.gh.prs.clear()
        self.gh.open_pr(2, author='a-stranger')  # task/2 was opened by a person, never recorded by the factory
        first = runner.tick(self.gh, self.cfg, self.root, card=1, launch=self.w.launch, gate=no_gate)
        self.assertNotIn('waits on', first[0])  # card 1 has not been made to wait on a card that has not begun
        self.assertIn('waits on #1', self.tick2()[0])  # the lower number still goes first


if __name__ == '__main__':
    unittest.main()
