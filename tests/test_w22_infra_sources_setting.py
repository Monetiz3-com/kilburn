"""The owner's list of provider sources (`infra_allowed_sources`): a list of text passes, anything else is refused in
words (by the kind check every setting has), through the one check every command runs before it starts
(`factory.ready`)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_w22_infra_settings import refused


class Sources(unittest.TestCase):
    def test_a_list_of_sources_and_no_list_pass(self):
        self.assertEqual(refused(infra_allowed_sources=['hashicorp/random', 'acme/extra']), '')
        self.assertEqual(refused(), '')

    def test_anything_but_a_list_of_text_is_refused_in_words(self):
        for bad in ('hashicorp/aws', ['ok', 3], {'a': 1}):
            with self.subTest(bad):
                self.assertIn('infra_allowed_sources must be a list of its kind', refused(infra_allowed_sources=bad))


if __name__ == '__main__':
    unittest.main()
