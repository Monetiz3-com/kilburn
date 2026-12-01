"""With merge_mode job (and the default checks_on) the machine lands and releases, so a machine that has gone
quiet is the page's first item, as the runner's silence is. Nothing here runs in a real account."""

import unittest

import test_attacks_h6

from sfk import page


class JobMode(unittest.TestCase):
    def setUp(self):
        self.h = test_attacks_h6.TheStaleNote('test_fresh_passes_show_nothing')
        self.h.setUp()
        self.h.cfg.pop('checks_on', None)  # the default
        self.h.cfg['merge_mode'] = 'job'

    def first(self):
        _, data = page.compute(self.h.root, self.h.cfg, self.h.gh, {'failing': [], 'ok': True})
        return data['first']

    def test_a_machine_quiet_for_days_is_a_first_item_while_the_runner_is_live(self):
        self.h.ran('runner')
        self.h.ran('machine', ago_seconds=3 * 24 * 3600)
        self.assertTrue(any('the machine has not run for more than two of its intervals' in x for x in self.first()))

    def test_a_machine_that_never_ran_is_named_when_a_card_was_opened(self):
        self.h.ran('runner')
        self.h.card()
        self.assertTrue(any('the machine has not run since set-up' in x for x in self.first()))

    def test_in_person_mode_the_machine_is_not_waited_for(self):
        self.h.cfg['merge_mode'] = 'person'
        self.h.ran('runner')
        self.h.ran('machine', ago_seconds=3 * 24 * 3600)
        self.assertEqual([x for x in self.first() if 'the machine has not run' in x], [])


if __name__ == '__main__':
    unittest.main()
