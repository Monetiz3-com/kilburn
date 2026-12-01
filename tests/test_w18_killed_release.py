"""A machine killed in the middle of a production release leaves what it did readable: the intent is written
before the push, and the next pass offers the owner the choice (production moved) or tries again (it did not). The
hosting here is a shell script; nothing runs in a real account."""

import unittest
from unittest import mock

import release_fast

from sfk import release


class Killed(release_fast.Fast):
    def killed(self, where):
        """Promote `sha` and let the process die at `where` (a BaseException: no handler of ours runs)."""
        first = self.verified('1')
        self.assertEqual(self.promote(first), 'released')
        sha = self.verified('2')
        real = release.push_to if where == 'push' else None

        def die(root, cfg, ref, branch, **kw):
            if branch == 'prod':
                raise SystemExit('killed')
            return real(root, cfg, ref, branch, **kw)

        with (
            mock.patch.object(release, 'push_to', die)
            if real
            else mock.patch.object(release, 'failed_steps', side_effect=SystemExit('killed'))
        ):
            with self.assertRaises(SystemExit):
                self.promote(sha)
        return sha

    def record(self, sha):
        return {
            'item': 'release/%s/0' % sha[:12],
            'version': sha,
            'value': 'promote',
            'who': 'olive',
            'at': 'x',
            'via': 'page',
        }

    def test_a_kill_after_production_moved_is_found_by_the_next_pass_which_offers_the_choice(self):
        sha = self.killed('steps')
        self.assertEqual(self.prod(), sha)  # production moved
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)
        (item,) = release.release_items(self.gh, self.cfg, self.root)
        self.assertEqual((item['version'], item['values']), (sha, ['drop', 'hold']))
        self.assertTrue(any('needs a choice' in x for x in release.page_notes(self.gh, self.cfg, self.root)))
        self.assertTrue(any('cut off' in x for x in self.out))

    def test_a_kill_before_production_moved_is_tried_again_from_the_same_record(self):
        sha = self.killed('push')
        self.assertNotEqual(self.prod(), sha)  # production did not move
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=self.out.append)  # a pass with no record yet
        self.assertTrue(
            any('stopped before production moved' in x for x in release.page_notes(self.gh, self.cfg, self.root))
        )
        done = release.pass_once(self.gh, self.cfg, self.root, records=[self.record(sha)], out=self.out.append)
        self.assertIn('released', done)
        self.assertEqual(self.prod(), sha)

    def test_a_kill_during_the_rollback_is_a_choice_not_a_release_again_from_the_same_record(self):
        first = self.verified('1')
        self.assertEqual(self.promote(first), 'released')
        sha = self.verified('2')
        self.flag.unlink()  # the new version fails its check, so it is rolled back by itself
        with mock.patch.object(release, 'reads_back', side_effect=SystemExit('killed')):  # dies checking the old one
            with self.assertRaises(SystemExit):
                self.promote(sha)
        self.assertEqual(self.prod(), first)  # production moved and was moved back
        done = release.pass_once(self.gh, self.cfg, self.root, records=[self.record(sha)], out=self.out.append)
        self.assertNotIn('released', done)
        self.assertEqual(self.prod(), first)  # the same record did not release it again
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(item['version'], sha)


if __name__ == '__main__':
    unittest.main()
