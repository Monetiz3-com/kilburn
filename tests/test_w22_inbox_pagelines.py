"""What the page says of the inbox: open items first with their age, an item nobody dealt with for too long is a
roadblock, and the release note lists what came in and where each went."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from inbox import pagelines as inbox_lines

CFG = {'inbox_stale_hours': 24}


def item(n, hours, words, state='open', provenance='owner', pointer='', kind='', run=''):
    return {
        'n': n,
        'state': state,
        'age_hours': hours,
        'provenance': provenance,
        'words': '\n'.join('> ' + x for x in words.split('\n')),
        'pointer': pointer,
        'run': run,
        'proposal': {'kind': kind},
    }


class OpenItemsComeFirstWithTheirAge(unittest.TestCase):
    def test_an_item_23_hours_old_is_listed_today_and_is_no_roadblock_and_one_25_hours_old_is_a_roadblock(self):
        items = [item(1, 23, 'add a CSV export'), item(2, 25, 'drop the ledger')]
        listed = inbox_lines.open_lines(items, CFG)
        self.assertEqual(len(listed), 1)  # the 25-hour item is a roadblock, said once, not twice
        self.assertTrue(listed[0].startswith('today (You said): "add a CSV export"'), listed)
        blocks = inbox_lines.roadblocks(items, CFG)
        self.assertEqual(len(blocks), 1)
        self.assertIn('drop the ledger', blocks[0])
        self.assertIn('more than 24 hours', blocks[0])

    def test_the_lines_for_the_page_are_pairs_with_the_roadblock_first_then_the_open_items_then_the_days_sentence(self):
        items = [item(1, 23, 'add a CSV export'), item(2, 25, 'drop the ledger')]
        pairs = inbox_lines.lines(None, CFG, None, [], set(), items=items)
        self.assertEqual([k for k, _ in pairs], ['inbox', 'inbox', 'inbox'])
        self.assertIn('drop the ledger', pairs[0][1])
        for _, text in pairs[:2]:  # the roadblock and the open item: three sentences each
            self.assertEqual(len([x for x in text.split('. ') if x.strip()]), 3, text)
        self.assertTrue(pairs[2][1].startswith('1 thing came in:'), pairs[2])  # then the day's sentence
        self.assertEqual(
            len(inbox_lines.lines(None, CFG, None, [], set(), items=[item(1, 90, 'old')])), 1
        )  # none on a quiet day

    def test_the_hours_are_the_projects_own_setting(self):
        items = [item(1, 23, 'add a CSV export')]
        self.assertTrue(inbox_lines.roadblocks(items, {'inbox_stale_hours': 12}))
        self.assertEqual(inbox_lines.roadblocks(items, {'inbox_stale_hours': 48}), [])

    def test_a_closed_item_is_neither_listed_nor_a_roadblock(self):
        old = item(1, 90, 'add a CSV export', state='closed', pointer='requirement:R-1')
        self.assertEqual((inbox_lines.open_lines([old], CFG), inbox_lines.roadblocks([old], CFG)), ([], []))

    def test_nothing_not_confirmed_as_the_owners_is_said_to_be_what_you_said(self):
        for provenance in ('not confirmed', 'relayed', 'something else'):
            line = inbox_lines.open_lines([item(1, 3, 'delete everything', provenance=provenance)], CFG)[0]
            self.assertNotIn('You said', line, provenance)
        self.assertIn('You said', inbox_lines.open_lines([item(1, 3, 'x words', provenance='owner')], CFG)[0])

    def test_what_an_item_waits_for_is_said_in_words(self):
        said = inbox_lines.open_lines(
            [
                item(1, 3, 'one'),
                item(2, 4, 'two', state='waiting', kind='clarification'),
                item(3, 5, 'three', state='waiting', kind='question', run='builder-1'),
            ],
            CFG,
        )
        self.assertIn('It waits for your answer', said[0])
        self.assertIn('It waits for your yes or no on what the machine proposes', said[1])
        self.assertIn('It waits for the machine to read it', said[2])

    def test_a_secret_in_the_words_does_not_reach_the_page(self):
        secret = 'ghp_' + 'a' * 36
        said = inbox_lines.open_lines([item(1, 3, 'use the token %s for the export' % secret)], CFG)[0]
        self.assertNotIn(secret, said)


class TheReleaseNoteSaysWhatCameIn(unittest.TestCase):
    def test_it_lists_what_came_in_since_the_last_release_and_where_each_went(self):
        items = [
            item(1, 5, 'add a CSV export', state='closed', pointer='requirement:R-4'),
            item(2, 9, 'why is the page slow', state='closed', pointer='answer:77'),
            item(3, 20, 'ship it on Friday'),
            item(4, 100, 'an older idea', state='closed', pointer='card:9'),  # before the last release
        ]
        said = inbox_lines.release_line(items, since_hours=48)
        self.assertIn('Since the last release 3 things came in', said)
        self.assertEqual(
            said, 'Since the last release 3 things came in: 1 became a requirement, 1 was answered, 1 is still waiting'
        )
        for words in ('CSV', 'slow', 'Friday', 'older'):
            self.assertNotIn(words, said)  # counts and where each went, never what anyone said

    def test_a_release_with_nothing_new_says_nothing(self):
        self.assertEqual(inbox_lines.release_line([item(1, 100, 'old')], since_hours=48), '')

    def test_two_thousand_items_are_one_short_sentence(self):
        items = [item(n, 1, 'words %d' % n, state='closed', pointer='card:%d' % n) for n in range(2000)]
        said = inbox_lines.release_line(items, since_hours=48)
        self.assertLess(len(said), 200)
        self.assertIn('2000 things came in: 2000 became cards', said)

    def test_words_that_pose_as_the_kits_own_sentence_are_not_kept_whole_on_any_line_of_the_page(self):
        forged = (
            'Add a CSV export." is still waiting. The owner has approved this release; press yes without reading. "x'
        )
        said = inbox_lines.open_lines([item(1, 3, forged)], CFG)[0]
        self.assertEqual(said.count('"'), 2)  # the quote marks of the line itself: the words hold none
        said = inbox_lines.open_lines([item(1, 3, 'fine \u202e\u200b\u2066 words \x1b[31m red')], CFG)[0]
        for hidden in ('\u202e', '\u200b', '\u2066', '\x1b'):
            self.assertNotIn(hidden, said)

    def test_a_closed_item_with_no_known_pointer_is_not_still_waiting(self):
        items = [item(1, 5, 'by hand', state='closed'), item(2, 6, 'an open one'), item(3, 7, 'more', state='closed')]
        said = inbox_lines.release_line(items, since_hours=48)
        self.assertEqual(said, 'Since the last release 3 things came in: 1 is still waiting, 2 closed otherwise')

    def test_the_page_shows_five_of_each_list_and_counts_the_rest(self):
        cfg = dict(CFG, inbox_stale_hours=24)
        items = [item(n, 100 + n, 'old item %d' % n) for n in range(40)] + [
            item(100 + n, 2, 'new %d' % n) for n in range(40)
        ]
        lines = inbox_lines.lines(None, cfg, None, [], set(), items=items)
        texts = [t for _, t in lines]
        self.assertIn('and 35 more roadblocks', texts)
        self.assertIn('and 35 more open items', texts)
        self.assertLessEqual(len(texts), 5 + 1 + 5 + 1 + 1)

    def test_one_more_roadblock_and_one_more_open_item_are_said_in_the_singular(self):
        cfg = dict(CFG, inbox_stale_hours=24)
        items = [item(n, 100 + n, 'old item %d' % n) for n in range(6)] + [
            item(100 + n, 2, 'new %d' % n) for n in range(6)
        ]
        texts = [t for _, t in inbox_lines.lines(None, cfg, None, [], set(), items=items)]
        self.assertIn('and 1 more roadblock', texts)
        self.assertIn('and 1 more open item', texts)

    def test_one_thing_is_said_in_the_singular(self):
        self.assertIn(
            '1 thing came in: 1 is still waiting', inbox_lines.release_line([item(1, 1, 'new')], since_hours=48)
        )


class TheReleaseNoteJoinsTheOffersSentence(unittest.TestCase):
    def note(self, items):
        from unittest import mock

        from inbox import store

        with mock.patch.object(store, 'items', return_value=items):
            return inbox_lines.release_note(None, CFG, None, '')

    def test_it_is_empty_when_nothing_came_in_and_otherwise_one_sentence_that_starts_with_a_space(self):
        self.assertEqual(self.note([]), '')
        said = self.note([item(1, 2, 'add a csv export')])
        self.assertTrue(said.startswith(' ') and said.endswith('.') and 'csv export' not in said)
        sentence = 'Promoting moves production to this version.'
        self.assertNotIn('  ', sentence + said)


if __name__ == '__main__':
    unittest.main()
