"""A change to the acceptance lines, the paths or the goal of a task already being built reaches its card. A
task's own fields are tracked like its requirements: the card goes back with the reason. Through the runner step."""

import json
import unittest

import test_change_path as tc
import test_plan as tp


class ATaskThatChanges(unittest.TestCase):
    def setUp(self):
        self.cards = tc.Cards(methodName='setUp')
        self.cards.setUp()
        self.addCleanup(self.cards.doCleanups)

    def change(self, key, **fields):
        c = self.cards
        data = json.loads(tc.WAVE3)
        for t in data['tasks']:
            if t['id'] == key:
                t.update(fields)
        c.land(**{'docs/plan/wave-1.json': json.dumps(data, indent=2) + '\n'})

    def test_a_changed_acceptance_line_sends_back_only_the_card_of_that_task_and_says_why(self):
        c = self.cards
        c.tick()  # the cards are seen as they are
        self.change('B', acceptance=['export writes a CSV with a header row'])
        c.ran.clear()
        out = c.tick()
        self.assertEqual(c.ran, ['spec_writer'], out)  # the card of task B writes its spec again
        line = next(x for x in out if '#2' in x)
        self.assertIn('acceptance', line)
        self.assertNotIn('requirement', line)
        self.assertEqual(c.approved(1), ['APPROVED'])
        self.assertEqual(c.approved(3), ['APPROVED'])

    def test_changed_paths_or_goal_do_the_same_and_a_change_to_nothing_it_builds_under_does_not(self):
        c = self.cards
        c.tick()
        self.change('A', paths=['src/other/'])
        c.ran.clear()
        self.assertIn('paths', next(x for x in c.tick() if '#1' in x))
        self.change('C', goal='Users can export a report in order.')
        self.assertIn('goal', next(x for x in c.tick() if '#3' in x))
        self.change('B', title='A new title only')
        c.ran.clear()
        self.assertFalse([x for x in c.tick() if '#2' in x and 'changed' in x])


_ = tp

if __name__ == '__main__':
    unittest.main()
