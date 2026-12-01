"""`protect --apply` reads the protection a branch already has before it sets anything, never commits to the default
branch, and says what it would do before it does it. Against the in-memory GitHub of test_protect (nothing here
reaches a network); the quick start and the guides show the look before the `--apply` form."""

import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_protect import RepoGitHub, cfg

from sfk import mergejob
from sfk.common import FactoryError

DOCS = Path(__file__).resolve().parent.parent


def owners_protection(c, checks=('ci/build', 'lint')):
    """What a stranger's own protection looks like: their checks, no owners' reviews, no restriction, admins free."""
    body = mergejob.protection(c)
    body['required_status_checks'] = {'strict': False, 'contexts': list(checks)}
    body['enforce_admins'] = False
    return body


class ProtectReadsWhatIsThere(unittest.TestCase):
    def setUp(self):
        self.c = cfg()
        self.gh = RepoGitHub()
        self.gh.prot = owners_protection(self.c)
        self.out = []

    def protect(self, **kw):
        return setup.protect(self.c, out=self.out.append, gh=self.gh, **kw)

    def said(self):
        return '\n'.join(self.out)

    def test_without_the_flag_it_refuses_and_changes_nothing_and_names_each_check_it_would_drop(self):
        before = dict(self.gh.prot)
        with self.assertRaisesRegex(FactoryError, '--replace-existing'):
            self.protect(apply=True)
        self.assertEqual(self.gh.prot, before)  # protection untouched
        self.assertEqual((self.gh.prs, self.gh.branches, self.gh.main_writes), ([], {}, []))  # and nothing else done
        self.assertIn('It requires: ci/build, lint', self.said())
        self.assertIn('would drop these required checks of yours: ci/build, lint', self.said())

    def test_the_look_says_the_same_and_changes_nothing(self):
        self.protect()
        self.assertIn('would drop these required checks of yours: ci/build, lint', self.said())
        self.assertIn('looked only: nothing was changed', self.said())
        self.assertEqual((self.gh.prs, self.gh.branches, self.gh.main_writes), ([], {}, []))

    def test_with_the_flag_the_owners_checks_are_kept_and_the_factorys_are_added(self):
        self.protect(apply=True, replace=True)
        contexts = [c['context'] for c in self.gh.prot['required_status_checks']['checks']]
        self.assertEqual(contexts[:2], ['ci/build', 'lint'])
        self.assertTrue(set(mergejob.protection(self.c)['required_status_checks']['contexts']) <= set(contexts))
        self.assertTrue(self.gh.prot['required_pull_request_reviews']['require_code_owner_reviews'])  # the rules apply
        self.assertNotIn('would drop', self.said())  # the list of dropped checks is empty after a merge
        self.assertIn('what you had is kept', self.said())

    def test_a_second_run_after_the_merge_finds_it_in_place_and_needs_no_flag(self):
        self.protect(apply=True, replace=True)
        self.out.clear()
        self.gh.merge_proposal()
        self.protect(apply=True)  # not refused: the factory's rules are in, the owner's extra checks are theirs
        self.assertIn('already protected as the factory needs it', self.said())
        self.assertEqual(self.gh.main_writes, [])

    def test_a_protection_that_is_already_what_the_factory_needs_is_not_refused(self):
        self.gh.prot = mergejob.protection(self.c)
        self.protect(apply=True)
        self.assertIn('already protected as the factory needs it', self.said())

    def test_nothing_is_ever_written_to_the_default_branch(self):
        for replace in (False, True):
            gh = RepoGitHub()
            gh.prot = owners_protection(self.c)
            with mock.patch.object(setup, 'lander_on_main', return_value='factory'):
                try:
                    setup.protect(self.c, apply=True, out=lambda *_: None, gh=gh, replace=replace)
                except FactoryError:
                    pass
            self.assertEqual(gh.main_writes, [], 'replace=%s' % replace)
            self.assertEqual(gh.files, {})


