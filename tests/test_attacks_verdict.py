"""A verdict on the page says who gave it: checked by one AI, checked by two different AIs, or not checked.
There is no bare "passed"."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_page
from test_page import CARD, commit

from sfk import page


class VerdictOnThePage(unittest.TestCase):
    setUp, body = test_page.Page.setUp, test_page.Page.body
    post = test_page.Page.post

    def card(self, n, reviews, risky=False):
        commit(
            self.root,
            'docs/tasks/%d/task.json' % n,
            json.dumps(
                {
                    'id': str(n),
                    'kind': 'behaviour',
                    'paths': ['src/**'],
                    'accept': 'true',
                    'risk': ['security'] if risky else [],
                    'depends': [],
                }
            ),
            1_700_000_100 + n,
        )
        labels = ('factory', 'stage/review') + (('risk/security',) if risky else ())
        self.gh.add_issue(n, CARD, labels=labels, title='Card %d' % n)
        self.gh.land_spec(n, by=self.cfg['accounts']['merger'])  # the machine lands the spec
        pr = self.gh.open_pr(n, head=('%d' % n) * 40)
        self.gh.set_checks(('%d' % n) * 40)
        for who in reviews:
            self.gh.review(pr, who, 'APPROVED')

    def verdicts(self):
        self.cfg['owner_approval'] = 'every'
        self.cfg['accounts']['merger'] = 'bot-merge'
        self.card(1, [])
        self.card(2, ['bot-review'])
        self.card(3, ['bot-review', 'bot-review2'], risky=True)
        _, data = page.compute(self.root, self.cfg, self.gh, readings=test_page.CLEAN)
        return {c['n']: c['verdict'] for c in data['cards']}, self.body()

    def test_each_card_says_who_checked_it(self):
        got, _ = self.verdicts()
        self.assertEqual(got, {1: 'not checked', 2: 'checked by one AI', 3: 'checked by two different AIs'})

    def test_the_page_shows_the_verdict_beside_the_card(self):
        _, body = self.verdicts()
        cards = body.split('## Cards')[1]
        for words in ('not checked', 'checked by one AI', 'checked by two different AIs'):
            self.assertIn(words, cards)

    def test_two_checks_by_the_same_family_are_one_ai(self):
        self.cfg['models']['primary']['family'] = 'claude'  # the planning side is the same family as the building side
        got, _ = self.verdicts()
        self.assertEqual(got[3], 'checked by one AI')

    def test_there_is_no_bare_passed_on_the_page(self):
        _, body = self.verdicts()
        for line in body.splitlines():
            if ' pass' in line or 'passed' in line:
                self.assertTrue(any(w in line for w in ('machine', 'hosted', 'AI')), line)


if __name__ == '__main__':
    unittest.main()
