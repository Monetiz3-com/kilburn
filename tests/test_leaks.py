import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import fake_bin
from sfk import leaks
from sfk.common import FactoryError

GITLEAKS = r"""
src=""; out=""
while [ $# -gt 0 ]; do case "$1" in --source) src="$2"; shift;; --report-path) out="$2"; shift;; esac; shift; done
f=$(grep -rl "TOKEN-FOR-TEST" "$src" | head -1)
if [ -n "$f" ]; then printf '[{"File":"%s","RuleID":"generic-api-key"}]' "$f" > "$out"; else printf '[]' > "$out"; fi
"""


class Leaks(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        p = mock.patch.dict(
            os.environ,
            {
                'FACTORY_SCAN_NO_LOCAL': '1',
                'FACTORY_LEAK_TERMS': 'Zorbinski',
                'PATH': '/usr/bin:/bin',
                'FACTORY_ROOT': str(self.tmp),
            },
        )
        p.start()
        self.addCleanup(p.stop)

    def test_privacy_patterns_and_names(self):
        text = (
            'by Zorbinski at /' + 'Users/zz/x on build' + '.local mail a.b' + '@example.com ok@users.noreply.github.com'
        )
        kinds = sorted(k for k, _ in leaks.scan_text(text, leaks.terms(self.tmp), 'none'))
        self.assertEqual(kinds, ['email', 'host', 'name', 'path'])

    def test_builtin_fallback_and_gitleaks_when_installed(self):
        self.assertEqual(leaks.engine(), 'builtin')
        self.assertTrue(leaks.scan_text('pass' + 'word = hunter22', [], 'builtin'))
        os.environ['PATH'] = fake_bin(tempfile.mkdtemp(), 'gitleaks', GITLEAKS) + ':/usr/bin:/bin'
        self.assertEqual(leaks.engine(), 'gitleaks')
        (self.tmp / 'a.txt').write_text('k = TOKEN-FOR-TEST\n')
        (self.tmp / 'b.txt').write_text('fine\n')
        found = leaks.scan_paths([self.tmp], self.tmp)
        self.assertEqual({Path(k).name: v for k, v in found.items()}, {'a.txt': [('secret', 'generic-api-key')]})

    def test_required_gitleaks_missing_refuses(self):
        (self.tmp / '.factory').mkdir()
        (self.tmp / '.factory' / 'config.json').write_text('{"secret_scanner": "gitleaks"}')
        with self.assertRaises(FactoryError):
            leaks.engine()

    def test_local_evidence_is_found_and_shared_evidence_is_not(self):
        local = [
            '/tmp/run/out.log',
            '/private/tmp/x/receipt.txt',
            '/private/var/folders/ab/T/a.json',
            '/var/folders/ab/T/a.json',
            '/' + 'Users/someone/notes.md',
            '/' + 'home/someone/x',
            'file:///srv/x',
            '~/scratch/result.md',
            'C:' + '\\Work\\x.txt',
            'C:/Work/x.txt',
            '/var/tmp/run/result.txt',
        ]
        for ref in local:
            with self.subTest(ref=ref):
                self.assertEqual(leaks.local_refs('evidence: %s (see it)' % ref), [ref])
        shared = [
            'docs/tasks/T1/contract.md@0a1b2c3',
            'https://github.com/o/r/actions/runs/123',
            'https://github.com/o/r/blob/main/tmp/x.md',
            'src/tmp/x.py',
        ]
        for ref in shared:
            with self.subTest(ref=ref):
                self.assertEqual(leaks.local_refs('evidence: ' + ref), [])
        self.assertEqual(leaks.local_refs('<!-- /tmp/hidden -->'), ['/tmp/hidden'])  # a comment hides nothing

    def test_a_change_adding_local_evidence_to_prose_fails_the_scan(self):
        from repo_helpers import git_ as hgit

        hgit(self.tmp, 'init', '-q', '-b', 'main')
        (self.tmp / 'a.py').write_text('x = 1\n')
        hgit(self.tmp, 'add', '.')
        hgit(self.tmp, 'commit', '-qm', 'base')
        (self.tmp / 'a.py').write_text('x = 1\nTMP = "/tmp/build"\n')  # code may name a temp folder
        (self.tmp / 'HANDOFF.md').write_text('Proof: /tmp/run/result.txt\n')
        (self.tmp / 'r\u00e9sultat.md').write_text('Proof: /tmp/run/quoted.txt\n')  # git quotes this file name
        (self.tmp / 'notes.md').write_text('++ Results\nProof: /tmp/run/after-header.txt\n')  # shows as "+++ Results"
        hgit(self.tmp, 'add', '.')
        hgit(self.tmp, 'commit', '-qm', 'change')
        status, hits = leaks.scan_diff('HEAD~1', 'HEAD', self.tmp)
        self.assertEqual(status, 'scanned')
        self.assertEqual(
            sorted(hits),
            [('local', '/tmp/run/' + x) for x in ('after-header.txt', 'quoted.txt', 'result.txt')],
        )

    def test_a_file_marked_no_diff_in_the_attributes_is_scanned_like_any_other(self):
        """`src/*.txt -diff` makes git print "Binary files differ" instead of the lines: a token added there was not
        read. The scan reads every added line however the project marks the file."""
        from repo_helpers import git_ as hgit

        hgit(self.tmp, 'init', '-q', '-b', 'main')
        (self.tmp / 'src').mkdir()
        (self.tmp / '.gitattributes').write_text('src/*.txt -diff\nsrc/*.dat binary\n')
        (self.tmp / 'src' / 'notes.txt').write_text('first\n')
        hgit(self.tmp, 'add', '.')
        hgit(self.tmp, 'commit', '-qm', 'base')
        token = 'gh' + 'p_' + 'A1b2' * 9
        (self.tmp / 'src' / 'notes.txt').write_text('first\ntoken: %s\n' % token)
        (self.tmp / 'src' / 'blob.dat').write_text('also: %s\n' % token)
        hgit(self.tmp, 'add', '.')
        hgit(self.tmp, 'commit', '-qm', 'change')
        for every in (False, True):
            with self.subTest(every=every):
                status, hits = leaks.scan_diff('HEAD~1', 'HEAD', self.tmp, every=every)
                self.assertEqual(status, 'scanned')
                self.assertEqual([k for k, _ in hits], ['secret', 'secret'])  # the text file and the one marked binary
        found, looked, _ = leaks.scan_history(str(self.tmp))
        self.assertTrue(found, 'the history scan read the added lines of a file marked -diff')

    def test_missing_path_refuses(self):
        with self.assertRaises(FactoryError):
            leaks.scan_paths([self.tmp / 'nope'], self.tmp)


if __name__ == '__main__':
    unittest.main()


class BuiltinKeyTypes(unittest.TestCase):
    """One hit per key type in a sample file; look-alikes stay clean. Samples are built at run time so
    this file never holds a key-shaped string."""

    SAMPLES = {
        'github classic': 'gh' + 'p_' + 'A1b2' * 9,
        'github fine-grained': 'github' + '_pat_' + '11ABCDEFG0' * 4,
        'anthropic': 'sk-' + 'ant-api03-' + 'x9Y8' * 8,
        'openai project': 'sk-' + 'proj-' + 'Q7w6' * 8,
        'aws key id': 'AK' + 'IA' + 'Z7XQ3MPL9WRT2BNC',
        'aws secret': 'aws_secret_' + 'access_key = ' + 'wJalrXUtnFEMI/K7MDENG/bPxRfiCY' + 'EXAMPLEKE1',
        'stripe live': 's' + 'k_live_' + '4eC39HqLyjWDarjtT1zdp7dc',
        'stripe restricted': 'r' + 'k_live_' + '4eC39HqLyjWDarjtT1zdp7dc',
        'private key': '-----BEGIN ' + 'OPENSSH PRIVATE KEY-----',
        'rsa key': '-----BEGIN ' + 'RSA PRIVATE KEY-----',
        'slack': 'xo' + 'xb-' + '1234567890-abcdefghij',
    }

    def test_one_hit_per_key_type(self):
        for name, sample in self.SAMPLES.items():
            hits = leaks.scan_text('x = %s\n' % sample, [], 'builtin')
            self.assertEqual([k for k, _ in hits], ['secret'], name)

    def test_one_file_holding_every_type_reports_each(self):
        d = Path(tempfile.mkdtemp())
        (d / 'sample.txt').write_text(''.join('%s\n' % s for s in self.SAMPLES.values()))
        with mock.patch.dict(
            os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'PATH': '/usr/bin:/bin', 'FACTORY_ROOT': str(d)}
        ):
            found = leaks.scan_paths([d], d)
        self.assertEqual(len(found[str(d / 'sample.txt')]), len(self.SAMPLES))

    def test_look_alikes_stay_clean(self):
        clean = 'ghp_short sk_test_ AKIA-not-a-key BEGIN PUBLIC KEY task_live_x'
        self.assertEqual(leaks.scan_text(clean, [], 'builtin'), [])


