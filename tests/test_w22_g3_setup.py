"""Found by the extra go-ahead round on the fourth landing, set-up's part: a secret typed as the one-sentence project
description is not written to the README; `factory setup` is the owner's command and an agent's run is refused
it; a GitHub login is a login, not a URL, an email, a repository name or punctuation."""

import shutil
import unittest

import _paths  # noqa: F401

import test_wizard
from onboarding import wizard
from test_w21_strangers_setup import Someone


class ASecretTypedAsTheDescription(Someone):
    def project(self, files):
        super().project(files)
        test_wizard.sh('git', '-C', str(self.root), 'rm', '-rq', '--ignore-unmatch', 'app.py')  # a folder with no code

    def test_it_is_refused_before_anything_is_written(self):
        self.project({'README.md': '# A folder\n'})
        before = (self.root / 'README.md').read_text()
        secret = 'builds things, token ' + 'ghp' + '_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        code = self.run_([('what is this project for', secret), ('GitHub repository', 'acme/widgets')])
        self.assertEqual(code, 1)
        self.assertIn('looks like a secret', '\n'.join(self.lines))
        self.assertEqual((self.root / 'README.md').read_text(), before)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_plain_sentence_is_written_as_before(self):
        self.project({'README.md': '# A folder\n'})
        self.run_(
            [('what is this project for', 'Tracks invoices for a small bakery.'), ('GitHub repository', 'acme/widgets')]
        )
        self.assertIn('Tracks invoices for a small bakery.', (self.root / 'README.md').read_text())


class ALoginIsALogin(unittest.TestCase):
    def check(self, v):
        return wizard._login(True, lambda: set())(v)

    def test_a_login_is_accepted(self):
        for ok in ('acme-builder', 'A1', 'acme-owner', 'acme-bot[bot]', 'a' * 39):
            self.assertIsNone(self.check(ok), ok)

    def test_a_url_an_email_a_repository_name_or_punctuation_is_refused_with_the_rule(self):
        for bad in (
            'https://github.com/acme',
            'github.com/acme',
            'acme/widgets',
            'me' + chr(64) + 'example.test',
            '@acme',
            'acme builder',
            'acme_builder',
            '-acme',
            'acme!',
            'x-',
            'a--b',
            'a' * 40,
        ):
            said = self.check(bad)
            self.assertIn('the GitHub login only', said or '', bad)


class TheGuardBlocksSetupByName(unittest.TestCase):
    def test_an_agents_tool_may_not_run_set_up(self):
        from test_attacks_practice_guard import Ctx, bash

        from sfk import hook

        c = Ctx()
        for cmd in ('python3 scripts/factory.py setup', 'python3 scripts/factory.py setup --answers a.json'):
            self.assertEqual(hook.check(bash(cmd), c.ctx)['decision'], 'block', cmd)


class TheRecordedChoiceIsNotAProblem(unittest.TestCase):
    def cfg(self, **more):
        import copy

        from fake import CFG
        from sfk import common

        base = common.merge(common.DEFAULTS, copy.deepcopy(CFG))
        return dict(base, approval_public_key='', checks_on='runner', mode='real', **more)

    def test_real_work_on_this_computer_by_the_owners_choice_says_so_and_is_not_a_problem(self):
        from onboarding import setup

        out = []
        code = setup.approval_lines(self.cfg(sandbox={'where': 'this-computer', 'runtime': ''}), out.append)
        self.assertEqual(code, 0)
        self.assertTrue(out and out[0].startswith('approvals: not kept from the agents here'), out)
        self.assertNotIn('PROBLEM', ' '.join(out))

    def test_real_work_with_no_recorded_choice_and_no_sandbox_is_still_a_problem(self):
        from onboarding import setup

        out = []
        self.assertEqual(setup.approval_lines(self.cfg(sandbox={'where': 'container', 'runtime': ''}), out.append), 1)
        self.assertIn('only of practice strength', out[0])


class TheCommandsSayWhatIsMissing(unittest.TestCase):
    """with origin set and no settings, a command says the settings are missing, not that a branch is;
    doctor says garbled settings as one of its problems and does not stop with a refusal."""

    def main(self, root, *argv):
        import contextlib
        import io
        import os

        import factory

        out, err = io.StringIO(), io.StringIO()
        old = os.getcwd()
        os.chdir(root)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = factory.main(list(argv))
        finally:
            os.chdir(old)
        return code, out.getvalue(), err.getvalue()

    def test_no_settings_and_no_main_branch_on_origin_says_the_settings_are_missing(self):
        from helpers import repo_with_origin

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, True)
        test_wizard.sh('git', '-C', str(tmp / 'origin.git'), 'branch', '-m', 'main', 'trunk')
        test_wizard.sh('git', '-C', str(root), 'update-ref', '-d', 'refs/remotes/origin/main')
        for cmd in ('status', 'run', 'machine'):
            code, out, err = self.main(root, cmd, *(['--once'] if cmd != 'status' else []))
            self.assertEqual(code, 1, cmd)
            self.assertIn('There are no settings in this folder yet', err, cmd)
            self.assertNotIn('as the branch your team merges into', err, cmd)

    def test_settings_that_name_a_missing_branch_still_say_so(self):
        import json

        from helpers import repo_with_origin

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, True)
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text(json.dumps({'repo': 'o/n', 'main': 'nosuch'}))
        code, out, err = self.main(root, 'status')
        self.assertEqual(code, 1)
        self.assertIn('as the branch your team merges into', err)

    def test_doctor_says_garbled_settings_as_a_problem_not_a_refusal(self):
        from helpers import repo_with_origin

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, True)
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text('{ not json')
        code, out, err = self.main(root, 'doctor')
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith('PROBLEM '), out)
        self.assertIn('is not valid JSON', out)
        self.assertIn('Run set-up to start afresh', out)
        self.assertNotIn('refused', err)
        code, out, err = self.main(root, 'status')  # any other command still refuses
        self.assertEqual(code, 1)
        self.assertIn('refused: ', err)


if __name__ == '__main__':
    unittest.main()
