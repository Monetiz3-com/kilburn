"""An inbox item that arrives while cards are being built: the page says which cards a proposal would hold and which
carry on (the same as `change impact` says), and two items that disagree are shown side by side, never merged or
picked."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_change_path as tcp
from inbox import arrival
from inbox import pagelines as inbox_lines

from sfk import inboxrules as rules
from sfk import plan


def proposal(kind='clarification', reqs=('R-2',), text='an export of 20,000 rows', hash_='h1', conflicts=()):
    return {'kind': kind, 'reqs': list(reqs), 'text': text, 'hash': hash_, 'conflicts': list(conflicts)}


def item(n, said, prop=None, state='waiting'):
    return {'n': n, 'state': state, 'age_hours': 2, 'provenance': 'owner', 'words': '> ' + said, 'proposal': prop or {}}


class CardsHeld(tcp.Repo):
    def cards(self):
        self.repo()
        gh = tcp.FakeGitHub()
        for key, n in (('wave-1/A', 11), ('wave-1/B', 12), ('wave-1/C', 13)):
            gh.add_issue(n, '## Goal\nx\n\nWave task: %s\n' % key, labels=('factory',), title='Card')
        return gh

    def test_a_proposal_for_a_requirement_one_running_card_serves_holds_that_card_and_no_other(self):
        gh = self.cards()
        held, carry = arrival.cards(gh, self.cfg, self.root, ['R-2'])
        self.assertEqual((held, sorted(carry.values())), ({'wave-1/B': 12}, [11, 13]))
        said = arrival.says(gh, self.cfg, self.root, item(5, 'more rows', proposal()))
        self.assertEqual(
            said,
            'Card #12 builds R-2 and may need its spec looked at again; cards #11, #13 would carry on',
        )

    def test_it_is_the_same_set_change_impact_names(self):
        gh = self.cards()
        self.edit_prd(
            'R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows'
        )  # the change, as a plan would hold it
        lines = plan.impact(self.root, self.cfg, gh, out=lambda *_: None)
        named = sorted(int(n) for x in lines if x.startswith('  task') for n in re.findall(r'open card #(\d+)', x))
        held, _ = arrival.cards(gh, self.cfg, self.root, ['R-2'])
        self.assertEqual((named, sorted(held.values())), ([12], [12]))

    def test_a_requirement_no_card_builds_holds_nothing(self):
        gh = self.cards()
        said = arrival.says(gh, self.cfg, self.root, item(5, 'a new idea', proposal(reqs=['R-9'])))
        self.assertTrue(said.startswith('No card is building R-9, so none would stop'), said)

    def test_a_question_or_a_closed_item_says_nothing_about_cards(self):
        gh = self.cards()
        self.assertEqual(arrival.says(gh, self.cfg, self.root, item(5, 'why?', proposal(kind='question'))), '')
        self.assertEqual(arrival.says(gh, self.cfg, self.root, item(5, 'x', proposal(), state='closed')), '')


class ItemsThatDisagree(tcp.Repo):
    def pair(self, **b):
        self.repo()
        return [
            item(5, 'make the export 20,000 rows', proposal(hash_='h1')),
            item(6, 'make the export 5,000 rows', proposal(hash_='h2', **b)),
        ]

    def test_two_items_that_propose_different_things_for_one_requirement_are_shown_together(self):
        items = self.pair()
        found = arrival.disagreements(self.cfg, self.root, items, inbox_lines.excerpt)
        self.assertEqual([(k, n) for k, n, _ in found], [('items', (5, 6))])
        self.assertIn('"make the export 20,000 rows" and "make the export 5,000 rows"', found[0][2])
        self.assertIn('I changed nothing and I closed neither', found[0][2])

    def test_the_same_proposal_twice_or_different_requirements_do_not_disagree(self):
        self.repo()
        same = [item(5, 'a', proposal(hash_='h1')), item(6, 'b', proposal(hash_='h1'))]
        other = [item(5, 'a', proposal(hash_='h1')), item(6, 'b', proposal(reqs=['R-1'], hash_='h2'))]
        for items in (same, other):
            self.assertEqual(arrival.disagreements(self.cfg, self.root, items, inbox_lines.excerpt), [])

    def test_an_item_against_a_requirement_is_shown_beside_what_the_plan_says(self):
        self.repo()
        items = [item(5, 'drop the CSV export', proposal(reqs=['R-1'], conflicts=['R-1']))]
        found = arrival.disagreements(self.cfg, self.root, items, inbox_lines.excerpt)
        self.assertEqual([(k, n) for k, n, _ in found], [('plan', (5,))])
        self.assertIn(
            '"drop the CSV export" does not agree with R-1 in your plan: "- R-1: a user can export a report as CSV"',
            found[0][2],
        )

    def test_a_closed_item_disagrees_with_nobody_so_dropping_one_frees_the_other(self):
        items = self.pair()
        self.assertTrue(rules.tangled(self.cfg, self.root, items, items[1]))
        items[0]['state'] = 'closed'
        self.assertFalse(rules.tangled(self.cfg, self.root, items, items[1]))


if __name__ == '__main__':
    unittest.main()
