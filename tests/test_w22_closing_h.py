"""`doctor` opens with the hazard line when the owner said a merge may build or go live by itself."""

import copy
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG

HAZARD = 'A merge here may put your live site in danger'


def doctor(**settings):
    lines = []
    cfg = dict(copy.deepcopy(CFG), **settings)
    with (
        mock.patch.object(setup, 'check_setup', return_value=0),
        mock.patch.object(setup, 'timer_problems', return_value=0),
    ):
        setup.doctor(cfg, out=lines.append)
    return lines


class TheHazardLine(unittest.TestCase):
    def test_a_yes_and_a_not_sure_give_it_as_the_first_line(self):
        for said in ('yes', 'unsure'):
            lines = doctor(deploy_goes_live=said)
            self.assertTrue(lines[0].startswith('note    ' + HAZARD), (said, lines))

    def test_a_no_and_no_answer_say_nothing_of_it(self):
        for said in ('no', ''):
            self.assertFalse([x for x in doctor(deploy_goes_live=said) if HAZARD in x], said)


class TheDutiesOfStayingInPlace(unittest.TestCase):
    def test_each_open_duty_is_named_by_doctor_in_the_kits_own_words(self):
        lines = doctor(fresh_duties=['timed_job_writes'])
        (duties,) = [x for x in lines if 'Duties of staying in place, still open' in x]
        self.assertTrue(duties.startswith('note    '), duties)
        self.assertIn('(1) ', duties)

    def test_with_none_open_doctor_says_nothing_of_them(self):
        self.assertFalse([x for x in doctor(fresh_duties=[]) if 'Duties of staying' in x])


if __name__ == '__main__':
    unittest.main()
