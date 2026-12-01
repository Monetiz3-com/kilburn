"""The words of what stops the queue, character for character: one held task, several held tasks, one problem and
several problems of the plan as a whole, and nothing."""

import unittest
from unittest import mock

import _paths  # noqa: F401

from reporting import queuewords

from sfk import words

FIX = 'Fix the file it names, then open the plan change again'


def said(held, problems):
    with mock.patch('sfk.queue.stops', return_value=(held, problems)):
        return queuewords.refusals('root', {})


class QueueWords(unittest.TestCase):
    def test_one_held_task(self):
        self.assertEqual(
            said({'T1': 'it needs T9'}, []),
            [
                words.say(
                    'Task T1 is held: it needs T9',
                    'The other tasks open as usual; the held ones open no card until the plan is fixed',
                    FIX,
                )
            ],
        )

    def test_several_held_tasks_name_the_first(self):
        out = said({'T1': 'a', 'T2': 'b', 'T3': 'c'}, [])
        self.assertIn('Task T1 is held, with 2 more: a', out[0])

    def test_a_plan_that_cannot_be_used(self):
        self.assertEqual(
            said({}, ['w1.json repeats T1']),
            [
                words.say(
                    'The plan on main cannot be used: w1.json repeats T1',
                    'The queue opens no card until it is fixed',
                    FIX,
                )
            ],
        )

    def test_several_problems_count_the_rest(self):
        out = said({'T1': 'a'}, ['p1', 'p2', 'p3'])
        self.assertIn('The queue opens no card until it is fixed, and 2 more problems wait behind it', out[0])

    def test_nothing_stops_it(self):
        self.assertEqual(said({}, []), [])


if __name__ == '__main__':
    unittest.main()
