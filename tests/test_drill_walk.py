"""The drill in the walk: the whole walk is run once as it is and once with everything the runner keeps on this computer
deleted before each pass, and the two must have started the same work: the same attempts for each card, none twice."""

import collections
import re
import unittest
from unittest import mock

from _paths import slow

import test_attacks_h8

from sfk import mergejob, runner


def attempts(walk):
    """{card: how many `Factory attempt: ... started` lines} the runner wrote, from the in-memory GitHub."""
    gh, out = walk.p.gh, collections.Counter()
    for n in gh.issues_:
        out[n] = sum(
            bool(re.match(r'Factory attempt: \w+ \+1 \(.*\bstarted\)', c['body'].strip())) for c in gh.comments_[n]
        )
    return out


@slow
class TheDrill(unittest.TestCase):
    def test_a_walk_with_its_local_state_deleted_before_each_pass_starts_the_same_work(self):
        from walk import Walk

        kept = Walk()
        kept_results = kept.run()
        real_tick, real_machine = runner.tick, mergejob.machine_once

        def tick(gh, cfg, root, *a, **kw):
            test_attacks_h8.TheWalkWithoutItsLocalState.wipe(root)
            return real_tick(gh, cfg, root, *a, **kw)

        def machine(gh, cfg, root, *a, **kw):
            test_attacks_h8.TheWalkWithoutItsLocalState.wipe(root)
            return real_machine(gh, cfg, root, *a, **kw)

        with mock.patch.object(runner, 'tick', tick), mock.patch.object(mergejob, 'machine_once', machine):
            lost = Walk()
            lost_results = lost.run()
        self.assertEqual(kept_results, lost_results)
        self.assertEqual(attempts(kept), attempts(lost))  # no attempt twice, none missing
        self.assertGreater(sum(attempts(lost).values()), 0)  # the comparison looks at something


if __name__ == '__main__':
    unittest.main()
