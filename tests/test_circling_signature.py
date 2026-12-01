"""What two failures are compared by is read from what the merge job posted and from nothing an agent wrote, through the
runner's own pass: the same failure on two cards is one signature, a grade posted by any other account or a line of a
comment never makes one."""

import json
import unittest

import test_circling as base

from sfk import flow, mergejob


class Signature(unittest.TestCase):
    setUp, tick, sightings, launch = (
        base.Circling.setUp,
        base.Circling.tick,
        base.Circling.sightings,
        base.Circling.launch,
    )

    def failing_card(self, n, who, line=base.LINE):
        """Card n at the gate, its grade failed on `line` and posted by the account `who`."""
        self.gh.add_issue(n, base.CARD, labels=('factory', 'stage/gate'))
        self.gh.say(n, self.gh.me, '<!-- factory-state %s -->' % json.dumps({'fails': 0}))
        self.gh.land_spec(n)
        head = ('%d' % n) * 40
        self.gh.open_pr(n, head=head)
        self.gh.set_checks(head, 'failure')
        text = '#1 main %s: %s' % ('a' * 40, mergejob.failure_text('test_cmd failed', line))
        self.gh.post_status(head, flow.GRADER, 'failure', text[:140], creator=who)
        return head

    def test_the_same_failure_on_two_cards_is_one_signature_and_another_failure_is_another(self):
        self.failing_card(1, 'bot-merge')
        self.failing_card(2, 'bot-merge')
        self.failing_card(3, 'bot-merge', 'FAIL test_other: expected 1 got 2')
        self.tick()
        seen = self.sightings()
        self.assertEqual(sorted(len(one['cards']) for one in seen.values()), [1, 2])
        self.assertIn(mergejob.line_tag(base.LINE), seen)

    def test_a_grade_an_agents_account_posted_is_no_signature(self):
        self.failing_card(1, 'bot-build')  # the builder's own account wrote a grade with a failing line on its head
        self.gh.say(1, 'bot-build', 'The failure: ' + mergejob.line_tag(base.LINE) + ' ' + base.LINE)  # and said it
        self.tick()
        self.assertEqual(self.sightings(), {})
        self.assertIn('builder', self.started)  # it is an ordinary failed check, not a repeat of anything


if __name__ == '__main__':
    unittest.main()
