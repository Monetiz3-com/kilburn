"""The rollback drill and the lagging read-back (REAL-RUN 20, 21): a release driven with a clock that MOVES (a stand-in
for the deploy that takes minutes) through the real release functions with the in-memory GitHub: the rollback starts
when it should and once, the page says what happened and what to do, a deploy that finishes just after the rollback
began is seen, and a read-back that lags is waited for and is no reason to deploy twice."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from _paths import slow

import test_release

from sfk import release

T0 = datetime(2030, 1, 1, 9, 0, tzinfo=timezone.utc)


class Clock:
    """A clock that moves only as the stand-in commands take time: each command costs the minutes its step is given.
    `landing` is when a slow deploy comes up: a stamp file, which a `running_cmd` reads, says old or new by this
    clock.
    """

    def __init__(self, cost, stamp=None, landing=None):
        self.at, self.cost, self.ran, self.stamp, self.landing = T0, cost, [], stamp, landing

    def now(self):
        return self.at

    def pause(self, seconds):
        self.at += timedelta(seconds=seconds)  # waiting moves the clock too

    def run_at(self, real):
        def wrapped(root, cfg, sha, cmd, env, setup='', rolling=False):
            for step, minutes in self.cost.items():
                if cmd == cfg.get(step):
                    self.at += timedelta(minutes=minutes)
                    self.ran.append(step)
            if self.stamp:
                self.stamp.write_text('new' if self.landing is not None and self.at >= self.landing else 'old')
            return real(root, cfg, sha, cmd, env, setup, rolling=rolling)

        return wrapped


@slow
class TheRollbackDrill(unittest.TestCase):
    setUp = test_release.Release.setUp
    log_lines = test_release.Release.log_lines
    main = test_release.Release.main
    land = test_release.Release.land
    prod = test_release.Release.prod
    stage = test_release.Release.stage
    verified = test_release.Release.verified
    promote = test_release.Release.promote
    choice = test_release.Release.choice

    def drill(self, cost):
        """Production at `first`; `second` promoted with a failing check under a clock the stand-in commands move."""
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        clock = Clock(cost)
        with (
            mock.patch('sfk.release.now', clock.now),
            mock.patch.object(release, 'run_at', clock.run_at(release.run_at)),
        ):
            result = self.promote(second, 0)
        return first, second, result, clock

    def test_a_deploy_inside_the_window_that_fails_its_check_is_rolled_back_once_and_the_page_says_so(self):
        first, second, result, clock = self.drill({'production_cmd': 10, 'verify_cmd': 1})
        self.assertEqual(result, 'rolled back')
        self.assertEqual(self.prod(), first)
        self.assertEqual(self.log_lines().count('rollback %s' % second), 1)
        self.assertIn('rolled back', release.page_notes(self.gh, self.cfg, self.root)[0])
        with self.assertRaises(release.Refused):  # the same record is not acted on again: a new one is needed
            release.promote(
                self.gh,
                self.cfg,
                self.root,
                {
                    'item': 'release/%s/0' % second[:12],
                    'version': second,
                    'value': 'promote',
                    'who': 'olive',
                    'at': 'x',
                },
            )
        self.assertEqual(self.log_lines().count('rollback %s' % second), 1)

    def test_a_deploy_that_took_longer_than_the_window_is_not_rolled_back_by_itself_and_the_owner_is_asked(self):
        first, second, result, clock = self.drill({'production_cmd': 45, 'verify_cmd': 1})
        self.assertEqual(result, 'needs a choice')
        self.assertEqual(self.prod(), second)  # production stays where the release put it
        self.assertNotIn('rollback %s' % second, self.log_lines())
        said = release.page_notes(self.gh, self.cfg, self.root)[0]
        self.assertIn('not rolled back: it took over 30 minutes', said)
        offer = [i for i in release.offers(self.gh, self.cfg, self.root) if i['version'] == second]
        self.assertEqual([i['values'] for i in offer], [['drop', 'hold']])
        self.assertIn('Drop rolls back now; hold leaves it.', offer[0]['sentence'])
        rec = self.choice(second, 'drop')  # and the owner's press does what the page said, once
        self.assertEqual(release.choose(self.gh, self.cfg, self.root, rec), 'rolled back')
        self.assertEqual(self.prod(), first)
        self.assertEqual(self.log_lines().count('rollback %s' % second), 1)

    def test_a_deploy_that_finishes_just_after_the_rollback_began_is_seen_and_the_owner_is_asked(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        stamp = self.log.parent / 'stamp.txt'
        self.cfg['running_cmd'] = test_release.script(
            'if [ "$(cat "%s")" = new ]; then echo %s; else echo %s; fi' % (stamp, second, first)
        )
        clock = Clock({'production_cmd': 1, 'verify_cmd': 1, 'rollback_cmd': 1}, stamp, T0 + timedelta(minutes=3))
        with (
            mock.patch('sfk.release.now', clock.now),
            mock.patch.object(release, 'run_at', clock.run_at(release.run_at)),
            mock.patch.object(release, 'pause', clock.pause),
        ):
            result = self.promote(second, 0)  # the slow deploy comes up after the rollback has begun
        self.assertEqual(result, 'needs a choice')
        said = release.page_notes(self.gh, self.cfg, self.root)[0]
        self.assertIn('rolled back to %s but' % first[:12], said)
        self.assertIn('is running', said)
        self.assertEqual(self.log_lines().count('rollback %s' % second), 1)  # it was not rolled back again


@slow
class ALaggingReadBack(unittest.TestCase):
    """`running_cmd` shows the old version for a number of reads after the deploy (a slow rollout)."""

    setUp = test_release.Release.setUp
    log_lines = test_release.Release.log_lines
    main = test_release.Release.main
    land = test_release.Release.land
    prod = test_release.Release.prod
    stage = test_release.Release.stage
    verified = test_release.Release.verified
    promote = test_release.Release.promote

    def lagging(self, old, new, lag):
        """A `running_cmd` that prints `old` for its first `lag` reads, then `new`; the waits are counted, not slept."""
        reads = self.log.parent / 'reads.txt'
        reads.write_text('')
        self.cfg['running_cmd'] = test_release.script(
            'echo x >> "%s"; if [ "$(wc -l < "%s")" -gt %d ]; then echo %s; else echo %s; fi'
            % (reads, reads, lag, new, old)
        )
        self.waited = []
        patch = mock.patch.object(release, 'pause', self.waited.append)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_deploy_that_comes_up_slowly_is_released_and_deployed_once(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.lagging(first, second, 5)  # five reads still show the old version
        self.assertEqual(self.promote(second, 0), 'released')
        self.assertEqual(
            [x for x in self.log_lines() if x.startswith('production %s' % second)],
            ['production %s key=%s' % (second, test_release.PROD_SECRET)],
        )
        self.assertEqual(sum(self.waited), 5 * release.READBACK_EVERY)

    def test_a_deploy_that_never_comes_up_fails_after_the_bound_and_says_the_bound_and_where_it_is_set(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.lagging(first, second, 10_000)
        self.assertEqual(self.promote(second, 0), 'rolled back')  # the release failed: the usual way back, once
        self.assertEqual(sum(self.waited), 10 * 60)  # the default bound
        said = release.page_notes(self.gh, self.cfg, self.root)[0]
        self.assertIn('even after 10 minutes', said)  # the bound it waited
        self.assertIn('`release_readback_minutes` sets how long', said)  # and where the owner sets it
        self.assertEqual(self.log_lines().count('rollback %s' % second), 1)

    def test_a_staging_deploy_that_lags_past_the_bound_is_read_back_again_not_deployed_again(self):
        sha = self.land('1')
        self.lagging('0' * 40, sha, 10_000)  # lags past the whole bound on the first pass
        self.assertEqual(self.stage(sha), 'failed')
        self.assertEqual(len([x for x in self.log_lines() if x.startswith('staging')]), 1)
        (self.log.parent / 'reads.txt').write_text('x\n' * 10_001)  # it comes up
        self.assertEqual(self.stage(sha), 'verified')
        self.assertEqual(len([x for x in self.log_lines() if x.startswith('staging')]), 1)  # and was deployed once


if __name__ == '__main__':
    unittest.main()
