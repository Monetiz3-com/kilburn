"""The name of a secret is a name: a capital-letter or hexadecimal key pasted in its place is refused, as set-up's
answer for a service reads it. Through the wizard's reader of the services answer."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard


class ANameIsNotAKey(unittest.TestCase):
    def read(self, secret):
        return wizard.parse_services('deploy|ships it|staging|%s' % secret)

    def test_a_key_in_capitals_or_hexadecimal_is_refused_and_a_real_name_is_kept(self):
        for pasted in (
            'A1B2C3D4E5F60718293A4B5C6D7E8F90A1B2C3D4',
            'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
            'GHP_' + 'A1B2C3D4E5' * 4,  # a token's prefix, an underscore and its body in capitals
        ):
            with self.subTest(pasted), self.assertRaises(ValueError) as said:
                self.read(pasted)
            self.assertIn('too long to be a name', str(said.exception))
            self.assertNotIn('looks like a secret value', str(said.exception))  # it is long, not known to be a value
            self.assertNotIn(pasted, str(said.exception))
        self.assertEqual(self.read('AWS_PROD_KEY')[0]['secret'], 'AWS_PROD_KEY')

    def test_a_known_shape_is_still_called_a_value_even_in_capitals(self):
        for pasted in ('AKIA' + 'IOSFODNN7EXAMPLE', 'NPM_' + 'A' * 36):
            with self.subTest(pasted), self.assertRaises(ValueError) as said:
                self.read(pasted)
            self.assertIn('looks like a secret value', str(said.exception))


if __name__ == '__main__':
    unittest.main()
