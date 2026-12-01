"""Where the kit itself needs openssl (checking the signature of an approval), `factory doctor` says plainly when it is
missing and what that stops, and a signed record is refused for that reason, not as a signature that does not match."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from sfk import approvals


class WithoutOpenssl(unittest.TestCase):
    def cfg(self):
        key = Path(tempfile.mkdtemp()) / 'owner.pub'
        key.write_text('not a real key: openssl is never reached\n')
        return dict(CFG, approval_public_key=str(key), checks_on='machine')

    def without(self):
        return mock.patch('shutil.which', lambda name, **kw: None if name == 'openssl' else '/bin/' + name)

    def test_doctor_says_what_is_missing_and_what_it_stops(self):
        out = []
        with self.without():
            self.assertEqual(setup.approval_lines(self.cfg(), out.append), 1)
        self.assertIn('PROBLEM openssl is not installed here: no signed approval can be checked', out[0])
        self.assertIn('none the owner gives is believed', out[0])

    def test_a_signed_record_is_refused_for_that_reason(self):
        with self.without():
            why = approvals.signature_problem({'sig': 'AAAA'}, self.cfg())
        self.assertIn('openssl is not installed here', why)

    def test_the_demo_refuses_in_plain_words_instead_of_crashing(self):
        from maintainers import demo

        from sfk.common import FactoryError

        with self.without(), self.assertRaises(FactoryError) as said:
            demo.run(out=lambda *_: None)
        self.assertIn('the demo needs openssl, which is not installed here', str(said.exception))

    def test_where_openssl_is_installed_the_line_is_not_there(self):
        with mock.patch('shutil.which', lambda name, **kw: '/bin/' + name):
            self.assertNotIn('openssl', approvals.key_problem(self.cfg()))


if __name__ == '__main__':
    unittest.main()
