"""When a pull request of a card is closed without merging the card waits for a person; what it says about it is what
GitHub's events say (who closed it, and whether that is one of the factory's own accounts), never that it was closed by
hand, which nothing there knows."""

import unittest

import test_plan_card as plan_card
from management import choicewords

from fake import CFG

CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'


class TheWordsOfAClosedPullRequest(unittest.TestCase):
    def test_the_choices_say_who_closed_it_when_that_is_known(self):
        state = {'parked_why': 'closed', 'closed_why': "closed by a-person, not one of the factory's accounts"}
        said = choicewords.choices_text(1, state, CFG)
        self.assertIn("was closed by a-person, not one of the factory's accounts", said)
        self.assertNotIn('by hand', said)

    def test_a_record_with_no_such_word_says_only_that_it_was_closed(self):  # a card parked before this version
        said = choicewords.choices_text(1, {'parked_why': 'closed'}, CFG)
        self.assertIn('was closed.', said)
        self.assertNotIn('by hand', said)


class TheRunnerRecordsWhoClosedIt(unittest.TestCase):
    setUp = plan_card.PlanCard.setUp
    tick = plan_card.PlanCard.tick

    def parked(self, by):
        self.gh.add_issue(1, CARD, labels=(self.cfg['label'], 'stage/build'))
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1)  # the builder account's pull request
        self.gh.set_checks(pr['head']['sha'])
        if by:
            self.gh.close_issue(pr['number'], by=by)
        else:  # closed, and no event names who did it
            pr['state'] = 'closed'
        world = type('NoRun', (), {'launch': staticmethod(lambda *a, **k: (True, None))})()
        self.tick(world)
        return [c['body'] for c in self.gh.comments(1) if c['body'].startswith('Factory: needs a person')]

    def test_a_pull_request_closed_by_someone_else_names_them(self):
        said = self.parked('a-person')
        self.assertTrue(said and "closed by a-person, not one of the factory's accounts" in said[0], said)
        self.assertNotIn('by hand', said[0])

    def test_a_pull_request_closed_by_an_account_of_the_factory_says_so(self):
        said = self.parked(self.cfg['accounts']['builder'])
        self.assertTrue(said and "closed by the factory's account" in said[0], said)

    def test_a_pull_request_whose_closer_is_not_named_says_that(self):
        said = self.parked(None)
        self.assertTrue(said and 'closed, and GitHub did not say by whom' in said[0], said)


if __name__ == '__main__':
    unittest.main()
