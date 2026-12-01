"""Set-up on the machine path asks for the owner's public key, writes it (`approval_public_key`) and
refuses to finish without it; proved by running set-up, putting what it wrote on main, and then a machine pass."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk.common import FactoryError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))  # the approval function's own folder

ANSWERS = {
    'repo': 'acme/widgets',
    'chat_family': 'codex',
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'bot-build',
    'reviewer': 'bot-review',
    'reviewer2': 'bot-review2',
    'runner': 'runner-person',
    'merger': 'bot-merge',
    'logins_in': 'config',
    'parallel': '3',
    'spec_review': 'always',
    'owners': 'the-owner',
    'test_cmd': 'true',
    'project': 'new',
    'checks_on': 'cloud',
    'approve_url': 'https://approve.example.org/press',
    'approval_sync': 'true {store}',
    'write': 'y',
    'doctor': 'n',
}


def keypair(tmp, name):
    from helpers import need_openssl

    need_openssl()
    key, pub = tmp / (name + '.pem'), tmp / (name + '.pub')
    subprocess.run(
        ['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', str(key)],
        check=True,
        capture_output=True,
    )
    subprocess.run(['openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(pub)], check=True, capture_output=True)
    return key, pub


class A14SetUpWritesTheKeyThenAMachinePassBelievesOnlySignedRecords(unittest.TestCase):
    def setUp(self):
        from helpers import need_openssl

        need_openssl()
        from onboarding import wizard
        from test_mergejob import FEATURE, Project

        self.wizard = wizard
        self.tmp = Path(tempfile.mkdtemp())
        self.owner = keypair(self.tmp, 'owner')
        self.other = keypair(self.tmp, 'other')
        self.p = Project({}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')  # the issue set-up publishes
        mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []).start()
        mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)).start()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def set_up(self, **answers):
        return self.wizard.run(
            self.p.root, out=lambda *_: None, answers=dict(ANSWERS, **answers), env={}, gh=(self.p.gh, self.p.gh)
        )

    def written(self):
        return json.loads((self.p.root / '.factory/config.json').read_text())

    def test_set_up_without_the_key_does_not_finish_and_writes_nothing(self):
        before = (self.p.root / '.factory/config.json').read_text()
        with self.assertRaises(FactoryError) as caught:
            self.set_up()
        self.assertIn('public key', str(caught.exception))
        self.assertEqual((self.p.root / '.factory/config.json').read_text(), before)

    def test_a_key_inside_the_repository_or_a_missing_file_is_refused(self):
        inside = self.p.root / 'owner.pub'
        inside.write_text('x')
        for bad in (str(inside), '/no/such/key.pub', 'keys/owner.pub'):
            with self.subTest(bad), self.assertRaises(FactoryError):
                self.set_up(approval_public_key=bad)

    def test_the_key_set_up_wrote_makes_the_machine_pass_believe_the_owners_signature_and_nobody_elses(self):
        import approve_handler

        from sfk import approvals, mergejob

        self.set_up(approval_public_key=str(self.owner[1]))
        cfg = self.written()
        self.assertEqual(cfg['approval_public_key'], str(self.owner[1]))
        self.assertEqual(cfg['checks_on'], 'machine')
        store = self.tmp / 'records'
        (self.tmp / 'hidden').mkdir()  # the machine's own folder for hidden checks, which exists on a real one
        cfg.update(
            hidden_checks_dir=str(self.tmp / 'hidden'),
            approval_store=str(store),
            approval_applied=str(self.tmp / 'applied'),
            owner_approval='every',
        )
        (self.p.root / '.factory/config.json').write_text(json.dumps(cfg, indent=2))
        self.p.main_commit('what set-up wrote', {})
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        head = pr['head']['sha']

        def sign(who):
            import base64

            def f(message):
                out = subprocess.run(
                    ['openssl', 'dgst', '-sha256', '-sign', str(self.__dict__[who][0])],
                    input=message,
                    check=True,
                    capture_output=True,
                ).stdout
                return base64.b64encode(out).decode()

            return f

        def press(who):
            page = {'waiting': [{'item': 'card/T1', 'version': head, 'values': ['approve', 'hold']}]}
            ok, why = approve_handler.handle(
                {'identity': 'the-owner', 'item': 'card/T1', 'version': head, 'value': 'approve'},
                approve_handler.DirStore(store),
                page,
                allowed=['the-owner'],
                now='2030-01-01T10:00:00Z',
                sign=sign(who),
            )
            self.assertTrue(ok, why)

        def pass_():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(head, ctx):
                    self.p.gh.post_status(head, ctx, 'success', 'runner gate')
            return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

        press('other')  # signed with a key that is not the one set-up wrote
        pass_()
        self.assertEqual(self.p.gh.merges, [])
        for f in list(store.iterdir()):
            f.chmod(0o644)
            f.unlink()
        press('owner')
        pass_()
        self.assertEqual(len(self.p.gh.merges), 1)
        self.assertTrue(approvals)  # the reader that judged both is the real one


if __name__ == '__main__':
    unittest.main()
