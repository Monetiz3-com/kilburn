"""A run that died with the machine or the runner is not an attempt (the runner's tick, against the in-memory GitHub).

An attempt is written on the card before the agent starts, so a run that is killed is still one. The runner also writes
a line when a run is over, whatever came out of it. A run that has no such line was cut off by the machine or the
runner, not by the task: the next pass takes the attempt back, says so on the card, and never takes back one whose run
ended."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG, FakeGitHub
from sfk import adapters, agents, flow, runner
from sfk.common import FactoryError

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


class Crash(BaseException):
    """What a power cut or a kill is to the runner: nothing after the launch ever runs."""


def no_gate(gh, cfg, root, f):
    return False


class DeadRunsTest(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)
        self.ran = 0

    def tick(self, launch):
        return runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)

    def dies(self, *a):
        self.ran += 1
        raise Crash()

    def fails(self, *a):
        self.ran += 1
        return False, None

    def count(self):
        return flow.ledger(self.gh.comments(1), self.gh.login()).get('spec_fails', 0)

    def said(self, text):
        return [c['body'] for c in self.gh.comments(1) if text in c['body']]

    def test_a_run_that_died_is_not_an_attempt(self):
        with self.assertRaises(Crash):
            self.tick(self.dies)
        self.assertEqual(self.count(), 1)  # written before the run: the crash left it
        self.tick(self.fails)  # the next pass: the machine is back, and the task fails by itself
        self.assertEqual(self.count(), 1)  # the dead run was given back; only the real failure counts
        self.assertEqual(len(self.said('the run died')), 1)

    def test_a_run_that_failed_is_still_an_attempt(self):
        self.tick(self.fails)
        self.tick(self.fails)
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.said('the run died'), [])

    def test_a_card_that_keeps_killing_the_run_is_counted_on_the_third_time(self):
        for _ in range(3):
            with self.assertRaises(Crash):
                self.tick(self.dies)
        self.tick(self.fails)
        self.assertEqual(len(self.said('the run died')), 2)  # given back twice, the third kept
        self.assertEqual(self.count(), 2)  # the third death and the failure: a task that takes the machine down counts

    def test_an_attempt_written_before_run_ends_were_kept_is_never_given_back(self):
        self.tick(self.fails)
        self.gh.comment(1, 'Factory attempt: spec_fails +1 (spec_writer)')  # an older card: its run's end was not kept
        self.tick(self.fails)
        self.assertEqual(self.count(), 3)
        self.assertEqual(self.said('the run died'), [])

    def test_the_end_of_a_run_is_written_for_every_outcome(self):
        def refused(*a):
            raise FactoryError('the model tool exited before it began')

        def stopped(*a):
            adapters._STOPPING.set()
            self.addCleanup(adapters._STOPPING.clear)
            return False, None

        for name, launch in (
            ('worked', lambda *a: (True, None)),
            ('failed', self.fails),
            ('refused', refused),
            ('stopped', stopped),
        ):
            with self.subTest(name):
                self.gh = FakeGitHub()
                self.gh.add_issue(1, CARD)
                self.tick(launch)
                adapters._STOPPING.clear()
                self.assertEqual(len(self.said('Factory run ended')), 1, name)
                self.tick(self.fails)  # the next pass: none of them is read as a run that died
                self.assertEqual(self.said('the run died'), [], name)

    def test_a_forged_end_line_from_another_account_hides_nothing(self):
        with self.assertRaises(Crash):
            self.tick(self.dies)
        self.gh.say(1, 'an-agent', 'Factory run ended: spec_writer')  # not the runner's account: never read
        self.tick(self.fails)
        self.assertEqual(len(self.said('the run died')), 1)


if __name__ == '__main__':
    unittest.main()
