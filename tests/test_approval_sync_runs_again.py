"""The owner's `approval_sync` command runs several times in a pass and on every pass: the records are read-only files,
and a plain `cp` over one that is already there fails for every account but root. The kit gives the command a fresh
empty folder, so the documented plain copy exits well on every call as a user that is not root (the kit's users are
not); a plain `cp` over a stored record is run as a control and fails the second time; a failure keeps the command's own
words."""

import os
import re
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG
from sfk import approvals
from sfk.common import FactoryError

PAGE = (Path(__file__).resolve().parent.parent / 'docs' / 'SETTINGS.md').read_text()
ROW = next(x for x in PAGE.splitlines() if x.startswith('| `approval_sync`'))
REC = {
    'item': 'card/T1',
    'version': 'a' * 40,
    'value': 'approve',
    'who': 'the-owner',
    'at': '2030-01-01T10:00:00Z',
    'via': 'page',
}


def nobody():
    """Run as a user that is not root, where the test runs as root (a user's own copy command is not root's)."""
    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)


class TheCommandRunsAgain(unittest.TestCase):
    def folders(self):
        cloud, store = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        for p in (cloud, store):
            p.chmod(0o755 | stat.S_IWOTH | stat.S_IWGRP)  # the user that runs the command writes the store
        approvals.Store(cloud).put(REC)
        approvals.Store(cloud).put(dict(REC, item='card/T2'))
        return cloud, store

    def script(self, body):
        path = Path(tempfile.mkdtemp()) / 'sync.sh'
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o755)
        path.parent.chmod(0o755)
        return str(path)

    def passes(self, body, n=2):
        cloud, store = self.folders()
        script = self.script(body)
        codes = [
            subprocess.run([script, str(cloud), str(store)], capture_output=True, text=True, preexec_fn=nobody)
            for _ in range(n)
        ]
        return codes, store

    def test_the_documented_example_copies_and_exits_well_on_every_call_as_a_user_that_is_not_root(self):
        example = re.search(r'An `approval_sync` command\..*?```\n(for f in .+?)\n```', PAGE, re.S)
        self.assertTrue(example, 'docs/SETTINGS.md gives no example of an approval_sync command')
        empty = Path(tempfile.mkdtemp())  # the first day: nothing in the cloud folder yet
        for place in (empty,):
            done = subprocess.run(['sh', '-c', example.group(1), 'sh', str(place), str(Path(tempfile.mkdtemp()))])
            self.assertEqual(done.returncode, 0, 'the documented example fails on an empty cloud folder')
        cloud, store = self.folders()
        script = self.script(example.group(1))
        for _ in range(3):  # as the account that runs the test: under `fast.py --non-root` that is not root
            approvals.sync(dict(CFG, approval_sync=[script, str(cloud), '{store}']), approvals.Store(store))
        self.assertEqual(len(list(store.glob('*.json'))), 2)

    def test_a_plain_copy_fails_the_second_pass_for_a_user_that_is_not_root(self):
        codes, _ = self.passes('cp "$1"/*.json "$2"/')
        self.assertEqual(codes[0].returncode, 0)
        self.assertNotEqual(codes[1].returncode, 0, 'a plain cp over a read-only record should fail')
        self.assertIn('ermission denied', codes[1].stderr)

    def test_the_row_says_the_command_gets_a_fresh_folder_and_a_plain_copy_is_enough(self):
        self.assertIn('fresh empty folder', ROW)
        self.assertIn('a plain copy is enough', ROW)

    def test_the_setting_is_shown_with_its_value_beside_the_script(self):
        self.assertIn('approval_sync: ["/path/pull.sh", "/path/cloud-folder", "{store}"]', PAGE)


class TheFailureSaysWhy(unittest.TestCase):
    def sync(self, body, store=None):
        if store is None:
            store = approvals.Store(Path(tempfile.mkdtemp()))
            store.put(REC)
        path = Path(tempfile.mkdtemp()) / 'sync.sh'
        path.write_text('#!/bin/sh\n' + body + '\n')
        path.chmod(0o755)
        with self.assertRaises(FactoryError) as caught:
            approvals.sync(dict(CFG, approval_sync=[str(path)]), store)
        return str(caught.exception)

    def test_a_permission_error_keeps_the_commands_own_words(self):
        said = self.sync('echo "cp: cannot create regular file \'x.json\': Permission denied" >&2; exit 1')
        self.assertIn("cannot create regular file 'x.json'", said)
        self.assertIn('approval_sync failed (1)', said)

    def test_a_permission_error_that_names_no_record_keeps_only_the_commands_own_words(self):
        said = self.sync(
            'echo "rsync: connection to the cloud folder failed: Permission denied (publickey)" >&2; exit 23'
        )
        self.assertIn('Permission denied (publickey)', said)
        self.assertNotIn('overwrite', said)  # a guess about records would hide the real reason

    def test_any_other_failure_keeps_the_commands_own_words(self):
        self.assertIn('cloud unreachable', self.sync('echo cloud unreachable >&2; exit 4'))


if __name__ == '__main__':
    unittest.main()