class NamedSecrets(unittest.TestCase):
    """H10: a secret under a longer name, in an environment line, or under a bare `token` is found by the built-in scan.
    Samples are built at run time so this file never holds one."""

    SAMPLES = {
        'a password field in json': '{"db_' + 'pass' + 'word": "Tr0ub4dor&3xx"}',
        'a pass line': 'DB_' + 'PASS' + '=Tr0ub4dor3xx',
        'a postgres password line': 'PG' + 'PASS' + 'WORD=hunter2hunter2',
        'a quoted postgres password line': 'export PG' + 'PASS' + 'WORD="s3cretvalue99"',
        'a token field in json': '{"to' + 'ken": "abc123def456ghi789"}',
        'a long passphrase without a digit': '{"db_' + 'pass' + 'word": "correcthorsebattery"}',
        'a yaml auth token': 'x-auth-' + 'to' + 'ken: 9f8e7d6c5b4a39281',
    }

    def test_each_named_secret_is_one_finding_through_a_file_scan(self):
        for name, sample in self.SAMPLES.items():
            with self.subTest(name):
                d = Path(tempfile.mkdtemp())
                (d / 'config.txt').write_text('x\n%s\ny\n' % sample)
                with mock.patch.dict(
                    os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'PATH': '/usr/bin:/bin', 'FACTORY_ROOT': str(d)}
                ):
                    found = leaks.scan_paths([d], d)
                self.assertEqual(len(found[str(d / 'config.txt')]), 1, found)

    def test_values_that_are_not_secrets_stay_clean(self):
        clean = '\n'.join(
            [
                'to' + 'ken = os.environ["T"]',
                'to' + 'ken = get_token1(x)',
                'TO' + 'KEN=<your token>',
                'PG' + 'PASS' + 'WORD=${DB_PW}x',
                'by' + 'pass' + ' = "abc12345def"',
                'to' + 'ken: CHANGE_ME_1234',
                '{"to' + 'ken": ""}',
                '{"to' + 'ken": "xxxxxxxxxx"}',
                '{"to' + 'ken": "<paste it here>"}',
                'the to' + 'ken count is 12345678',
            ]
        )
        self.assertEqual(leaks.scan_text(clean, [], 'builtin'), [])
