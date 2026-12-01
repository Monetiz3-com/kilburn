"""The label and the freshness words every printing of the analysis carries (the label is not shortened)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import words


class TheLabelAndTheFreshnessWords(unittest.TestCase):
    def test_a_fresh_paragraph_carries_the_label_the_age_and_its_text(self):
        got = words.labelled('Billing posts entries.', 'a' * 40, 3, True)
        self.assertIn('Written by a model from commit aaaaaaaaaaaa; orientation, not evidence;', got)
        self.assertIn('the quoted lines are what to check', got)
        self.assertIn('written at aaaaaaaaaaaa, 3 landings ago', got)
        self.assertTrue(got.endswith('Billing posts entries.'))

    def test_a_stale_paragraph_is_given_by_the_words_alone_never_its_text(self):
        got = words.labelled('Billing posts entries.', 'a' * 40, 3, False)
        self.assertIn('stale: the files it describes changed since', got)
        self.assertNotIn('Billing posts entries.', got)
        self.assertNotIn('landings ago', got)  # no age that could be taken for a recent one

    def test_one_landing_is_singular(self):
        self.assertEqual(words.freshness('b' * 40, 1, True), 'written at bbbbbbbbbbbb, 1 landing ago')


if __name__ == '__main__':
    unittest.main()
