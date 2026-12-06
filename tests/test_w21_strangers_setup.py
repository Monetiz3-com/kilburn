"""A stranger's first set-up, through the real interview with someone typing: it asks for what it cannot find, and
says what it needs to hear, before it refuses."""

import json
import os
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from onboarding import firstrun, wizard

from fake import FakeGitHub
from helpers import no_fetch, repo_with_origin
from sfk.common import FactoryError

TYPED = (  # what is answered to which question: by a word of its prompt
    ('lands work', 'acme-lander'),
    ('signed in with', 'acme-runner'),
    ('builder AI', 'acme-builder'),
    ('reviewing AI', 'acme-reviewer'),
    ('approve under', 'acme-owner'),
    ('When a change is merged', 'no'),  # Enter alone asks again, so a person types these two
    ('Can this project', 'no'),
    ('Write it', 'y'),
)


class Someone(unittest.TestCase):
    """A person at a terminal: `says` maps a word of a prompt to the reply; everything else is Enter."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.asked, self.lines = [], []

    def project(self, files):
        for name, text in files.items():
            f = self.root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text)
        test_wizard.sh('git', '-C', str(self.root), 'add', '-A')
        test_wizard.sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'files')

    def run_(self, says=(), **kw):
        table = tuple(says) + (('Is this the repository you mean', 'yes'),) + TYPED

        def ask(prompt):
            self.asked.append(prompt)
            return next((reply for word, reply in table if word in prompt), '')

        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        return wizard.run(
            self.root,
            ask=ask,
            out=self.lines.append,
            env={},
            prove=kw['prove'] if 'prove' in kw else (lambda *a: []),
            gh=(runner, builder),
        )

    def written(self):
        return json.loads((self.root / '.factory' / 'config.json').read_text())


CODE = {'app.rb': 'puts 1\n', 'spec/app_spec.rb': 'describe 1\n'}  # tests, and no runner the kit knows


class WhenItCannotFindHowTheTestsRun(Someone):
    def test_it_asks_for_the_command_there_and_then_and_uses_the_answer(self):
        self.project(CODE)
        self.run_([('could not find how your tests run', 'bundle exec rspec'), ('GitHub repository', 'acme/widgets')])
        self.assertTrue([q for q in self.asked if 'I could not find how your tests run' in q], self.asked)
        self.assertEqual(self.written()['test_cmd'], 'bundle exec rspec')

    def test_a_blank_answer_is_said_and_asked_again_and_the_refusal_says_what_a_usable_one_looks_like(self):
        self.project(CODE)
        with self.assertRaises(FactoryError) as caught:
            self.run_([('GitHub repository', 'acme/widgets')])
        self.assertIn('name the command that runs your tests, like make test', str(caught.exception))
        self.assertEqual(len([q for q in self.asked if 'could not find how your tests run' in q]), 3)

    def test_a_project_with_no_code_is_not_asked_for_one(self):
        test_wizard.sh('git', '-C', str(self.root), 'rm', '-rq', '.')
        test_wizard.sh('git', '-C', str(self.root), 'commit', '-qm', 'empty')
        self.run_([('GitHub repository', 'acme/widgets')])
        self.assertFalse([q for q in self.asked if 'could not find how your tests run' in q], self.asked)


class WhenTheTestsAreOnlyUnittestFiles(Someone):
    APP = {
        'app.py': 'def greet(n):\n    return "hi " + n\n',
        'tests/test_app.py': (
            'import os\nimport sys\nimport unittest\n\nsys.path.insert(0, os.getcwd())\nfrom app import greet\n\n\n'
            'class T(unittest.TestCase):\n    def test_g(self):\n        self.assertEqual(greet("a"), "hi a")\n'
        ),
    }

    def test_the_standard_librarys_runner_is_found_proved_and_not_asked_for(self):
        self.project(self.APP)
        self.run_([('GitHub repository', 'acme/widgets'), ('Send the settings', 'n')], prove=None)  # the real proof
        self.assertFalse([q for q in self.asked if 'could not find how your tests run' in q], self.asked)
        self.assertEqual(self.written()['test_cmd'], 'python3 -m unittest discover -s tests -p "test_*.py"')
        said = ' '.join(self.lines)
        self.assertIn('Running the tests on the project as it is', said)  # proved as any test command is
        self.assertIn('Breaking your code on purpose in a scratch copy', said)
        self.assertNotIn('PROBLEM The test', said)  # it passed, and failed on the planted fault

    def test_a_pytest_file_that_only_mentions_unittest_is_not_given_the_unittest_runner(self):
        self.project(
            {
                'app.py': 'x = 1\n',
                'tests/test_app.py': 'from unittest import mock\n\n\ndef test_x():\n    assert mock\n',
            }
        )
        self.assertEqual(firstrun.unittest_command(self.root), '')
        self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        self.assertTrue([q for q in self.asked if 'could not find how your tests run' in q], self.asked)

    def test_a_root_level_test_case_and_one_imported_by_name_are_found(self):
        self.project({'test_app.py': 'import unittest\n\n\nclass T(unittest.TestCase):\n    pass\n'})
        self.assertEqual(firstrun.unittest_command(self.root), 'python3 -m unittest discover -s . -p "test_*.py"')
        (self.root / 'test_app.py').unlink()
        self.project({'tests/test_b.py': 'from unittest import TestCase\n\n\nclass B(TestCase):\n    pass\n'})
        self.assertEqual(firstrun.unittest_command(self.root), 'python3 -m unittest discover -s tests -p "test_*.py"')

    def test_a_project_with_no_unittest_files_is_still_asked(self):
        self.project({'app.py': 'x = 1\n', 'tests/test_app.rb': 'describe\n'})
        self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        self.assertTrue([q for q in self.asked if 'could not find how your tests run' in q], self.asked)


class TheRepositoryQuestion(Someone):
    def test_a_folder_with_no_github_address_says_so_and_a_blank_refusal_gives_an_example(self):
        with self.assertRaises(FactoryError) as caught:
            self.run_([('could not find how your tests run', 'make test')])
        first = [q for q in self.asked if q.startswith('GitHub repository')][0]
        self.assertIn('this folder has no GitHub address of its own', first)
        self.assertIn('like acme/widgets', str(caught.exception))
        self.assertIn('no usable answer to "GitHub repository', str(caught.exception))  # which question it was

    def test_a_folder_whose_origin_is_on_github_proposes_it(self):
        no_fetch(self)
        test_wizard.sh(
            'git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git'
        )
        self.run_([('could not find how your tests run', 'make test')])
        first = [q for q in self.asked if q.startswith('GitHub repository')]
        self.assertFalse(first, self.asked)  # the kit's own answer is usable: nobody is asked
        self.assertEqual(self.written()['repo'], 'acme/widgets')


class TheToolsItFindsAreNamedAsThePagesNameThem(Someone):
    def said(self, installed):
        with mock.patch.object(firstrun.shutil, 'which', lambda name, *a, **k: name if name in installed else None):
            self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        return [x for x in self.lines if 'will write and build' in x][0]

    def test_a_tool_that_is_not_there_is_said_so_with_the_page_that_says_how_to_install_it(self):
        line = self.said({'claude'})
        self.assertIn(
            'I found Claude Code; Codex is not installed on this computer '
            '(install it from its own site, then sign in once; '
            'docs/FIRST_HOUR.md lists what the factory needs), so',
            line,
        )
        self.assertIn('so Claude Code will write and build and Codex will review', line)
        self.assertNotIn('gpt', line)

    def test_both_found_says_both_and_names_nothing_missing(self):
        line = self.said({'claude', 'codex'})
        self.assertIn('I found Claude Code and Codex, so Claude Code will write and build and Codex will review', line)
        self.assertNotIn('not installed', line)

    def test_none_found_says_none_found_not_a_default_as_a_finding(self):
        line = self.said(set())
        self.assertIn('I found neither; Claude Code and Codex are not installed on this computer', line)
        self.assertNotIn('I found Claude Code', line)


class DoctorBeforeAnySettings(Someone):
    def says(self):
        from test_command_exit_codes import run as factory

        return factory(self.root, ['doctor'], {})[1]

    def test_after_a_refused_set_up_it_says_none_finished_and_does_not_claim_a_pull_request(self):
        said = self.says()
        self.assertIn('There are no settings in this folder yet', said)
        self.assertIn(
            'No set-up has finished here (a refused or look-only one keeps nothing but a log of what GitHub '
            'answered): run set-up',
            said,
        )
        self.assertNotIn('Merge the settings pull request', said)

    def test_when_origin_cannot_be_asked_it_says_both_ways_in_plain_words(self):
        test_wizard.sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        said = self.says()
        self.assertIn(
            'If set-up has not finished (a refused or look-only one keeps nothing), run set-up with gh signed in', said
        )
        self.assertIn('if its settings pull request is open, merge it and pull main', said)

    def test_an_origin_that_does_not_answer_in_time_is_the_unreachable_case_not_a_wait(self):
        from commandline import refusals

        slow = types.SimpleNamespace(returncode=124, stdout='', stderr='')  # what a timeout returns
        with (
            mock.patch.object(refusals, 'run', lambda cmd, **kw: slow if kw.get('timeout') else None),
            mock.patch.object(refusals, 'project_root', lambda: self.root),  # a project's folder, not the kit's own
        ):
            said = refusals.no_settings()
        self.assertIn('if its settings pull request is open, merge it and pull main', said)

    def test_with_a_settings_branch_on_origin_it_says_the_pull_request_waits(self):
        test_wizard.sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:refs/heads/factory/setup')
        said = self.says()
        self.assertIn('Merge the settings pull request that set-up opened, pull main, then try again', said)
        self.assertNotIn('No set-up has finished', said)


class InstallBeforeSetUp(Someone):
    def install(self, *extra):
        home = self.tmp / 'home'
        home.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(('FACTORY_', 'CODEX_', 'CLAUDE_'))}
        env['HOME'] = str(home)
        factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        r = subprocess.run(
            [sys.executable, str(factory), 'install', '--tool', 'codex', *extra],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )
        return r, home

    def test_it_refuses_in_plain_words_and_writes_nothing_outside_the_project(self):
        r, home = self.install()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(
            'Set-up has not been run in this folder, and install may write into a folder shared by every project '
            '(your home folder)',
            r.stderr,
        )
        self.assertIn('--before-set-up', r.stderr)
        self.assertEqual(list(home.iterdir()), [])

    def test_with_the_named_flag_it_says_where_it_writes_before_it_writes_there(self):
        r, home = self.install('--before-set-up')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(
            'To undo it, delete the folders named factory-flow-... there', r.stdout
        )  # what a person can do after
        said, wrote = r.stdout.index('outside this project'), r.stdout.index('install codex:')
        self.assertLess(said, wrote)
        self.assertTrue((home / '.codex' / 'skills').is_dir())


class WhenNoOneIsTyping(Someone):
    def test_input_that_ends_says_the_question_and_that_set_up_asks_at_a_terminal(self):
        def ask(prompt):
            raise EOFError

        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root, ask=ask, out=self.lines.append, env={}, prove=lambda *a: [], gh=(FakeGitHub(), FakeGitHub())
            )
        self.assertIn('input ended before "GitHub repository', str(caught.exception))
        self.assertIn('set-up asks at a terminal, run it there', str(caught.exception))


class WhenThePullRequestIsRefusedAtTheEnd(Someone):
    def test_the_refusal_names_the_repository_and_the_missing_right(self):
        def refused(*a, **k):
            raise FactoryError('that account is not allowed to do this')

        with mock.patch.object(wizard.publishing, 'publish', refused):
            self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        said = ' '.join(self.lines)
        self.assertIn(
            'that account is not allowed to do this (set-up needs the right to open pull requests in acme/widgets)',
            said,
        )

    def test_nothing_was_kept_names_the_one_file_that_stays(self):
        log = self.root / '.factory' / 'runs' / 'github-errors.log'

        def refused(*a, **k):
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text('403\n')  # what the GitHub client leaves when it is refused
            raise FactoryError('that account is not allowed to do this')

        with mock.patch.object(wizard.publishing, 'publish', refused):
            self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        said = ' '.join(self.lines)
        self.assertIn(
            'Nothing in your project was kept: your files are as they were before set-up. '
            'In your project only .factory/runs/github-errors.log stays',
            said,
        )
        self.assertTrue(log.exists())

    def test_with_nothing_left_behind_nothing_is_named(self):
        def refused(*a, **k):
            raise FactoryError('that account is not allowed to do this')

        with mock.patch.object(wizard.publishing, 'publish', refused):
            self.run_([('GitHub repository', 'acme/widgets'), ('could not find how', 'make test')])
        self.assertNotIn(' stays', ' '.join(self.lines))


class WhenGitHubCannotBeReached(Someone):
    """Found out before the questions (the tool signed in) and as soon as the repository is named (it exists, and this
    account may write to it): said in a stranger's words, with the way on that keeps nothing."""

    def gh(self, signed_in=True, repo_ok=True):
        real = wizard.run_command

        def run(cmd, *a, **k):
            if cmd[:3] == ['gh', 'auth', 'status']:
                return types.SimpleNamespace(returncode=0 if signed_in else 1, stdout='', stderr='')
            if cmd[:2] == ['gh', 'api'] and cmd[2].startswith('repos/'):
                return types.SimpleNamespace(returncode=0 if repo_ok else 1, stdout='true\n' * repo_ok, stderr='')
            return real(cmd, *a, **k)

        return run

    def stuck(self, **kw):
        runs = self.gh(**kw)
        with mock.patch.object(wizard, 'run_command', runs):
            return wizard._run(self.root, ask=self.ask, out=self.lines.append, env={}, prove=lambda *a: [])

    def ask(self, prompt):
        self.asked.append(prompt)
        return next(
            (
                r
                for w, r in (
                    ('GitHub repository', 'acme/widgets'),
                    ('keeping nothing', self.dry),
                    ('could not find how', 'make test'),
                    ('Send the settings', 'n'),
                )
                + TYPED
                if w in prompt
            ),
            '',
        )

    dry = 'n'

    def test_not_signed_in_is_said_before_the_first_question_and_stops_unless_a_dry_look_is_chosen(self):
        with self.assertRaises(FactoryError) as caught:
            self.stuck(signed_in=False)
        self.assertIn('not signed in to GitHub', self.asked[0])  # the very first thing said
        self.assertIn('gh auth login', self.asked[0])
        self.assertIn('not signed in to GitHub', str(caught.exception))
        self.assertEqual(len(self.asked), 1)

    def test_a_repository_that_is_not_there_is_said_as_soon_as_it_is_named(self):
        with self.assertRaises(FactoryError):
            self.stuck(repo_ok=False)
        self.assertTrue(self.asked[0].startswith('GitHub repository'))
        self.assertIn('no repository acme/widgets that this account can write to', self.asked[1])
        self.assertEqual(len(self.asked), 2)  # before the account questions

    def test_a_dry_look_goes_on_through_the_questions_and_keeps_nothing(self):
        self.dry = 'y'
        self.assertEqual(self.stuck(repo_ok=False), 1)
        said = [x for x in self.lines if x.startswith('nothing written')]  # a dry look is never offered the write
        self.assertTrue(said and 'run set-up again in this folder' in said[0], self.lines)  # and says what is next
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertEqual(
            test_wizard.sh('git', '-C', str(self.root), 'status', '--porcelain'), ''
        )  # nothing kept at all

    def test_a_stray_answer_at_the_dry_look_question_is_asked_again_not_read_as_no(self):
        replies = iter(['maybe', 'y'])

        def ask(prompt):
            self.asked.append(prompt)
            if 'keeping nothing' in prompt:
                return next(replies)
            return 'acme/widgets' if prompt.startswith('GitHub repository') else ''

        self.ask = ask
        with self.assertRaises(FactoryError):  # the second answer is y: it goes on, then a blank test command stops it
            self.stuck(repo_ok=False)
        again = [q for q in self.asked if 'keeping nothing' in q]
        self.assertEqual(len(again), 2, self.asked)  # the first answer was not y or n: asked again
        self.assertIn('n, or Enter, stops here', again[0])

    def test_nothing_is_said_when_github_is_reached(self):
        self.stuck()
        self.assertNotIn('keeping nothing', ' '.join(self.asked))
        self.assertEqual(self.written()['repo'], 'acme/widgets')


if __name__ == '__main__':
    unittest.main()
