"""The owner's rule for a clean go-ahead round is said in the same words wherever a reader is told when a round counts.

The ledger records the rule as the owner gave it (a round is clean when it finds nothing serious and nothing medium;
what it finds of low risk is listed and fixed later). The README's project status, the FAQ and the publishing guide
each carry the one sentence below, with the date of the owner's decision, so none of them keeps an older rule. A
page joins `PAGES` when it starts to say when a round counts."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SENTENCE = (
    'a go-ahead round is clean when it finds nothing serious and nothing medium; low-risk findings are kept in the '
    "ledger and fixed later (the owner's decision of 27 november 2026)."
)
PAGES = ['README.md', 'docs/FAQ.md', 'docs/PUBLISHING.md']


def joined(rel):
    return ' '.join((ROOT / rel).read_text().split()).lower()


class TheFinishRule(unittest.TestCase):
    def test_the_ledger_records_the_rule(self):
        ledger = joined('docs/program/BUILD-LEDGER.md')
        self.assertIn('a round is clean when it finds nothing serious and nothing medium', ledger)
        self.assertIn('low-risk findings kept for later', ledger)

    def test_every_page_that_says_when_a_round_counts_carries_the_sentence(self):
        for rel in PAGES:
            self.assertIn(SENTENCE, joined(rel), rel)

    def test_the_sentence_without_its_date_is_not_the_sentence(self):
        undated = SENTENCE.split(' (the owner')[0] + '.'
        self.assertNotIn(SENTENCE, undated)


if __name__ == '__main__':
    unittest.main()
