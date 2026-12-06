"""0.9.2, track T: a stop between the builder's `gh pr create` and the end of the run. On an adopted project the card
must not stay stuck with "opened by someone else": the pull request the factory's own account made after the voided
attempt began is recorded as the factory's, and the next pass goes on with it. On a new project the same stop leaves
one pull request, the card moves to its checks and nothing is created twice."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_runner

from fake import CFG, FakeGitHub
from sfk import agents, github, runner


class Stopped(BaseException):
    """The runner is killed (Ctrl-C, a crash): not an error the pass catches."""


class AStopAfterTheBuilderOpenedItsPullRequest(unittest.TestCase):
    def ticks(self, project):
        gh = FakeGitHub()
        cfg = dict(copy.deepcopy(CFG), project=project, trusted_cards=[1])
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        gh.land_spec(1)
        w, out, root = test_runner.World(gh), [], Path(tempfile.mkdtemp())
        stops = [1]

        def launch(c, role, text, cwd, log):
            done = w.launch(c, role, text, cwd, log)  # the builder opens its pull request ...
            for pr in gh.prs:  # GitHub stamps a pull request when it is made: after the attempt began
                if pr['head']['ref'] == 'task/1' and 'created_at' not in pr:
                    pr['created_at'] = gh.tick()
            if role == 'builder' and stops[0]:
                stops[0] -= 1
                raise Stopped()  # ... and the runner is stopped before it can record it
            return done

        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['src/**']}),
            mock.patch.object(github, 'WAIT', lambda s: None),
        ):
            with self.assertRaises(Stopped):
                runner.tick(gh, cfg, root, launch=launch, gate=test_runner.no_gate)
            for _ in range(3):
                out += runner.tick(gh, cfg, root, launch=launch, gate=test_runner.no_gate)
        return gh, w, out

    def check(self, project):
        gh, w, out = self.ticks(project)
        self.assertNotIn('opened by someone else', ' '.join(out), out)
        self.assertEqual(len([p for p in gh.prs if p['head']['ref'] == 'task/1']), 1)  # one pull request, no second
        self.assertTrue(any('build -> gate' in x for x in out), out)  # the card goes on to its checks
        return w

    def test_a_pull_request_made_before_the_attempt_began_is_not_taken_as_the_runners(self):
        gh = FakeGitHub()
        cfg = dict(copy.deepcopy(CFG), project='existing')
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        old = gh.create_pr('task/1', 'main', 'old', 'x')['number']
        next(p for p in gh.prs if p['number'] == old)['created_at'] = '2020-01-01T00:00:00Z'
        me = cfg['accounts']['runner']
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertFalse(any('factory-opened' in c['body'] for c in gh.comments(1)))
        next(p for p in gh.prs if p['number'] == old)['created_at'] = '2099-01-01T00:00:00Z'  # made after: ours
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(sum('factory-opened %d' % old in c['body'] for c in gh.comments(1)), 1)

    def test_a_new_project_records_nothing_here(self):
        gh = FakeGitHub()
        cfg = dict(copy.deepcopy(CFG), project='new')
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        made = gh.create_pr('task/1', 'main', 'new', 'x')['number']
        next(p for p in gh.prs if p['number'] == made)['created_at'] = '2099-01-01T00:00:00Z'  # made after
        me = cfg['accounts']['runner']
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertFalse(any('factory-opened' in c['body'] for c in gh.comments(1)))

    def test_on_a_new_project_the_card_moves_on_with_the_one_pull_request(self):
        self.check('new')

    def test_on_an_adopted_project_the_card_is_not_stuck_with_opened_by_someone_else(self):
        self.check('existing')

    def card(self, project='existing'):
        gh = FakeGitHub()
        cfg = dict(copy.deepcopy(CFG), project=project)
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        return gh, cfg, cfg['accounts']['runner']

    def make(self, gh, ref='task/1', who=None, at='2099-01-01T00:00:00Z', state='open'):
        number = gh.create_pr(ref, 'main', 't', 'x')['number']
        pr = next(p for p in gh.prs if p['number'] == number)
        pr.update(created_at=at, state=state)
        if who:
            pr['user'] = {'login': who}
        return number

    def opened(self, gh):
        return [c['body'] for c in gh.comments(1) if 'factory-opened' in c['body']]

    def test_a_strangers_pull_request_made_after_the_attempt_began_is_not_recorded(self):
        gh, cfg, me = self.card()
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        self.make(gh, who='somebody-else')
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(self.opened(gh), [])

    def test_with_two_dead_runs_the_newest_started_line_is_the_one_that_counts(self):
        gh, cfg, me = self.card()
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        old = self.make(gh, at=gh.tick())  # made during the first run
        gh.say(1, me, 'Factory attempt: fails -1 (void: died)')
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')  # the second run began after it
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(self.opened(gh), [], old)

    def test_a_pull_request_already_recorded_is_not_recorded_again(self):
        gh, cfg, me = self.card()
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        self.make(gh)
        for _ in range(2):
            runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(len(self.opened(gh)), 1)

    def test_a_pull_request_with_no_time_is_not_taken(self):
        gh, cfg, me = self.card()
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        self.make(gh)
        real = gh.prs_for_branch
        with mock.patch.object(gh, 'prs_for_branch', lambda b: [dict(p, created_at=None) for p in real(b)]):
            runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(self.opened(gh), [])

    def test_a_closed_or_merged_pull_request_is_not_recorded(self):
        gh, cfg, me = self.card()
        gh.say(1, me, 'Factory attempt: fails +1 (builder, started)')
        self.make(gh, state='closed')
        runner.reconnect(gh, cfg, 1, gh.comments(1), 'fails', me)
        self.assertEqual(self.opened(gh), [])


if __name__ == '__main__':
    unittest.main()
