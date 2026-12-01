"""The times given for the demo and the fast set are ranges, say what they were measured on, and agree at every place
they are stated."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEMO = 'five minutes, up to about eight on a busy machine'
FAST = 'twelve to eighteen minutes'
# page: (how many times it states the demo's range, how many times it states the fast set's)
PAGES = {
    'README.md': (2, 1),
    'CONTRIBUTING.md': (1, 2),
    'docs/QUICKSTART.md': (1, 0),
    'docs/FIRST_HOUR.md': (1, 0),
    'docs/REAL-RUN.md': (1, 0),
}


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class TheStatedTimesAreRangesWithTheirMeasure(unittest.TestCase):
    def test_each_page_states_each_range_every_time_it_gives_one(self):
        for rel, (demo, fast) in PAGES.items():
            text = flat(rel)
            self.assertEqual(text.count(DEMO), demo, rel)
            self.assertEqual(text.count(FAST), fast, rel)
            for old in ('three to five minutes', 'ten to fifteen minutes', 'seven minutes', 'a few minutes to'):
                self.assertNotIn(old, text, rel)

    def test_no_page_gives_the_demo_or_the_fast_set_another_time(self):
        for rel in PAGES:
            text = flat(rel)
            self.assertNotIn('demo in a few minutes', text, rel)
            self.assertNotIn('walks the whole flow in a few minutes', text, rel)

    def test_the_front_pages_say_what_the_times_were_measured_on(self):
        for rel in ('README.md', 'CONTRIBUTING.md'):
            self.assertIn('Measured on four-core Linux machines in November 2026; yours will differ', flat(rel), rel)
            self.assertIn('`main` fetched', flat(rel), rel)
        self.assertIn('measured on four-core Linux machines in November 2026', flat('docs/QUICKSTART.md'))
        self.assertIn('measured on four-core Linux machines in November 2026', flat('docs/FIRST_HOUR.md'))
        self.assertIn('we have not measured this on a real first day', flat('docs/FIRST_HOUR.md'))


if __name__ == '__main__':
    unittest.main()
