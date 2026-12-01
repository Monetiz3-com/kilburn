"""What the scrub holds back, shape by shape, each with a look-alike that must pass; a key block whole; every text the
kit posts; and the push that carries a secret. Keys are built from parts: no scanner sees one in this file."""

import base64
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import ID, fake_bin, repo_with_origin
from sfk import github, leaks, mergejob, relay

GONE = leaks.SECRET_WITHHELD
GH = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
LINE = 'MIIEowIBAAKCAQEAv' + 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
KEY = (
    '-----BEGIN RSA PRIVATE '
    + 'KEY-----\n%s\n%s\nQWERty12345=\n-----END RSA PRIVATE ' % (LINE, LINE[::-1])
    + 'KEY-----'
)
# shape: (a secret, a look-alike that is only text)
SHAPES = {
    'gitlab': ('glpat-' + 'a1B2c3D4e5F6g7H8i9J0', 'glpat- is the prefix GitLab uses'),
    'npm': ('npm_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8', 'run npm_config_cache or npm_install_all'),
    'huggingface': ('hf_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8', 'the hf_hub cache and hf_transfer'),
    'openai legacy': ('sk-' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8', 'sk-learn and the risk-assessment-for-the-board'),
    'slack webhook': (
        'https://hooks.slack.' + 'com/services/T01234567/B01234567/abcdEFGHijklMNOPqrstUVWX',
        'hooks.slack.com',
    ),
    'stripe test': ('sk_test_' + 'a1B2c3D4e5F6g7H8i9J0', 'sk_test_ is the prefix of a test key'),
    'bearer': ('Authorization: Bearer ' + 'abcDEF1234567890abcdefGH', 'the Bearer of bad news; bearer tokens are sent'),
}
ORDINARY = 'FAILED test_export: AssertionError: 5 != 6'


class Shapes(unittest.TestCase):
    def test_each_shape_is_withheld_and_its_look_alike_is_not(self):
        for name, (secret, text) in SHAPES.items():
            with self.subTest(name):
                out = leaks.withhold('before %s after' % secret)
                self.assertIn(GONE, out)
                self.assertNotIn(secret.split()[-1][-12:], out)
                self.assertTrue(out.startswith('before') and out.endswith('after'))
                self.assertEqual(leaks.withhold(text), text)

    def test_a_token_written_url_encoded_or_inside_base64_is_withheld(self):
        wrapped = base64.b64encode(('user:' + GH).encode()).decode()
        for form in (GH.replace('_', '%5F'), wrapped):
            self.assertEqual(leaks.withhold('x %s y' % form), 'x %s y' % GONE)
        self.assertEqual(
            leaks.withhold('x %s y' % base64.b64encode(b'ordinary words, nothing in them').decode()),
            'x %s y' % base64.b64encode(b'ordinary words, nothing in them').decode(),
        )

    def test_a_whole_key_block_goes_and_the_text_round_it_stays(self):
        out = leaks.withhold('look:\n%s\nthanks' % KEY)
        self.assertEqual(out, 'look:\n%s\nthanks' % GONE)

    def test_a_key_cut_off_before_its_end_line_goes_to_where_the_key_stops(self):
        out = leaks.withhold('look:\n%s\n\nthanks for reading' % KEY.rsplit('\n', 1)[0])
        self.assertNotIn(LINE[:30], out)
        self.assertIn('thanks for reading', out)

    def test_a_key_body_sent_alone_goes_and_a_list_of_hashes_stays(self):
        self.assertNotIn(LINE[:30], leaks.withhold('\n'.join([LINE, LINE[::-1], LINE]) + '\n'))
        hashes = '\n'.join('%064x' % (i * 7919 + 12345678901234567890) for i in range(4))
        self.assertEqual(leaks.withhold(hashes), hashes)


PW = 'hunter' + '22xxYY'
MORE = {  # shape: (text with a secret in it, the secret part, a look-alike that is only text)
    'database url': (
        'postgres://admin:%s@db:5432/app' % PW,
        PW,
        'http://host:8080/path and git@host:path at 12:30@ noon',
    ),
    'redis url': ('redis://:%s@cache/0' % PW, PW, 'redis://cache:6379/0'),
    'twilio': ('key SK' + '0123456789abcdef' * 2, 'SK' + '0123456789abcdef' * 2, 'SKU 12345 and SK0123 are not keys'),
    'sendgrid': ('SG.' + 'abcDEF123456abcd' + '.' + 'abcDEF123456abcdEF', 'abcDEF123456abcdEF', 'SG.1 and SG.net'),
    'azure': ('AccountKey=' + 'a1B2' * 11 + '==', 'a1B2' * 11, 'AccountKey=short and AccountName=store'),
}


class MoreShapes(unittest.TestCase):
    def test_each_is_withheld_and_its_look_alike_is_not(self):
        for name, (text, secret, alike) in MORE.items():
            with self.subTest(name):
                out = leaks.withhold(text)
                self.assertIn(GONE, out)
                self.assertNotIn(secret, out)
                self.assertEqual(leaks.withhold(alike), alike)

    def test_a_key_body_alone_goes_in_every_shape_it_arrives_in(self):
        for name, text in {
            'windows line ends': '\r\n'.join([LINE, LINE[::-1], 'QWERty12345=']),
            'two lines': LINE + '\n' + LINE[::-1],
            'one long line': LINE + LINE[::-1],
            'json': '{"key": "%s\\n%s"}' % (LINE, LINE[::-1]),
            'cut off, windows': '-----BEGIN RSA PRIVATE ' + 'KEY-----\r\n%s\r\n\r\nand then text' % LINE,
        }.items():
            with self.subTest(name):
                out = leaks.withhold('x ' + text)
                self.assertNotIn(LINE[:40], out)
                self.assertIn(GONE, out)

    def test_a_certificate_a_public_key_and_an_attachment_stay(self):
        for name, text in {
            'certificate': '-----BEGIN CERTIFICATE-----\n%s\n%s\n-----END CERTIFICATE-----' % (LINE, LINE[::-1]),
            'public key': '-----BEGIN PUBLIC KEY-----\n%s\n%s\n-----END PUBLIC KEY-----' % (LINE, LINE[::-1]),
            'attachment': '\n'.join(('iVBORw0KGgo' + LINE[11:], LINE[::-1], LINE[::-1], LINE)),
            'repeated letters': 'sk-' + 'a' * 40,
        }.items():
            with self.subTest(name):
                self.assertEqual(leaks.withhold(text), text)


EC = 'MHcCAQEE' + 'IBabcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUV' + '0123456789abcdefgh'
ED = 'MC4CAQAw' + 'BQYDK2VwBCIEIabcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOP='


class Heads(unittest.TestCase):
    def test_a_key_body_alone_goes_indented_in_a_yaml_block_and_in_the_two_curve_heads(self):
        for name, text in {
            'indented by four': '\n'.join('    ' + x for x in (LINE, LINE[::-1], 'QWERty12345=')),
            'yaml block': 'key: |\n  %s\n  %s\n' % (LINE, LINE[::-1]),
            'tab': '\t%s\n\t%s' % (LINE, LINE[::-1]),
            'elliptic curve': 'k: ' + EC,
            'ed25519 pkcs8': 'k: ' + ED,
        }.items():
            with self.subTest(name):
                out = leaks.withhold(text)
                self.assertIn(GONE, out)
                self.assertNotIn(LINE[20:50], out)
                self.assertNotIn(EC[10:40], out)
                self.assertNotIn(ED[10:40], out)

    def test_look_alikes_of_those_heads_stay(self):
        for text in (
            'MHcCAQEE is how an elliptic curve key begins',  # too short to be a key
            'MC4CAQAwxyz',
            '    ' + 'iVBORw0KGgo' + LINE[11:],  # an indented attachment
            'key: |\n  and then some words\n  of ordinary text\n',
            'MIIE short',
        ):
            self.assertEqual(leaks.withhold(text), text, text)

    def test_a_basic_credential_goes_and_the_word_stays(self):
        out = leaks.withhold('Authorization: Basic ' + 'dXNlcjpwYXNzd29yZDEyMw==')
        self.assertEqual(out, 'Authorization: Basic ' + GONE)
        for text in ('Basic usage of the tool', 'a Basic plan', 'Authorization: Basic'):
            self.assertEqual(leaks.withhold(text), text)


class Posted(unittest.TestCase):
    """Each text the kit posts reaches GitHub through the one door; a fake `gh` records what it is sent."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.bin = fake_bin(self.tmp, 'gh', 'cat > "$0.in"; echo "$@" > "$0.args"; echo \'{"number": 3, "id": 1}\'')
        p = mock.patch.dict(os.environ, {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'T': 'tok'})
        p.start()
        self.addCleanup(p.stop)
        self.gh = github.GitHub('acme/widgets', 'T')

    def sent(self):
        return Path(self.bin, 'gh.in').read_text()

    def clean(self):
        self.assertNotIn(GH, self.sent())
        self.assertNotIn(LINE[:30], self.sent())
        self.assertIn(GONE, self.sent())

    def test_the_status_page_the_pull_request_and_the_comment(self):
        for send in (
            lambda t: self.gh.set_issue_body(7, '# Factory page\n' + t),
            lambda t: self.gh.create_pr('task/1', 'main', 'work', t),
            lambda t: self.gh.comment(5, t),
        ):
            send('see %s\n%s' % (GH, KEY))
            self.clean()

    def test_the_path_the_query_a_dictionary_key_and_a_relay_content_field(self):
        for path, method in (('git/refs/heads/task/%s' % GH, 'DELETE'), ('issues?labels=%s' % GH, 'GET')):
            self.gh.api('repos/acme/widgets/' + path, method)
            args = Path(self.bin, 'gh.args').read_text()
            self.assertNotIn(GH, args)
            self.assertIn('withheld', args)
        self.gh.api('repos/acme/widgets/labels', 'POST', {GH: 'x'})
        self.assertNotIn(GH, self.sent())
        from fake import CFG

        rl = relay.Relay(CFG, self.tmp, remote='unused')
        with mock.patch.dict(os.environ, {rl.cfg['tokens'].get('builder') or 'FACTORY_BUILDER_TOKEN': 'tok'}):
            rl._gh_run('builder', ['api', '-X', 'PUT', 'x', '--input', '-'], stdin='{"content": "%s"}' % GH)
        self.assertNotIn(GH, self.sent())

    def test_the_hand_over_status(self):
        w = mock.Mock(status=lambda sha, ctx, state, desc: self.gh.post_status(sha, ctx, state, desc))
        cfg = {'old_queue_handover': True}
        with (
            mock.patch.object(mergejob, 'my_status', return_value=None),
            mock.patch('adoption.cutover.hold_reason', return_value='the old queue says ' + GH),
        ):
            line = mergejob.hand_over(self.gh, cfg, self.tmp, w, {'number': 4}, 'a' * 40, 'me')
        self.assertIn('held', line)
        self.clean()

    def test_what_an_agent_posts_through_the_relay(self):
        from fake import CFG

        rl = relay.Relay(CFG, self.tmp, remote='unused')
        with mock.patch.dict(os.environ, {rl.cfg['tokens'].get('builder') or 'FACTORY_BUILDER_TOKEN': 'tok'}):
            rl._gh_run('builder', ['api', '-X', 'POST', 'x', '--input', '-'], stdin='{"body": "%s"}' % GH)
        self.assertNotIn(GH, self.sent())
        self.assertIn(GONE, self.sent())


class PrePush(unittest.TestCase):
    """The pre-push hook an agent's git runs reads the new commits for the same shapes."""

    HOOKS = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks'

    def project(self):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        return root

    def git(self, root, *argv):
        return subprocess.run(
            ['git', '-C', str(root)] + list(argv), capture_output=True, text=True, env=dict(os.environ, **ID)
        )

    def commit(self, root, files, message='work'):
        for name, text in files.items():
            (root / name).write_text(text)
            self.git(root, 'add', name)
        self.git(root, 'commit', '-q', '-m', message)

    def push(self, root, branch='task/1'):
        env = dict(
            os.environ, GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='core.hooksPath', GIT_CONFIG_VALUE_0=str(self.HOOKS)
        )
        return subprocess.run(
            ['git', 'push', 'origin', 'HEAD:refs/heads/' + branch],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
        )

    def refused(self, r):
        self.assertNotEqual(r.returncode, 0, r.stderr)
        self.assertIn('rotate', r.stderr)
        self.assertNotIn(GH, r.stdout + r.stderr)

    def test_a_push_that_adds_a_secret_is_refused_without_printing_it_and_an_ordinary_one_goes(self):
        root = self.project()
        self.commit(root, {'notes.txt': ORDINARY + '\n'})
        self.assertEqual(self.push(root).returncode, 0)
        root = self.project()
        self.commit(root, {'notes.txt': 'token = %s\n' % GH})
        self.refused(self.push(root))

    def test_a_secret_in_a_commit_message_a_file_name_or_the_branch_name_is_refused(self):
        root = self.project()
        self.commit(root, {'a.txt': 'x\n'}, message='fix with %s' % GH)
        self.refused(self.push(root))
        root = self.project()
        self.commit(root, {'key-%s.txt' % GH: 'x\n'})
        self.refused(self.push(root))
        root = self.project()
        self.commit(root, {'a.txt': 'x\n'})
        self.refused(self.push(root, 'task/' + GH))

    def test_a_secret_in_an_author_or_committer_field_is_refused(self):
        for field in ('GIT_AUTHOR_NAME', 'GIT_COMMITTER_NAME'):
            root = self.project()
            (root / 'a.txt').write_text('x\n')
            self.git(root, 'add', 'a.txt')
            subprocess.run(
                ['git', '-C', str(root), 'commit', '-q', '-m', 'work'],
                env=dict(os.environ, **dict(ID, **{field: 'dev ' + GH})),
                capture_output=True,
            )
            self.refused(self.push(root))

    def test_a_file_marked_no_diff_and_a_merge_resolution_are_read(self):
        root = self.project()
        self.commit(root, {'.gitattributes': '*.dat -diff\n', 'notes.dat': 'token = %s\n' % GH})
        self.refused(self.push(root))
        root = self.project()
        self.commit(root, {'f.txt': 'one\n'})
        self.git(root, 'checkout', '-q', '-b', 'side', 'HEAD~1')
        self.commit(root, {'f.txt': 'two\n'})
        self.git(root, 'checkout', '-q', '-')
        self.git(root, 'merge', 'side')  # a conflict: the resolution is the merge's only text
        self.commit(root, {'f.txt': 'token = %s\n' % GH}, message='merge')
        self.refused(self.push(root))


if __name__ == '__main__':
    unittest.main()
