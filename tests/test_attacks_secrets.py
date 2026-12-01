"""The built-in secret scan catches the four common shapes a cloud
key, a password in JSON, a signed web token and a plain `api_key = "..."`, in a file, in a diff and in a card title,
and does not catch their near misses. Each secret is put together here from pieces, so this file holds none."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_page
from onboarding import setup

from sfk import leaks

pieces = ''.join
SHAPES = {
    'a cloud API key': 'GOOGLE_KEY = "%s"' % pieces(['AI', 'za', 'Sy', 'A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q']),
    'a password in JSON': '{"db": {"pass' + 'word": "hunter2-longer-than-eight"}}',
    'a signed web token': 'Authorization: Bearer %s'
    % '.'.join(['ey' + 'JhbGciOiJIUzI1NiJ9', 'ey' + 'JzdWIiOiIxMjM0NTY3ODkwIn0', 'SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV']),
    'a passphrase in JSON': '{"pass' + 'word": "correct-horse-battery-staple"}',
    'a long client secret with no digit': '{"client_' + 'sec' + 'ret": "averylong' + 'secretvaluewithnodigits"}',
    'a plain key assignment': 'api' + '_key = "q8W3e9R2t7Y1u6I4o5P0"',
}
NEAR_MISSES = {
    'a key read from the environment': 'api' + '_key = os.environ["SERVICE_KEY"]',
    'an empty password': '{"pass' + 'word": ""}',
    'a placeholder': 'api' + '_key = "<put your key here>"',
    'a short value': 'api' + '_key = "abc"',
    'a field name only': 'the pass' + 'word field is required',
    'a token-like word': 'the ey' + 'J prefix marks a header',
    'a short word as a password': '{"pass' + 'word": "swordfish"}',
    'a name in capitals': 'secret' + ' = "AWS_PRODUCTION_KEY_NAME"',
    'a type annotation': 'pass' + 'word: str = field(repr=False)',
}


class Shapes(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def in_a_file(self, text):
        f = self.tmp / 'conf.txt'
        f.write_text(text + '\n')
        with mock.patch.object(leaks, 'engine', lambda cfg=None, owner=False: 'builtin'):
            return leaks.scan_paths([f], self.tmp, [])

    def in_a_diff(self, text):
        repo = Path(tempfile.mkdtemp(dir=self.tmp))

        def g(*a):
            subprocess.run(['git', '-C', str(repo), *a], check=True, capture_output=True)

        g('init', '-q', '-b', 'main')
        g('config', 'user.email', 'a@b.c')
        g('config', 'user.name', 'a')
        (repo / 'a.txt').write_text('x\n')
        g('add', '.')
        g('commit', '-qm', 'base')
        (repo / 'conf.txt').write_text(text + '\n')
        g('add', '.')
        g('commit', '-qm', 'change')
        with mock.patch.object(leaks, 'engine', lambda cfg=None, owner=False: 'builtin'):
            return leaks.scan_diff('HEAD~1', 'HEAD', repo)[1]

    def in_a_card_title(self, text):
        return leaks.safe(text, markup=False)  # the scanner's reading; markup is made harmless apart (test_w13_page)

    def test_each_shape_is_caught_in_a_file_in_a_diff_and_in_a_card_title(self):
        for name, text in SHAPES.items():
            self.assertTrue(self.in_a_file(text), 'file: ' + name)
            self.assertTrue(self.in_a_diff(text), 'diff: ' + name)
            self.assertEqual(self.in_a_card_title(text), '(withheld: names or paths)', 'title: ' + name)

    def test_the_near_misses_are_not_caught(self):
        for name, text in NEAR_MISSES.items():
            self.assertEqual(self.in_a_file(text), {}, 'file: ' + name)
            self.assertEqual(self.in_a_card_title(text), text, 'title: ' + name)

    def test_this_file_holds_no_secret_of_its_own(self):
        with mock.patch.object(leaks, 'engine', lambda cfg=None, owner=False: 'builtin'):
            self.assertEqual(leaks.scan_paths([Path(__file__)], self.tmp, []), {})


class DoctorSaysWhichScanner(unittest.TestCase):
    def lines(self, with_gitleaks, machine):
        out = []
        cfg = {'checks_on': 'machine' if machine else 'runner'}
        with (
            mock.patch.dict(os.environ, {'PATH': '/usr/bin:/bin'}),
            mock.patch.object(
                setup.shutil, 'which', lambda n: '/bin/gitleaks' if with_gitleaks and n == 'gitleaks' else None
            ),
        ):
            out.append(setup.scanner_line(cfg))
        return out

    def test_the_built_in_scan_on_the_machine_is_a_note_that_recommends_the_outside_scanner(self):
        line = self.lines(False, machine=True)[0]
        self.assertTrue(line.startswith('NOTE'), line)
        self.assertIn('gitleaks', line)

    def test_the_built_in_scan_on_the_owners_computer_is_information(self):
        self.assertTrue(self.lines(False, machine=False)[0].startswith('info'))

    def test_an_installed_outside_scanner_is_said_to_be_in_use(self):
        self.assertIn('gitleaks', self.lines(True, machine=True)[0])
        self.assertTrue(self.lines(True, machine=True)[0].startswith('ok'))


del test_page

if __name__ == '__main__':
    unittest.main()
