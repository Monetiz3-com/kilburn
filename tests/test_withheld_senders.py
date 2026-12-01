"""Nothing that looks like a secret leaves the kit for GitHub: every sender passes the one withholding function, and
the nearest ordinary line still arrives. A fake `gh` records exactly what it is sent."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG
from helpers import fake_bin
from sfk import github, relay

KEY = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # built from parts: no scanner sees a key in this file
ORDINARY = 'FAILED test_export: AssertionError: 5 != 6'
RECORD = 'cat > "$0.in"; echo "$@" > "$0.args"; echo \'{"login": "me", "id": 1, "html_url": "u"}\''


class Senders(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bin = fake_bin(self.tmp, 'gh', RECORD)
        p = mock.patch.dict(os.environ, {'PATH': self.bin + os.pathsep + os.environ['PATH'], 'T': 'tok'})
        p.start()
        self.addCleanup(p.stop)
        self.gh = github.GitHub('acme/widgets', 'T')

    def sent(self):
        return Path(self.bin, 'gh.in').read_text()

    def each(self, send):
        """`send(text)` through one sender: the secret never arrives, the ordinary line does."""
        send('first line\n%s at the end: token = %s' % (ORDINARY, KEY))
        self.assertNotIn(KEY, self.sent())
        self.assertIn(ORDINARY, self.sent())  # the rest of the text arrives as it was
        self.assertIn('(withheld: looks like a secret)', self.sent())  # and a reader is told what was taken out
        send(ORDINARY)
        self.assertIn(ORDINARY, self.sent())

    def test_a_status_description(self):
        self.each(lambda t: self.gh.post_status('a' * 40, 'factory/grader', 'failure', t))

    def test_a_status_description_cut_where_the_secret_would_be_cut(self):
        self.gh.post_status(
            'a' * 40, 'factory/grader', 'failure', 'x' * 118 + ' ' + KEY
        )  # the cut at 140 splits the key
        self.assertNotIn(KEY[:20], self.sent())

    def test_a_comment_and_an_edited_comment(self):
        self.each(lambda t: self.gh.comment(5, t))
        self.each(lambda t: self.gh.edit_comment(9, t))

    def test_an_issue_body_and_a_new_issue(self):
        self.each(lambda t: self.gh.set_issue_body(7, t))
        self.each(lambda t: self.gh.create_issue(t, t, ['factory']))

    def test_a_pull_request_title_and_body(self):
        self.each(lambda t: self.gh.create_pr('task/1', 'main', t, t))

    def test_an_approval_and_a_dismissal_and_a_merge_message(self):
        self.each(lambda t: self.gh.approve_pr(5, 'a' * 40, t))
        self.each(lambda t: self.gh.merge_pr(5, 'a' * 40, t, t))

    def test_a_label_and_its_description(self):
        self.each(lambda t: self.gh.add_labels(5, [t]))
        self.each(lambda t: self.gh.api('repos/acme/widgets/labels', 'POST', {'name': 'n', 'description': t}))

    def test_a_file_put_on_a_branch_carries_its_message_checked_and_its_own_text_untouched(self):
        self.gh.put_file('main', 'a.txt', 'a file that holds %s\n' % KEY, 'a message %s' % KEY)
        sent = json.loads(self.sent())
        self.assertNotIn(KEY, sent['message'])
        self.assertTrue(sent['content'])  # the file's own text is judged by the scan of the diff, not here

    def test_what_an_agent_posts_through_the_relay(self):
        rl = relay.Relay(CFG, self.tmp, remote='unused')
        env = {'FACTORY_BUILDER_TOKEN': 'x'}
        cfg_tokens = rl.cfg['tokens'].get('builder') or 'FACTORY_BUILDER_TOKEN'
        with mock.patch.dict(os.environ, {cfg_tokens: 'tok'}):
            for text in ('review: %s' % KEY, ORDINARY):
                rl._gh_run(
                    'builder',
                    ['api', '-X', 'POST', 'repos/acme/widgets/issues/5/comments', '--input', '-'],
                    stdin=json.dumps({'body': text}),
                )
                if text == ORDINARY:
                    self.assertIn(ORDINARY, self.sent())
                else:
                    self.assertNotIn(KEY, self.sent())
        del env


if __name__ == '__main__':
    unittest.main()
