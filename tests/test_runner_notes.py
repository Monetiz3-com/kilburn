"""A GitHub error on the runner's own note about a run that worked is not the run's failure: no attempt is spent on it
and the card is not parked (through the runner's own pass)."""

import json
import unittest
from unittest import mock

import test_runner

from sfk.common import FactoryError

CARD = test_runner.CARD


class RunnersOwnNotes(unittest.TestCase):
    _R = test_runner.RunnerTest
    setUp, ticks, person_merges_specs = _R.setUp, _R.ticks, _R.person_merges_specs

    def state(self):
        found = [c for c in self.gh.comments_[1] if 'factory-state' in c['body']]
        return json.loads(found[-1]['body'].split('factory-state ', 1)[1].split(' -->')[0]) if found else {}

    def test_a_github_error_on_the_note_that_a_run_ended_does_not_fail_the_run(self):
        self.gh.add_issue(1, CARD)
        w = test_runner.World(self.gh)
        real = self.gh.comment

        def comment(n, body):
            if body.startswith('Factory run ended') and not seen:
                seen.append(1)
                raise FactoryError('GitHub did not answer')
            return real(n, body)

        seen = []
        with mock.patch.object(self.gh, 'comment', comment):
            said = self.ticks(w, 6)
        self.assertEqual(seen, [1])  # the note failed once
        self.assertTrue(any('did not reach GitHub' in line for line in said), said)  # and the line says which gap
        self.assertNotIn('parked', self.state())  # the card was not parked for a wrong setting
        self.assertIn('builder', w.ran)  # and the work went on from what the writer made

    def test_a_void_of_another_attempt_does_not_close_an_open_one(self):
        from sfk import flow

        def line(body):
            return {'body': body, 'user': {'login': 'runner'}}

        both = [
            line('Factory attempt: spec_fails +1 (spec_writer, started)'),
            line('Factory attempt: fails -1 (void)'),  # another key's attempt was given back
        ]
        self.assertEqual(flow.dead_run(both, 'runner'), 'spec_fails')  # this one's run still never ended
        both.append(line('Factory attempt: spec_fails -1 (void)'))  # its own is given back
        self.assertEqual(flow.dead_run(both, 'runner'), '')


if __name__ == '__main__':
    unittest.main()
