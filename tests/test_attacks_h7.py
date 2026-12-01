"""The attack that got through, driven through the real entry."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))  # the approval function's own folder


class H7SignedApproval(unittest.TestCase):
    """H7: the owner's approval cannot be written by anyone else. On the machine path a record carries a signature
    made with a key the machine never holds; on the owner's own computer a record is marked local and an agent cannot
    write one. The key pair is made here by `openssl`."""

    def setUp(self):
        import subprocess

        from test_mergejob import FEATURE, Project

        from helpers import need_openssl

        need_openssl()
        self.tmp = Path(tempfile.mkdtemp())
        self.keys = {}
        for name in ('owner', 'other'):
            key, pub = self.tmp / (name + '.pem'), self.tmp / (name + '.pub')
            subprocess.run(
                ['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', str(key)],
                check=True,
                capture_output=True,
            )
            subprocess.run(
                ['openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(pub)], check=True, capture_output=True
            )
            self.keys[name] = (key, pub)
        self.store = self.tmp / 'records'
        self.p = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
                'approval_public_key': str(self.keys['owner'][1]),
            },
            files=FEATURE,
        )
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        self.head = self.pr['head']['sha']

    def signer(self, who='owner'):
        import base64
        import subprocess

        def sign(message):
            out = subprocess.run(
                ['openssl', 'dgst', '-sha256', '-sign', str(self.keys[who][0])],
                input=message,
                check=True,
                capture_output=True,
            ).stdout
            return base64.b64encode(out).decode()

        return sign

    def press(self, version=None, sign=None):
        """The approval function, with the owner's key as its signer, writes one record into the store."""
        import approve_handler

        page = {'waiting': [{'item': 'card/T1', 'version': version or self.head, 'values': ['approve', 'hold']}]}
        ok, why = approve_handler.handle(
            {'identity': 'the-owner', 'item': 'card/T1', 'version': version or self.head, 'value': 'approve'},
            approve_handler.DirStore(self.store),
            page,
            allowed=['the-owner'],
            now='2030-01-01T10:00:00Z',
            sign=sign or self.signer(),
        )
        self.assertTrue(ok, why)

    def run_(self):
        return self.p.run()[0][0]

    def test_a_record_the_function_signed_lands_the_change(self):
        self.assertIn('waiting for approvals', self.run_())
        self.press()
        self.assertIn('merged: Task: T1', self.run_())

    def test_an_unsigned_record_by_the_owners_name_is_refused(self):
        from sfk import approvals

        approvals.Store(self.store).put(
            {
                'item': 'card/T1',
                'version': self.head,
                'value': 'approve',
                'who': 'the-owner',
                'at': '2030-01-01T10:00:00Z',
                'via': 'page',
            }
        )
        self.assertIn('waiting for approvals', self.run_())

    def test_a_record_signed_with_another_key_is_refused(self):
        self.press(sign=self.signer('other'))
        self.assertIn('waiting for approvals', self.run_())

    def test_a_signature_copied_onto_a_record_for_another_version_is_refused(self):
        import json

        from sfk import approvals

        self.press(version='f' * 40)  # the owner approved an older version, and signed it
        old = json.loads(next(self.store.iterdir()).read_text())
        forged = dict(old, version=self.head)  # the same signature, moved onto this version
        for f in self.store.iterdir():
            f.chmod(0o644)
            f.unlink()
        approvals.Store(self.store).put(forged)
        self.assertIn('waiting for approvals', self.run_())

    def test_on_the_local_path_a_record_is_marked_and_the_page_says_so(self):
        from sfk import page

        cfg = dict(self.p.cfg(), approval_public_key='')
        self.assertEqual(page.approval_mark(cfg), 'practice only: not protected from the agents')
        self.assertEqual(
            page.approval_mark(dict(cfg, sandbox={'runtime': 'podman'}, mode='real')),
            'local, kept from the agents by the sandbox',
        )
        self.assertEqual(page.approval_mark(self.p.cfg()), 'signed by the approval function')

    def test_the_local_command_writes_a_marked_record_only_where_no_key_is_set_and_never_for_a_non_owner(self):
        import factory

        from sfk import approvals

        local = dict(self.p.cfg(), approval_public_key='', approval_store=str(self.tmp / 'local-records'))
        page = self.p.root / '.factory' / 'page.json'  # the page says what waits: nothing else is approved
        page.parent.mkdir(exist_ok=True)
        page.write_text(
            __import__('json').dumps({'waiting': [{'item': 'card/T1', 'version': self.head, 'values': ['approve']}]})
        )
        name = approvals.write_local(local, self.p.root, 'card/T1', self.head, 'approve')
        rec = __import__('json').loads((self.tmp / 'local-records' / name).read_text())
        self.assertEqual((rec['via'], rec['who'], 'sig' in rec), ('practice', 'the-owner', False))  # no sandbox
        boxed = dict(local, sandbox={'runtime': 'docker'}, mode='real', approval_store=str(self.tmp / 'boxed-records'))
        name = approvals.write_local(boxed, self.p.root, 'card/T1', self.head, 'approve')
        rec = __import__('json').loads((self.tmp / 'boxed-records' / name).read_text())
        self.assertEqual(rec['via'], 'local')  # with the sandbox on, the folder is outside what the agents mount
        with self.assertRaises(factory.FactoryError):  # with a key set every record must be signed
            approvals.write_local(self.p.cfg(), self.p.root, 'card/T1', self.head, 'approve')
        with self.assertRaises(factory.FactoryError):
            approvals.write_local(local, self.p.root, 'card/T1', self.head, 'approve', who='mallory')

    def test_doctor_says_which_strength_of_approval_is_in_force(self):
        from onboarding import setup

        out = []
        self.assertEqual(setup.approval_lines(self.p.cfg(), out.append), 0)
        self.assertIn('signed by the approval function', out[0])
        out = []
        local = dict(self.p.cfg(), approval_public_key='', checks_on='runner')
        self.assertEqual(
            setup.approval_lines(dict(local, mode='real'), out.append), 1
        )  # real, with nothing keeping agents off
        out2 = []
        self.assertEqual(setup.approval_lines(local, out2.append), 0)  # unset is practice, and says so
        self.assertIn('Practice mode', out2[0])
        self.assertIn('only of practice strength', out[0])
        out = []
        self.assertEqual(setup.approval_lines(dict(local, mode='practice'), out.append), 0)
        self.assertIn('Practice mode', out[0])
        out = []
        self.assertEqual(setup.approval_lines(dict(local, sandbox={'runtime': 'docker'}, mode='real'), out.append), 0)
        self.assertIn('sandbox', out[0])
        out = []
        self.assertEqual(setup.approval_lines(dict(local, checks_on='machine'), out.append), 1)  # no key on the machine
        self.assertIn('no key: no approval can be believed', out[0])
        out = []
        self.assertEqual(setup.approval_lines(dict(self.p.cfg(), approval_public_key='keys/owner.pub'), out.append), 1)
        self.assertIn('not an absolute path', out[0])
        out = []
        inside = str(self.p.root / 'owner.pub')
        (self.p.root / 'owner.pub').write_text('x')
        self.assertEqual(
            setup.approval_lines(dict(self.p.cfg(), approval_public_key=inside), out.append, self.p.root), 1
        )
        self.assertIn('inside the repository', out[0])
        out = []
        self.assertEqual(setup.approval_lines(dict(self.p.cfg(), approval_public_key='/no/such'), out.append), 1)
        self.assertIn('PROBLEM', out[0])

    def test_a_missing_key_on_the_machine_path_refuses_every_record_even_a_signed_one(self):
        from test_mergejob import FEATURE, Project

        keyless = Project(
            {
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied-keyless'),
                'checks_on': 'machine',  # the checks run on the machine, and no approval_public_key is named
            },
            files=FEATURE,
        )
        pr = keyless.pr('T1', {'src/feature.txt': 'done\n'})
        keyless.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        self.press(version=pr['head']['sha'])  # the function signed this record, and the machine has no key to check it
        self.assertIn('waiting for approvals', keyless.run()[0][0])
        self.assertEqual(keyless.gh.merges, [])

    def test_the_page_carries_the_practice_line_first_where_the_agents_are_not_kept_away(self):
        from sfk import approvals, page

        cfg = dict(self.p.cfg(), approval_public_key='', mode='practice')
        body, _ = page.compute(self.p.root, cfg, self.p.gh, {'failing': [], 'ok': True})
        self.assertIn(approvals.PRACTICE_LINE, body)
        self.assertLess(body.index(approvals.PRACTICE_LINE), body.index('## Waiting for the owner'))
        body, _ = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertNotIn(approvals.PRACTICE_LINE, body)

    def test_the_sandbox_never_mounts_the_approval_folder(self):
        from sfk import sandbox

        cfg = dict(self.p.cfg(), sandbox={'runtime': 'docker', 'image': 'agents:1'})
        argv = sandbox.container_argv(cfg, 'box1', '/boxes/1', '/run/relay.sock', {}, ['claude'])
        sources = [argv[i + 1].split(':')[0] for i, a in enumerate(argv) if a == '-v']
        store = str(Path(cfg['approval_store']).resolve())
        for src in sources:
            self.assertFalse(store.startswith(str(Path(src).resolve())), '%s mounts the approval folder' % src)
            self.assertFalse(str(Path(src).resolve()).startswith(store), '%s is inside the approval folder' % src)

    def test_a_python_write_into_the_approval_folder_is_refused_by_the_guard(self):
        from test_hook import Ctx, bash

        from sfk import hook

        for cmd in (
            "python3 -c \"open('%s/x.json','w').write('{}')\"" % self.store,
            'perl -e \'open(F,">%s/x.json")\'' % self.store,
            'cp /tmp/x %s/' % self.store,
        ):
            c = Ctx(FACTORY_APPROVAL_DIR=str(self.store))  # a fresh context each: one block must not halt the next
            d = hook.decide(bash(cmd), c.ctx)
            self.assertEqual((d['decision'], d['rule']), ('stop', 'approval'), (cmd, d))

    def test_an_agent_run_cannot_write_a_record_or_run_the_local_command(self):
        from test_hook import Ctx, bash, edit

        from sfk import hook

        for call, rule in (
            (edit(str(self.store / 'x.json'), 'Write'), 'approval'),
            (
                bash(
                    'python3 scripts/factory.py approve-local --item card/T1 --version %s --value approve' % self.head
                ),
                'approval',
            ),
            (bash('echo {} > %s/x.json' % self.store), 'approval'),
        ):
            c = Ctx(
                FACTORY_APPROVAL_DIR=str(self.store)
            )  # a fresh context each, and the rule named: a block says why, not only "halted"
            d = hook.decide(call, c.ctx)
            self.assertEqual((d['decision'], d['rule']), ('stop', rule), (call, d))

    def test_a_builder_account_that_tries_to_merge_is_refused_by_the_protection_and_main_does_not_move(self):
        from repo_helpers import RepoGitHub
        from sfk.mergejob import protection

        cfg = dict(
            self.p.cfg(), merge_mode='job', owners=[], accounts=dict(self.p.cfg()['accounts'], merger='bot-merge')
        )
        self.p.gh.protected = False
        self.p.gh.protect(cfg['main'], protection(cfg))  # the kit's own protection (protect itself names an owner)
        builder = RepoGitHub(self.p.root, login='bot-build')  # the builder's own token, on the same repository
        builder.protected = self.p.gh.protected
        builder.prs, builder.reviews_ = self.p.gh.prs, self.p.gh.reviews_
        builder.statuses_, builder.number = self.p.gh.statuses_, self.p.gh.number
        before = self.p.gh.merges[:]
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            builder.merge_pr(self.pr['number'], self.head, 'Task', 'by the builder')
        self.assertIn('not allowed to do this', str(e.exception))  # the plain sentence; GitHub's words are `detail`
        self.assertIn('restricted', e.exception.detail)
        self.assertEqual(builder.merges, [])
        self.assertEqual(self.p.gh.merges, before)
        self.assertEqual(builder.refused_for, ['bot-build'])  # GitHub's rule is what said no, not the test


if __name__ == '__main__':
    unittest.main()
