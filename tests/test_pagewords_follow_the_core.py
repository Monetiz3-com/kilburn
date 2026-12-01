"""The page's sentences are the owner's consent text ("Approving lets exactly these files in"): each is tied to the
values the core offers on the item it stands under. Every value an item offers is said by its sentence, and a sentence
never offers a value the item does not have, so the words cannot drift from what pressing does."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from management import pagewords

from sfk import flow, page

SAYS = {
    'approve': re.compile(r'\bapprov(?:e|ing)\b', re.I),
    'hold': re.compile(r'\bhold(?:ing)?\b|\btaking the approval back\b', re.I),
    'accept': re.compile(r'\baccept(?:ing)?\b', re.I),
}


def plan_item(why, kind, records, notes=0, pack=''):
    f = {
        'is_plan': True,
        'plan_pr': {'state': 'open', 'number': 7, 'head': 'abc'},
        'plan_kind': kind,
        'state': {} if why == 'merge' else {'parked_why': 'plan'},
        'notes': notes,
        'pack': pack,
    }
    d = {'waiting': 'merge' if why == 'merge' else 'questions'}
    cfg = {'approval_source': 'records' if records else 'review'}
    got = page.plan_items(f, d, cfg)
    return got[0] if got else None


class SentencesFollowTheValues(unittest.TestCase):
    def check(self, item, what):
        said = item['sentence'].split(' Use the buttons')[0].split(' There are no buttons')[0].split(' The buttons')[0]
        for value in item['values']:
            self.assertRegex(said, SAYS[value], '%s: nothing says %s' % (what, value))
        for value, rx in SAYS.items():
            if value not in item['values']:
                self.assertNotRegex(said, rx, '%s: the words offer %s, which the item does not' % (what, value))

    def test_a_plan_or_lessons_item_says_exactly_the_values_it_offers(self):
        for why in ('merge', 'questions'):
            for kind in ('plan', 'lessons'):
                for records in (True, False):
                    item = plan_item(why, kind, records)
                    if item:
                        self.check(item, '%s/%s/%s' % (why, kind, 'records' if records else 'review'))

    def test_a_note_or_a_pack_item_says_what_approving_lets_in(self):
        self.check(plan_item('merge', 'plan', True, notes=2), 'notes')
        self.check(plan_item('merge', 'plan', True, pack='skills: 1'), 'pack')
        self.assertIn('server', pagewords.PACK_PROVED)

    def test_every_sentence_has_a_core_item_and_every_item_has_a_sentence(self):
        self.assertEqual(set(pagewords.PLAN_SENTENCE), {'merge', 'questions', 'held'})
        offered = {
            v
            for st in ({}, {'parked_why': 'plan'}, {'parked_why': 'wait'}, {'parked_why': 'dropped_dep'})
            for v in flow.allowed_choices(st, {'approval_source': 'records'})
        } | {'accept'}
        self.assertEqual(set(pagewords.CHOICE_WORDS), offered)

    def test_the_approved_sentence_stands_under_the_one_value_that_takes_it_back(self):
        self.assertRegex(pagewords.APPROVED_SENTENCE, SAYS['hold'])
        self.assertNotRegex(pagewords.APPROVED_SENTENCE.replace('You approved', ''), SAYS['approve'])


if __name__ == '__main__':
    unittest.main()
