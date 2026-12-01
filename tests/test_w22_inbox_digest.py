"""The owner's digest on the page: the day's one sentence is the store's own counts (counted by hand here), there is
none on a day nothing came in, and it is said in plain words. Through the inbox's page lines over the store's real
rows."""

import copy
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from inbox import pagelines, store

from fake import CFG, FakeGitHub


class TheDigestOnThePage(unittest.TestCase):
    def setUp(self):
        self.gh, self.root = FakeGitHub(), Path(tempfile.mkdtemp())
        self.cfg = copy.deepcopy(CFG)
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger='bot-merge')
        self.gh.me = 'bot-merge'  # the machine's own account writes the marks that decide
        self.cfg['inbox_stale_hours'] = 24
        self.said = [store.write(self.gh, self.cfg, 'Thing %d.' % i, 'a person') for i in range(4)]
        for n, pointer in zip(self.said, ('requirement:R-41', 'card:12', 'answer:1000')):
            store.close_with(self.gh, n, pointer)  # three went somewhere; the fourth is still being looked at
        self.made = datetime.strptime(self.gh.issues_all(store.LABEL)[0]['created_at'], '%Y-%m-%dT%H:%M:%SZ')

    def lines(self, hours_later):
        later = (self.made + timedelta(hours=hours_later)).replace(tzinfo=timezone.utc)
        with mock.patch.object(store, 'now', lambda: later):
            return pagelines.lines(self.gh, self.cfg, self.root, [], set())

    def test_the_sentence_is_the_stores_counts_and_is_said_in_plain_words(self):
        got = [text for kind, text in self.lines(2) if 'came in' in text]
        self.assertEqual(
            got, ['4 things came in: 1 answered, 1 became requirement R-41, 1 became card #12, 1 being looked at']
        )  # four items said, counted by hand; each of the three that went somewhere is said where it went
        self.assertNotRegex(got[0], r'inbox/|pointer|<|>|`')  # no mark, no technical word

    def test_a_day_nothing_came_in_has_no_sentence(self):
        self.assertEqual([text for kind, text in self.lines(30) if 'came in' in text], [])  # all older than a day

    def test_two_thousand_items_are_a_short_sentence_that_lists_five_and_counts_the_rest(self):
        from inbox import digest

        rows = [{'age_hours': 1, 'state': 'closed', 'pointer': 'requirement:R-%d' % n} for n in range(1000)]
        rows += [{'age_hours': 1, 'state': 'closed', 'pointer': 'card:%d' % n} for n in range(1000)]
        said = digest.sentence(rows)
        self.assertLess(len(said), 500)
        self.assertIn('and 995 more became requirements', said)
        self.assertIn('and 995 more became cards', said)

    def test_one_more_is_said_in_the_singular_and_the_five_newest_are_shown_by_number(self):
        from inbox import digest

        rows = [{'age_hours': 1, 'state': 'closed', 'pointer': 'card:%d' % n} for n in range(12)]
        said = digest.sentence(rows)
        self.assertEqual(said.count('1 became card #'), 5)
        for newest in (11, 10, 9, 8, 7):
            self.assertIn('1 became card #%d' % newest, said)  # the five highest, not 0, 1, 10, 11, 2
        self.assertNotIn('card #0', said)
        self.assertIn('and 7 more became cards', said)
        six = [{'age_hours': 1, 'state': 'closed', 'pointer': 'requirement:R-%d' % n} for n in range(6)]
        self.assertIn('and 1 more became a requirement', digest.sentence(six))
        self.assertIn('1 became requirement R-5', digest.sentence(six))

    def test_a_pointer_that_starts_with_the_word_for_dropped_is_read_alike_by_the_digest_and_the_release_note(self):
        from inbox import digest, pagelines

        rows = [
            {'age_hours': 1, 'state': 'closed', 'pointer': p, 'n': i}
            for i, p in enumerate(('dropped', 'dropped-by-hand'))
        ]
        self.assertEqual(digest.sentence(rows), '2 things came in: 2 dropped')
        self.assertIn('2 were dropped by you', pagelines.release_line(rows, since_hours=48))

    def test_an_item_that_waits_for_the_owner_is_said_to_wait_and_a_closed_one_with_no_pointer_is_not_being_looked_at(
        self,
    ):
        from inbox import digest

        rows = [
            {'age_hours': 1, 'state': 'waiting', 'pointer': ''},
            {'age_hours': 2, 'state': 'open', 'pointer': ''},
            {'age_hours': 3, 'state': 'closed', 'pointer': ''},
            {'age_hours': 4, 'state': 'closed', 'pointer': 'dropped'},
        ]
        self.assertEqual(
            digest.sentence(rows),
            '4 things came in: 1 waiting for you, 1 dropped, 1 being looked at, 1 closed',
        )
        self.assertEqual(digest.sentence(rows[2:3]), '1 thing came in: 1 closed')


if __name__ == '__main__':
    unittest.main()
