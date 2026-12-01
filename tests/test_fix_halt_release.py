"""A halt that stands stops the release before each outward command: the staging steps, and the push that moves
production. A rollback may run under a halt, and says so. A halt is never recorded as a failed staging."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

import test_release
from test_mergejob import FEATURE
from test_release import script

from repo_helpers import Project
from sfk import common, mergejob, release
from sfk.common import HaltedBefore


@slow
class AHaltStopsTheRelease(test_release.Release):
    def halt(self):
        mergejob.merge_halt_file(self.root).parent.mkdir(parents=True, exist_ok=True)
        mergejob.merge_halt_file(self.root).write_text('the owner halted the factory\n')

    def test_staging_does_not_start_while_a_halt_stands(self):
        sha = self.land('1')
        self.halt()
        with self.assertRaises(HaltedBefore):
            self.stage(sha)
        self.assertEqual(self.log_lines(), [])  # the project's deploy did not run
        self.assertEqual(self.gh.statuses(sha), [])  # and nothing says it failed

    def test_a_halt_typed_after_the_deploy_still_lets_the_check_and_the_read_back_run(self):
        sha = self.verified('1')
        halt = self.root / '.factory' / 'merge-halt'
        (self.root / '.factory').mkdir(exist_ok=True)
        self.cfg['production_cmd'] = script('echo "production" >> "%s"; echo halted > "%s"' % (self.log, halt))
        self.assertEqual(self.promote(sha), 'released')  # the verify is read-only: it ran, and passed, under the halt
        self.assertIn('verify production', self.log_lines())
        self.assertEqual(self.prod(), sha)

    def test_the_read_back_of_the_running_version_runs_under_a_halt_too(self):
        sha = self.verified('1')
        halt = self.root / '.factory' / 'merge-halt'
        (self.root / '.factory').mkdir(exist_ok=True)
        self.cfg['production_cmd'] = script('echo halted > "%s"' % halt)
        self.cfg['running_cmd'] = script('echo "readback" >> "%s"; echo $FACTORY_RELEASE_SHA' % self.log)
        self.assertEqual(self.promote(sha), 'released')
        self.assertIn('readback', self.log_lines())

    def test_a_failed_check_under_a_halt_rolls_back_and_says_so(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        halt = self.root / '.factory' / 'merge-halt'
        (self.root / '.factory').mkdir(exist_ok=True)
        self.cfg['production_cmd'] = script('echo halted > "%s"' % halt)  # the halt, after the deploy
        self.flag.unlink()  # and the version is not healthy
        self.assertEqual(self.promote(second, 0), 'rolled back')
        self.assertEqual(self.prod(), first)
        self.assertTrue(any('the halt stands; the rollback runs' in x for x in self.out))

    def test_a_halt_typed_between_the_push_and_the_deploy_does_not_leave_production_unchecked(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        real = release.push_to

        def push_then_halt(*a, **k):
            done = real(*a, **k)
            if a[2] == second:  # the halt is typed as the new version reaches production
                self.halt()
            return done

        with mock.patch.object(release, 'push_to', push_then_halt):
            self.assertEqual(self.promote(second, 0), 'rolled back')  # its deploy did not run: it is put back
        self.assertEqual(self.prod(), first)
        self.assertFalse(any(x.startswith('production %s' % second) for x in self.log_lines()))

    def test_staging_reads_the_halts_as_github_has_them_before_it_runs(self):
        sha = self.land('1')
        halts = release.halts
        with mock.patch.object(halts, 'sync', lambda *a: self.halt()):  # a mark GitHub holds reaches the file only here
            with self.assertRaises(HaltedBefore):
                self.stage(sha)
        self.assertEqual(self.log_lines(), [])

    def test_a_halt_typed_during_staging_stops_the_next_step_and_is_not_a_failed_staging(self):
        sha = self.land('1')
        self.cfg['staging_cmd'] = script(
            'echo "staging" >> "%s"; echo halted > "%s"' % (self.log, self.root / '.factory' / 'merge-halt')
        )
        (self.root / '.factory').mkdir(exist_ok=True)
        with self.assertRaises(HaltedBefore):
            self.stage(sha)
        self.assertEqual(self.log_lines(), ['staging'])  # verify never ran
        self.assertEqual(self.gh.statuses(sha), [])

    def test_a_halt_typed_before_the_promote_stops_the_push_to_production(self):
        sha = self.verified('1')
        self.halt()
        with self.assertRaises(HaltedBefore):
            self.promote(sha)
        self.assertEqual(self.prod(), '')
        self.assertFalse(any(x.startswith('production') for x in self.log_lines()))

    def test_after_the_lift_the_same_promote_goes_through(self):
        sha = self.verified('1')
        self.halt()
        with self.assertRaises(HaltedBefore):
            self.promote(sha)
        mergejob.merge_halt_file(self.root).unlink()
        self.assertEqual(self.promote(sha), 'released')

    def test_a_rollback_runs_under_a_halt_and_says_so(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        halting = (self.root / '.factory' / 'merge-halt').parent
        halting.mkdir(exist_ok=True)
        halt = halting / 'merge-halt'  # the first verify fails and types the halt; after it, the old version is healthy
        self.cfg['verify_cmd'] = script('test -f "%s" && exit 0; echo halted > "%s"; exit 1' % (halt, halt))
        self.assertEqual(self.promote(second, 0), 'rolled back')
        self.assertIn('rollback %s' % second, self.log_lines())
        self.assertTrue(any('the halt stands; the rollback runs' in x for x in self.out))


for _name in [
    n for n in dir(test_release.Release) if n.startswith('test_')
]:  # the base class's own tests are not this file's
    setattr(AHaltStopsTheRelease, _name, None) if _name not in AHaltStopsTheRelease.__dict__ else None


class TheMachineDoesNotEndOnAHalt(unittest.TestCase):
    def test_a_halt_met_by_a_later_step_ends_the_pass_quietly_and_the_next_pass_goes_on(self):
        p = Project(files=FEATURE)
        said = []
        with mock.patch.object(release, 'pass_once', side_effect=HaltedBefore('the owner halted the factory')):
            result = mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        self.assertFalse(result.acted)
        self.assertTrue(any('halted, nothing written' in x for x in said), said)
        self.assertIs(common.HaltedBefore, HaltedBefore)

    def test_the_machines_own_card_is_not_opened_while_a_halt_stands(self):
        from sfk import selfreport

        p = Project(files=FEATURE)
        card = ('Fix: main', 'It failed', ['it passes'], [])
        mergejob.merge_halt_file(p.root).parent.mkdir(parents=True, exist_ok=True)
        mergejob.merge_halt_file(p.root).write_text('the owner halted the factory\n')
        with self.assertRaises(HaltedBefore):
            selfreport.open_card(p.gh, p.cfg(), 'main-red-abc', *card, root=p.root)
        self.assertEqual(p.gh.issues_all(p.cfg()['label']), [])
        mergejob.merge_halt_file(p.root).unlink()
        self.assertTrue(selfreport.open_card(p.gh, p.cfg(), 'main-red-abc', *card, root=p.root))
        self.assertEqual(len(p.gh.issues_all(p.cfg()['label'])), 1)


if __name__ == '__main__':
    unittest.main()
