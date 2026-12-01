"""The report after set-up, in plain words, from the store's numbers: a real project and map, records planted in
the store, no model run. The kept paragraph beside the dropped one, the numbers equal to the store's, and nothing at all
when the owner pressed Enter (no analysis)."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import ask, report, store, words
from codemap_helpers import Repo, many


class Report(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        files = {**many('billing', 40, 'x = 1\n' * 30), **many('shipping', 40, 'y = 2\n' * 30)}
        files.update(many('web', 40, 'z = 3\n' * 30))
        files['web/f000.py'] += 'import billing.f001\n'
        self.r.commit(files)
        self.head = self.r.git('rev-parse', 'HEAD')

    def paragraph(self, text, path, verdict='checked', checker=None, commit=None):
        blob = store.blobs(self.r.root, 'HEAD')[path]
        return {
            'text': text,
            'files': [{'path': path, 'blob': blob}],
            'commit': commit or self.head,
            'quotes': [{'path': path, 'quote': 'x = 1'}],
            'writer': {'tool': 'writer-tool'},
            'checker': checker if checker is not None else {'tool': 'checker-tool'},
            'verdict': verdict,
        }

    def plant(self, area, paragraphs, dropped=()):
        store.write(
            self.r.root, area, {'area': area, 'commit': self.head, 'paragraphs': paragraphs, 'dropped': list(dropped)}
        )

    def report(self, **cfg):
        return report.report(self.r.root, 'HEAD', dict({'analysis': 'on', 'agent_timeout_minutes': 30}, **cfg))

    def test_the_numbers_are_the_stores_and_the_map_s(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        self.plant('web', [self.paragraph('The web area renders pages.', 'web/f001.py')])
        text = '\n'.join(self.report())
        state = store.status(self.r.root, 'HEAD', ['billing', 'shipping', 'web'])
        self.assertIn('I read your code: 3 areas and about 3,700 lines, and 100% of the imports followed.', text)
        self.assertIn('I described %d of the 3 areas (%d paragraphs, %d still up to date, %d out of date).' % (
            state['described'], state['paragraphs'], state['fresh'], state['stale']), text)  # fmt: skip
        self.assertIn('writer-tool wrote them. checker-tool checked them.', text)
        self.assertIn(
            'To describe the other 1 area: up to 2 more runs; a run is stopped at its time limit, so at most 1 hour.',
            text,
        )

    def test_a_kept_paragraph_is_shown_beside_a_dropped_one_with_the_reason_and_both_carry_the_label(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        self.plant(
            'shipping',
            [],
            dropped=[{'text': 'Shipping prints labels in colour.', 'reason': 'the line quoted is not in that file'}],
        )
        text = '\n'.join(self.report())
        self.assertIn('Kept (billing): ' + words.LABEL % self.head[:12], text)
        self.assertIn('Billing posts entries.', text)
        self.assertIn('[billing/f001.py: x = 1]', text)
        self.assertIn('Dropped (shipping): ' + words.LABEL % self.head[:12], text)
        self.assertIn('Shipping prints labels in colour. (the line quoted is not in that file)', text)
        self.assertIn('The checker dropped 1 paragraph because their quoted lines did not support them.', text)
        self.assertIn('nothing that decides a merge reads them', text)

    def test_when_nothing_was_dropped_it_says_so_and_shows_a_labelled_made_up_example(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        text = '\n'.join(self.report())
        self.assertIn('The checker has dropped none so far.', text)
        self.assertIn(
            'a paragraph made up for this report (it is not from your code, and nothing of yours was dropped)', text
        )
        self.assertIn(report.SEEDED[0], text)
        self.assertIn(report.SEEDED[1], text)

    def test_a_stale_paragraph_is_never_the_kept_example_and_its_text_is_not_printed(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        self.r.commit({'billing/f001.py': 'x = 1\nchanged = 2\n'})
        text = '\n'.join(self.report())
        self.assertNotIn('Billing posts entries.', text)
        self.assertNotIn('Kept (', text)
        self.assertIn('1 out of date', text)

    def test_the_freshness_words_say_how_many_landings_ago(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        self.r.commit({'README.md': 'a change that touches no listed file\n'})
        self.assertIn('written at %s, 1 landing ago' % self.head[:12], '\n'.join(self.report()))

    def test_checking_by_the_same_family_is_said(self):
        self.plant(
            'billing',
            [self.paragraph('Billing posts entries.', 'billing/f001.py', 'same family', {'same_family': True})],
        )
        self.assertIn('The same tool checked them as wrote them, so the checking is weaker', '\n'.join(self.report()))

    def test_pressing_enter_gives_no_analysis_and_no_report_and_the_map_is_not_even_asked(self):
        self.plant('billing', [self.paragraph('Billing posts entries.', 'billing/f001.py')])
        with mock.patch.object(report.builder, 'ensure', side_effect=AssertionError('asked')):
            for cfg in ({}, {'analysis': 'off'}, {'analysis': ''}):
                self.assertEqual(report.report(self.r.root, 'HEAD', cfg), [])

    def test_no_model_is_run_and_every_text_printed_goes_through_one_line_of_words(self):
        self.plant('billing', [self.paragraph('Billing posts\nentries.\x00 `now`', 'billing/f001.py')])
        text = '\n'.join(self.report())
        self.assertIn('Billing posts?entries.? ?now?', text)  # nothing outside printable ASCII, no backtick, one line
        self.assertNotIn('\x00', text)
        self.assertNotIn('`', text)
        self.assertTrue(hasattr(ask, 'data'))  # the same safe-line rule as `map ask`


if __name__ == '__main__':
    unittest.main()
