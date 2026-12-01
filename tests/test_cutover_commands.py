"""`cutover --step N` checks the step named, and `cutover --back` names what is wrong when the settings on main are
garbled instead of sending the owner to set-up."""

import json
import unittest

import test_cutover
from adoption import cutover

from sfk.common import FactoryError


class Commands(unittest.TestCase):
    setUp, on_main, go = (getattr(test_cutover.Cutover, n) for n in ('setUp', 'on_main', 'go'))

    def test_a_step_already_done_is_checked_as_that_step_and_no_other(self):
        self.on_main(lander='old', accounts=dict(self.cfg['accounts']))
        self.assertEqual(self.go(), 1)  # step 1 is done now
        before = len(self.lines)
        self.assertEqual(self.go(1), 1)  # asking about step 1 again: it answers about step 1, not step 2
        said = ' '.join(self.lines[before:])
        self.assertIn('step 1 is still true', said)
        self.assertNotIn('step 2', said)

    def test_the_next_step_asked_for_by_number_is_checked_as_before(self):
        self.on_main(lander='old', accounts=dict(self.cfg['accounts']))
        self.go()
        self.go(2)
        self.assertIn('step 2', self.lines[-1])

    def test_going_back_with_garbled_settings_on_main_says_they_are_garbled(self):
        self.commit(self.root, '.factory/config.json', '{not json', 1_800_000_000)
        with self.assertRaises(FactoryError) as e:
            cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        self.assertIn('not valid JSON', str(e.exception))
        self.assertNotIn('run set-up again', str(e.exception))

    def test_going_back_with_settings_that_are_valid_json_but_not_an_object_says_the_same(self):
        for text in ('[]', 'null', '7', '"x"'):
            self.commit(self.root, '.factory/config.json', text, 1_800_000_000)
            with self.assertRaises(FactoryError) as e:
                cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
            self.assertIn('not valid JSON, or not an object: undo the settings change', str(e.exception), text)
            self.assertNotIn('run set-up again', str(e.exception), text)

    def test_going_back_with_a_page_never_recorded_still_points_at_set_up(self):
        self.commit(self.root, '.factory/config.json', json.dumps({'lander': 'old'}), 1_800_000_000)
        with self.assertRaises(FactoryError) as e:
            cutover.back(self.gh, self.cfg, self.root, out=self.lines.append)
        self.assertIn('run set-up again', str(e.exception))


if __name__ == '__main__':
    unittest.main()
