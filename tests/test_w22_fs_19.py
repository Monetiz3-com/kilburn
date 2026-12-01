"""Observe's words and the cut-over's help. The sentences of observe mode are rows of a table; each row is driven
through the code (the merge job's pass, the status context, the agents' environment), and the sentence must say what
the code does, no more. The cut-over's page names the old chats and scheduled tasks to stop, and where each is
stopped."""

import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_adopt
from adoption import cutover
from freshstart import words

from sfk import agents, mergejob
from sfk.common import DEFAULTS, merge


class Observe(unittest.TestCase):
    setUp = test_adopt.Machine.setUp
    machine = test_adopt.Machine.machine
    observing = test_adopt.Machine.observing

    def driven(self):
        """What the code does for each row of the words, by running it: {key: True when it does}."""
        p = self.observing()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        head, cfg = pr['head']['sha'], p.cfg()
        own = {'head': {'ref': 'task/T1.p'}}
        project = {'head': {'ref': 'task/T1'}}  # a change of the project's, not the factory's own plan or lessons

        def guard(adoption, mode):
            cfg = merge(DEFAULTS, {'adoption': adoption, 'hook_mode': mode})
            return agents.safety_env(cfg, 'builder', '/w', '/r', tempfile.mkdtemp(), {}).get('FACTORY_HOOK_MODE')

        return {
            'posts': p.gh.status_of(head, 'factory/observe') is not None,
            'grader': p.gh.status_of(head, 'factory/grader') is not None
            or mergejob.graded_under(cfg, project) == mergejob.GRADER,
            'merges': bool(p.gh.merges) or 'T1' in p.landed(),
            'own': mergejob.graded_under(cfg, own) == mergejob.GRADER,
            # does observing change the guard's value, whatever hook_mode says?
            'guard': any(guard('observe', m) != guard('enforce', m) for m in ('enforce', 'observe')),
        }

    def wrong_rows(self, table, driven):
        return [k for k, verdict, _ in table if (verdict == 'does') != driven[k]]

    def test_every_sentence_says_what_the_code_does_and_no_more(self):
        driven = self.driven()
        self.assertEqual([k for k, _, _ in words.OBSERVE], sorted(driven, key=[k for k, _, _ in words.OBSERVE].index))
        self.assertEqual(self.wrong_rows(words.OBSERVE, driven), [])

    def test_a_sentence_that_overstates_fails_its_row(self):
        driven = self.driven()
        overstated = [
            (k, 'does not' if k == 'own' else v, s) for k, v, s in words.OBSERVE
        ]  # "lands none of its own files"
        self.assertEqual(self.wrong_rows(overstated, driven), ['own'])
        overstated = [(k, 'does' if k == 'merges' else v, s) for k, v, s in words.OBSERVE]  # "it merges"
        self.assertEqual(self.wrong_rows(overstated, driven), ['merges'])

    def test_the_cutover_says_the_same_words_while_the_project_is_observed(self):
        why = cutover.lander_set(None, {'lander': 'factory', 'adoption': 'observe'}, '.')[1]
        self.assertIn(words.observe_says(), why)
        self.assertNotIn('only watches', why)


class Checklist(unittest.TestCase):
    def test_the_step_that_stops_the_old_process_names_each_kind_and_where_it_is_stopped(self):
        said = cutover.WHO[cutover.agents_stopped]
        for kind, where in words.OLD_THINGS:
            self.assertIn(kind, said)
            self.assertIn(where, said)
        for kind in ('chats', 'scheduled tasks', 'workflows', 'timers'):
            self.assertIn(kind, said)

    def test_the_page_line_for_that_step_holds_them(self):
        steps = [(t, c) for t, c in cutover.STEPS]
        at = [c for _, c in steps].index(cutover.agents_stopped)
        with (
            mock.patch.object(cutover, 'under_way', return_value=at),
            mock.patch.object(cutover, 'held_changes', return_value=[]),
            mock.patch.object(cutover, 'settings_pr', return_value=None),
        ):
            line = cutover.steps_in_words(mock.Mock(), {}, '.')
        self.assertIn(words.stop_words(), line)


if __name__ == '__main__':
    unittest.main()