class TheOwnersFile(unittest.TestCase):
    def test_it_goes_on_a_branch_with_a_pull_request_and_the_command_says_so_before_and_after(self):
        gh, c, out = RepoGitHub(), cfg(), []
        setup.protect(c, apply=True, out=out.append, gh=gh)
        said = '\n'.join(out)
        self.assertLess(said.index('putting .github/CODEOWNERS on the branch'), said.index('opened pull request #1'))
        self.assertEqual(gh.main_writes, [])
        self.assertEqual([p['base'] for p in gh.prs], ['main'])

    def test_a_proposal_that_is_already_open_is_not_made_twice(self):
        gh, c = RepoGitHub(), cfg()
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        out = []
        setup.protect(c, apply=True, out=out.append, gh=gh)
        self.assertEqual(len(gh.prs), 1)
        self.assertTrue(any('was already proposed' in ln for ln in out), out)

    def test_with_the_set_up_pull_request_open_it_says_to_add_the_file_there_and_makes_none(self):
        gh, c, out = RepoGitHub(), cfg(), []
        gh.prs.append({'number': 9, 'head': 'factory/setup', 'base': 'main', 'title': 'Set up'})
        setup.protect(c, apply=True, out=out.append, gh=gh)
        self.assertTrue(any("Set-up's pull request #9 is still open" in ln for ln in out), out)
        self.assertEqual((len(gh.prs), gh.branches, gh.main_writes), (1, {}, []))


class AWorkflowThatStartsOnAPush(unittest.TestCase):
    def test_it_is_said_first_before_anything_is_done(self):
        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'deploy.yml').write_text('on:\n  push:\n    branches: [main]\njobs: {}\n')
        (root / '.github' / 'workflows' / 'docs.yml').write_text('on:\n  pull_request:\n')
        gh, c, out = RepoGitHub(), cfg(), []
        with mock.patch.object(setup, 'lander_on_main', return_value='factory'):
            setup.protect(c, apply=True, out=out.append, gh=gh, root=root)
        self.assertIn('starts when something is pushed to main (deploy.yml)', out[0])
        self.assertIn('protect never commits to main', out[0])
        self.assertNotIn('docs.yml', out[0])

    def test_no_such_workflow_no_sentence(self):
        root = Path(tempfile.mkdtemp())
        out = []
        with mock.patch.object(setup, 'lander_on_main', return_value='factory'):
            setup.protect(cfg(), out=out.append, gh=RepoGitHub(), root=root)
        self.assertNotIn('pushed to main', '\n'.join(out))


class TheCommandTakesTheOption(unittest.TestCase):
    def test_replace_existing_reaches_protect(self):
        import factory

        for argv, want in ((['protect'], False), (['protect', '--apply', '--replace-existing'], True)):
            with (
                mock.patch.object(setup, 'protect') as protect,
                mock.patch.object(factory, 'load_config', return_value=cfg()),
                mock.patch.object(factory, 'ready', lambda c: c),
                mock.patch.dict('os.environ', {'FACTORY_ROOT': str(Path(tempfile.mkdtemp()))}),
            ):
                import io
                from contextlib import redirect_stderr, redirect_stdout

                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    factory.main(argv)
            self.assertEqual(protect.call_args.kwargs['replace'], want, argv)


class TheGuidesShowTheLookFirst(unittest.TestCase):
    def test_every_guide_that_shows_the_apply_form_shows_the_look_before_it(self):
        for name in ('docs/QUICKSTART.md', 'docs/FIRST_HOUR.md', 'README.md'):
            text = (DOCS / name).read_text()
            apply_at = [m.start() for m in re.finditer(r'protect --apply', text)]
            self.assertTrue(apply_at, name)
            first_look = next(
                (m.start() for m in re.finditer(r'factory\.py protect\n|factory protect`|`protect` shows', text)), None
            )
            self.assertIsNotNone(first_look, '%s never shows the look' % name)
            self.assertLess(first_look, apply_at[0], '%s shows --apply before the look' % name)


if __name__ == '__main__':
    unittest.main()
