"""factory machine --loop: a pass, a wait, a pass again; and an exit that says idle when there is nothing to do."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk import machine
from sfk.common import FactoryError
from sfk.runner import Lock


class Loop(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project, manifest

        self.count = Path(tempfile.mkdtemp()) / 'count'
        self.p = Project(
            {'test_cmd': 'echo x >> %s' % self.count, 'page_issue': 7},
            files=dict(FEATURE, **manifest('T2', ['src/**'], 'test -f src/feature2.txt')),
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.clock = [0.0]
        self.waits = []
        self.hooks = {}
        self.out = []

    def sleep(self, seconds):
        if len(self.waits) >= 200:  # a loop that never goes idle fails here, with a message, and does not hang
            raise AssertionError('the machine loop: more than 200 passes and it has not stopped')
        self.waits.append(seconds)
        self.clock[0] += seconds
        hook = self.hooks.get(len(self.waits))
        if hook:
            hook()

    def seen(self, n, minutes_ago):
        """Card `n` last had activity this many minutes ago (GitHub's own `updated_at`)."""
        from datetime import timedelta

        from sfk.common import fmt, now

        self.p.gh.issues_[n]['updated_at'] = fmt(now() - timedelta(minutes=minutes_ago))

    def new_change(self):
        (self.p.root / '.factory' / 'page.json').unlink(missing_ok=True)  # the page file is not part of the change
        for own in ('runner-id', 'runner-id.lock'):
            (self.p.root / '.factory' / own).unlink(missing_ok=True)  # nor is this clone's own id
        self.p.pr('T2', {'src/feature2.txt': 'two\n'})

    def gates(self):
        for pr in self.p.gh.open_prs():  # the runner's tick has put its gates on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')

    def run_(self, idle=3, interval=60):
        cfg = dict(self.p.cfg(), machine_interval_seconds=interval, machine_idle_minutes=idle)
        real = machine.mergejob.machine_once

        def once(*a, **k):
            self.gates()
            return real(*a, **k)

        with mock.patch.object(machine.mergejob, 'machine_once', once):
            return machine.loop(
                self.p.gh, cfg, self.p.root, sleep=self.sleep, clock=lambda: self.clock[0], out=self.out.append
            )

    def test_with_no_work_for_the_set_time_it_exits_idle(self):
        self.assertEqual(self.run_(idle=3), 'idle')
        self.assertEqual(self.waits, [60, 60, 60])  # passes at 0, 60, 120 and 180 seconds: three quiet minutes
        self.assertTrue(any('idle' in x for x in self.out), self.out)

    def test_an_open_card_keeps_it_running_past_the_quiet_time_and_it_exits_once_none_is_open(self):
        """A build or a review that takes longer than the quiet time is work in progress, not an idle machine."""
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 5)
        self.hooks = {12: lambda: self.p.gh.close_issue(1)}  # the card is done, twelve passes in
        self.assertEqual(self.run_(idle=2), 'idle')
        self.assertGreaterEqual(len(self.waits), 12)  # well past the two quiet minutes (two passes)

    def test_every_stage_but_the_owners_and_done_is_work_in_progress(self):
        """The rule, stage by stage: a card being built, specified, taken in, gated or reviewed keeps the machine on."""
        from sfk import flow

        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 5)
        for stage, work in (
            ('intake', True),
            ('spec', True),
            ('build', True),
            ('gate', True),
            ('review', True),
            ('human', False),
            ('done', False),
        ):
            with self.subTest(stage), mock.patch.object(flow, 'decide', return_value={'stage': stage, 'run': None}):
                self.assertEqual(machine.open_work(self.p.gh, self.p.cfg()), work)

    def test_a_card_with_its_pull_request_at_the_gate_is_work_in_progress(self):
        from test_flow import CARD

        self.p.gh.add_issue(1, CARD, labels=('factory', 'stage/review'))
        self.p.gh.land_spec(1)
        self.p.gh.open_pr(1)  # no checks yet: the gate
        self.seen(1, 5)
        self.assertTrue(machine.open_work(self.p.gh, self.p.cfg()))

    def test_a_card_that_waits_only_for_the_owner_is_not_work(self):
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build', 'needs-human'))
        from unittest import mock as m

        from sfk import flow

        with m.patch.object(flow, 'decide', return_value={'stage': 'human', 'run': None, 'note': 'a question'}):
            self.assertFalse(machine.open_work(self.p.gh, self.p.cfg()))

    def test_a_card_with_activity_inside_the_limit_is_a_live_build_and_keeps_the_machine_up(self):
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 119)  # twice the longest agent run is 120 minutes: a build is never silent that long
        self.assertTrue(machine.open_work(self.p.gh, self.p.cfg()))

    def test_a_card_with_no_activity_past_the_limit_is_left_and_the_exit_line_names_it(self):
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 121)  # the runner is dead or stopped
        self.assertFalse(machine.open_work(self.p.gh, self.p.cfg()))
        self.assertEqual(self.run_(idle=2), 'idle')
        self.assertTrue(
            any('cards left without activity for 120 minutes: #1' in x for x in self.out), self.out
        )  # the owner sees why it stopped

    def test_the_limit_follows_the_settings_it_is_made_of(self):
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 200)
        cfg = dict(self.p.cfg(), agent_timeout_minutes=120)  # twice 120 is 240: still a live build at 200
        self.assertTrue(machine.open_work(self.p.gh, cfg))
        self.assertEqual(machine.silent_limit(dict(cfg, gate_deadline_minutes=180)), 360)

    def test_a_named_wait_the_factory_times_keeps_its_card_until_the_wait_ends_and_the_limit_after(self):
        from datetime import timedelta

        from sfk import flow
        from sfk.common import fmt, now

        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        self.seen(1, 300)  # silent five hours: by design, it is waiting out a usage limit
        for ends, work in (
            (timedelta(minutes=30), True),
            (-timedelta(minutes=90), True),
            (-timedelta(minutes=130), False),
        ):
            with self.subTest(ends=ends):
                real = flow.facts(self.p.gh, self.p.cfg(), self.p.gh.issue(1), self.p.gh.me)
                held = dict(real, state=dict(real['state'], wait_until=fmt(now() + ends), wait_why='usage limit'))
                with mock.patch.object(flow, 'facts', return_value=held):
                    self.assertEqual(machine.open_work(self.p.gh, self.p.cfg()), work)

    def test_a_time_that_cannot_be_read_keeps_the_card_at_work(self):
        self.p.gh.add_issue(1, 'a card', labels=('factory', 'stage/build'))
        for bad in ('yesterday', None, 5):
            with self.subTest(bad):
                self.p.gh.issues_[1]['updated_at'] = bad
                self.assertTrue(machine.open_work(self.p.gh, self.p.cfg()))

    def test_a_read_of_the_cards_that_fails_is_not_an_empty_project(self):
        with mock.patch.object(self.p.gh, 'issues', side_effect=FactoryError('GitHub is down')):
            self.assertTrue(machine.open_work(self.p.gh, self.p.cfg()))

    def test_work_waiting_keeps_it_running_and_new_work_restarts_the_count(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.assertEqual(self.run_(idle=2), 'idle')
        first = len(self.waits)
        self.assertIn('T1', self.p.landed())
        self.waits.clear()
        self.clock[0] = 0.0
        self.hooks = {1: self.new_change}  # a new change arrives while it waits
        self.assertEqual(self.run_(idle=2), 'idle')
        self.assertIn('T2', self.p.landed())
        self.assertGreater(len(self.waits), 2)  # it did not exit on the quiet pass before the new change
        self.assertGreaterEqual(first, 2)

    def test_a_pass_interrupted_after_grading_and_before_landing_lands_on_the_next_start_and_grades_nothing_twice(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.gates()
        cfg = self.p.cfg()
        real = self.p.gh.merge_pr
        with mock.patch.object(self.p.gh, 'merge_pr', side_effect=RuntimeError('the machine was switched off')):
            lines = machine.mergejob.machine_once(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        self.assertNotIn('T1', self.p.landed())
        self.assertIn('error', lines[0])
        graded = len(self.count.read_text().split())
        with mock.patch.object(self.p.gh, 'merge_pr', real):
            machine.mergejob.machine_once(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        self.assertIn('T1', self.p.landed())
        self.assertEqual(len(self.count.read_text().split()), graded)  # the change was not graded a second time

    def test_an_error_that_repeats_every_pass_stops_the_loop_with_that_error_and_is_never_activity(self):
        from sfk import release

        with mock.patch.object(
            release, 'pass_once', side_effect=FactoryError('the approval store copy command failed')
        ):
            from test_mergejob import FEATURE, Project

            self.p = Project(
                {'test_cmd': 'true', 'page_issue': 7, 'staging_cmd': 'true', 'verify_cmd': 'true'}, files=FEATURE
            )
            self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
            with self.assertRaises(FactoryError) as e:
                self.run_(idle=30)
        self.assertIn('the approval store copy command failed', str(e.exception))
        self.assertIn('3 passes in a row', str(e.exception))
        self.assertEqual(len(self.waits), 2)  # stopped on the third pass, long before the 30 quiet minutes

    def test_an_error_that_happens_once_does_not_stop_the_loop_or_keep_it_awake(self):
        calls = {'n': 0}

        def once(*a, **k):
            calls['n'] += 1
            if calls['n'] == 2:
                raise_once.append(1)
                result = machine.mergejob.Pass([])
                result.errors = ('release: a single failure',)
                return result
            result = machine.mergejob.Pass([])
            return result

        raise_once = []
        cfg = dict(self.p.cfg(), machine_interval_seconds=60, machine_idle_minutes=3)
        with mock.patch.object(machine.mergejob, 'machine_once', once):
            got = machine.loop(
                self.p.gh, cfg, self.p.root, sleep=self.sleep, clock=lambda: self.clock[0], out=self.out.append
            )
        self.assertEqual(got, 'idle')
        self.assertEqual(len(raise_once), 1)

    def test_machine_once_says_whether_it_acted_and_what_errors_it_met(self):
        from sfk import mergejob

        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.gates()
        first = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertTrue(first.acted)
        self.assertEqual(first.errors, ())
        second = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertTrue(second.acted)  # main moved with the landing: the new version is tested once
        third = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertFalse(third.acted)  # nothing new: it wrote nothing

    def test_passes_never_overlap_a_held_lock_refuses_the_loop(self):
        with Lock(self.p.root, 'lander.lock'):
            with self.assertRaises(FactoryError) as e:
                self.run_()
        self.assertIn('another run', str(e.exception))

    def test_the_settings_have_defaults(self):
        from sfk.common import DEFAULTS

        self.assertEqual((DEFAULTS['machine_interval_seconds'], DEFAULTS['machine_idle_minutes']), (60, 15))


if __name__ == '__main__':
    unittest.main()
