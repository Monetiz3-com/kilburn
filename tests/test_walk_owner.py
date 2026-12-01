"""The step every demo walk ends with refuses the two forgeries of a signed project, and fails when the check of
the owner's mark or of the signature is taken away. It runs against a small signed project, not a whole walk."""

import base64
import subprocess
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import walk_owner

from helpers import need_openssl
from sfk import approvals


class TheForgeriesOfASignedProject(unittest.TestCase):
    def setUp(self):
        need_openssl()
        tmp = Path(tempfile.mkdtemp())
        key, pub = tmp / 'owner.pem', tmp / 'owner.pub'
        run = dict(check=True, capture_output=True)
        subprocess.run(
            ['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', key], **run
        )
        subprocess.run(['openssl', 'pkey', '-in', key, '-pubout', '-out', pub], **run)
        self.cfg = {'approval_store': str(tmp / 'records'), 'approval_public_key': str(pub), 'owners': ['olive']}

        def sign(message):
            out = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', str(key)], input=message, **run).stdout
            return base64.b64encode(out).decode()

        self.walk = types.SimpleNamespace(p=types.SimpleNamespace(cfg=lambda: self.cfg, root=tmp), sign=sign)
        self.step = walk_owner.a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused

    def test_both_forgeries_are_refused_under_the_real_checks_and_leave_no_record(self):
        with _paths.real_owner_checks():
            self.step(self.walk)
        self.assertEqual(list(Path(self.cfg['approval_store']).glob('*.json')), [])

    def test_a_mark_check_that_lets_a_marked_record_pass_fails_the_step(self):
        with _paths.real_owner_checks(), mock.patch.object(approvals, 'mark_problem', lambda *a: ''):
            with self.assertRaises(AssertionError) as why:
                self.step(self.walk)
        self.assertIn('a signed record with a mark was not refused', str(why.exception))

    def test_a_signature_check_that_lets_an_unsigned_record_pass_fails_the_step(self):
        with _paths.real_owner_checks(), mock.patch.object(approvals, 'signature_problem', lambda *a: ''):
            with self.assertRaises(AssertionError) as why:
                self.step(self.walk)
        self.assertIn('a record nobody signed was not refused', str(why.exception))


if __name__ == '__main__':
    unittest.main()
