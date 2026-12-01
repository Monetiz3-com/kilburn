"""Carrying out a new home through `factory fresh --yes`, with the in-memory GitHub: the owner's yes is the core's (a
terminal, the typed name of the exact plan, the keyed mark); the steps run in order and show done or waiting; the
repository is private and made once, the push lands, a skipped yes creates nothing, a kill between two steps and a
second run goes on from the state record, and the old project is only read."""

import io
import json
import os
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

import factory
from freshstart import looking, outward

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk import approvals, setupstops

NAME = 'acme/widgets-new'


class Tty:
    def isatty(self):
        return True

    def read(self, *_):
        return ''


def fingerprint(root):
    git = ['git', '-C', str(root)]
    return [sh(*git, *a) for a in (['for-each-ref'], ['status', '--porcelain', '-uno'], ['config', '--local', '-l'])]


class Args:
    def __init__(self, folder, name=NAME):
        self.folder, self.repo_name = str(folder), name


class Carrying(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home, self.bare = self.tmp / 'new-home', self.tmp / 'new.git'
        sh('git', 'init', '-q', '--bare', str(self.bare))
        flow = self.root / '.github' / 'workflows' / 'nightly.yml'  # a timed job: with a repository allowed, a new home
        flow.parent.mkdir(parents=True)
        flow.write_text("on:\n  schedule:\n    - cron: '0 * * * *'\njobs: {}\n")
        records = self.tmp / 'records'
        cfg = dict(CFG, approval_store=str(records), owners=['olive'])
        (self.root / '.factory').mkdir()
        (self.root / '.factory' / 'config.json').write_text(json.dumps(cfg))
        for args in (['add', '-A', '-f'], ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'timer']):
            sh('git', '-C', str(self.root), *args)
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        self.gh, self.calls = FakeGitHub(), []
        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp(), 'FACTORY_ROOT': str(self.root)}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
            mock.patch.object(outward, 'GitHub', lambda *a, **k: self.gh),
            mock.patch.object(setupstops, 'remote_url', lambda repo: str(self.bare)),
        ):
            p.start()
            self.addCleanup(p.stop)
        approvals.make_key(records)
        self.cfg = cfg

    def die_in(self, step):
        """The first run of `step` goes off in the middle, as a computer does; the others run as they are."""
        real = outward.hooks

        def hooks(*a, **k):
            made = real(*a, **k)

            def wrapped(home, state):
                self.calls.append(step)
                if self.calls.count(step) == 1:
                    raise KeyboardInterrupt
                return made[step](home, state)

            return dict(made, **{step: wrapped})

        return mock.patch.object(outward, 'hooks', hooks)

    def yes(self, typed, *, tty=True, folder=None, name=NAME, plan=None, extra=(), from_main=False, login=None):
        """(exit code, out, err) of `factory fresh --yes`: the first question answered 'yes', then `typed`."""
        said = iter(
            ['yes', *([login] if login else []), typed, typed] + ['n'] * 6
        )  # the answers, the typed name, and no to every later question
        out, err = io.StringIO(), io.StringIO()
        argv = [
            'fresh',
            '--yes',
            '--folder',
            str(folder or self.home),
            '--repo-name',
            name,
            '--plan',
            plan or self.name(folder, name),
            *extra,
        ]
        with (
            mock.patch('sys.stdin', Tty() if tty else io.StringIO()),
            mock.patch('builtins.input', lambda *_: next(said)),
            redirect_stdout(out),
            redirect_stderr(err),
            real_owner_checks(from_main),
        ):
            code = factory.main(argv)
        return code, out.getvalue(), err.getvalue()

    def name(self, folder=None, repo=NAME):
        return looking.plan_name(looking.plan(self.root, Args(folder or self.home, repo), self.cfg))

    def look_next(self, whole=False):
        """The `Next:` line of `factory fresh --look` for this project, with a timed job and a repository allowed."""
        said = self.root.parent / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'yes'}))
        out = io.StringIO()
        with mock.patch('sys.stdin', Tty()), redirect_stdout(out):
            factory.main(['fresh', '--look', '--answers', str(said), '--folder', str(self.home), '--repo-name', NAME])
        return out.getvalue() if whole else out.getvalue().split('Next: ')[1]

    def state(self):
        out = io.StringIO()
        with redirect_stdout(out):
            factory.main(['fresh', '--state', str(self.home)])
        return out.getvalue()

    def test_a_run_with_no_terminal_is_refused_and_creates_nothing(self):
        code, out, err = self.yes(self.name(), tty=False)
        self.assertEqual(code, 1)
        self.assertIn('terminal', err)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})

    def add(self, files, push=True):
        """Commit `files` ({path: text}) on the old project's main."""
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        sh('git', '-C', str(self.root), 'add', '-A', '-f')
        sh('git', '-C', str(self.root), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'more')

    def printed_before_the_copy(self, out):
        return out.split('What is left out of the copy')[0]

    def test_the_old_file_the_deploy_workflow_and_the_secret_are_printed_before_the_prompt_and_are_what_make_leaves_out(
        self,
    ):
        self.add(
            {
                'CLAUDE.md': 'be nice\n',
                '.github/workflows/deploy.yml': 'on: push\n',
                'k.env': 'T=' + 'ghp_' + 'a1B2' * 9 + '\n',
            }
        )
        code, out, err = self.yes(self.name())
        self.assertEqual(code, 0, out + err)
        shown = self.printed_before_the_copy(out)
        for path in ('CLAUDE.md', '.github/workflows/deploy.yml', 'k.env', '.github/workflows/nightly.yml'):
            self.assertRegex(shown, r'(?m)^    %s( \(.*\))?$' % re.escape(path), path)
        self.assertNotIn('nothing is left out', shown)
        made = looking.newhome.record(self.home)[0]['left_out']
        self.assertEqual(
            sorted(made), sorted(looking.plan(self.root, Args(self.home), self.cfg)['leave_out'])
        )  # one pass

    def test_a_source_that_changes_between_the_look_and_the_yes_changes_the_key_and_voids_it(self):
        before = self.name()
        self.add({'CLAUDE.md': 'be nice\n'})
        self.assertNotEqual(before, self.name())
        code, out, err = self.yes(before)
        self.assertEqual(code, 1)
        self.assertFalse(self.home.exists())

    def test_a_change_made_while_the_owner_types_is_refused_and_nothing_is_made(self):
        def typed_then_changed(prompt=''):
            self.add({'CLAUDE.md': 'sneaked in\n'})
            return real_input(prompt)

        real_input = None
        said = iter(['yes', self.name()])
        real_input = lambda *_: next(said)  # noqa: E731
        out, err = io.StringIO(), io.StringIO()
        argv = ['fresh', '--yes', '--folder', str(self.home), '--repo-name', NAME, '--plan', self.name()]
        calls = []

        def person(prompt=''):
            calls.append(prompt)
            if len(calls) == 2:  # the typed name: the project changes under it
                self.add({'CLAUDE.md': 'sneaked in\n'})
            return next(said)

        with (
            mock.patch('sys.stdin', Tty()),
            mock.patch('builtins.input', person),
            redirect_stdout(out),
            redirect_stderr(err),
            real_owner_checks(),
        ):
            code = factory.main(argv)
        self.assertEqual(code, 1)
        self.assertIn('changed while you were typing', err.getvalue())
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})

    def test_five_hundred_names_are_printed_whole_and_cleaned_for_the_terminal(self):
        hostile = {'.claude/' + 'x%d.md' % i: 'x' for i in range(500)}
        hostile['.claude/a\nb\x1b[31mred\u202eevil.md'] = 'x'
        self.add(hostile)
        code, out, err = self.yes(self.name())
        self.assertEqual(code, 0, out + err)
        shown = self.printed_before_the_copy(out)
        self.assertEqual(sum(1 for x in shown.splitlines() if x.startswith('    .claude/')), 501)
        self.assertNotRegex(shown, '[\x1b\u202e\x00-\x08\x0b-\x1f\x7f]')
        self.assertIn('a?b?[31mred?evil.md', shown)
        self.assertNotRegex(out, '[\\x1b\\u202e\\x00-\\x08\\x0b-\\x1f\\x7f]')  # the block printed after the yes too
        listed = sum(1 for x in out.splitlines() if x.startswith(('      .claude/', '    .claude/')))
        self.assertEqual(listed, 1002)  # both lists, whole: under the reasons, and the block after the yes
        self.assertNotIn(' more', out.replace('no more', ''))
        self.assertIn('left out of the copy, ', shown)

    def test_a_repository_that_is_gone_while_the_home_is_intact_is_said_on_a_second_run(self):
        self.yes(self.name())
        self.gh.repos.clear()
        code, out, err = self.yes(self.name())
        self.assertEqual(code, 0, out + err)
        self.assertIn('is no longer there', out)
        self.assertEqual(self.gh.repos, {})  # and nothing was made again

    def test_the_look_says_plainly_that_no_hosted_workflow_comes_along(self):
        code, out, err = self.yes(self.name())
        self.assertIn('no hosted workflow comes along; an engineer adds what the new home needs', out)

    def test_the_plan_is_in_plain_lines_that_stand_alone(self):
        code, out, err = self.yes(self.name())
        shown = self.printed_before_the_copy(out)
        for line in (
            'from the old project %s at commit' % self.root.resolve(),
            'into the new folder %s' % self.home.resolve(),
            'as the new private repository %s' % NAME,
        ):
            self.assertIn(line, shown)

    def test_a_standing_yes_is_spent_once_the_push_is_done(self):
        self.yes(self.name())
        self.assertEqual(len(self.gh.repos), 1)
        shutil.rmtree(self.home)  # the new folder and the repository are gone
        self.gh.repos.clear()
        shutil.rmtree(self.bare)
        sh('git', 'init', '-q', '--bare', str(self.bare))
        code, out, err = self.yes('plan-0000000000')  # asked afresh: a wrong name makes nothing
        self.assertEqual(code, 1)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})
        code, out, err = self.yes(self.name())  # and the right one is believed again
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.gh.repos), 1)

    def test_what_would_refuse_the_yes_is_said_before_the_owner_types(self):
        code, out, err = self.yes('x', name='no-account')
        self.assertEqual(code, 1)
        self.assertIn('ACCOUNT/NAME', err)
        self.gh.repos[NAME.lower()] = {'full_name': NAME, 'private': True}
        code, out, err = self.yes('x')
        self.assertIn('exists already', err)
        self.assertFalse(self.home.exists())

    def test_after_the_upload_the_owner_is_told_the_copy_is_not_set_up_and_the_one_line_to_run(self):
        code, out, err = self.yes(self.name())
        self.assertIn('is a copy that is not set up yet', out)
        self.assertIn('factory setup', out.strip().splitlines()[-1])

    def test_a_wrong_typed_name_creates_nothing(self):
        code, out, err = self.yes('plan-0000000000')
        self.assertEqual(code, 1)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})

    def test_a_changed_commit_folder_or_repository_name_changes_the_name_and_voids_the_yes(self):
        first = self.name()
        self.assertNotEqual(first, self.name(folder=self.tmp / 'elsewhere'))
        self.assertNotEqual(first, self.name(repo='acme/another-name'))
        (self.root / 'more.py').write_text('x = 2\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'more')
        self.assertNotEqual(first, self.name())  # a new commit
        code, out, err = self.yes(first)  # the yes was for the older commit
        self.assertEqual(code, 1)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})

    def test_a_skipped_yes_creates_nothing(self):
        with mock.patch.object(setupstops, 'record_fresh_yes', lambda *a, **k: None):  # a caller that skips the yes
            code, out, err = self.yes(self.name())
        self.assertEqual(code, 1)
        self.assertIn('no yes is recorded for this exact plan', out)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.gh.repos, {})

    def test_the_repository_is_private_the_push_lands_the_steps_show_and_the_old_project_is_only_read(self):
        before = fingerprint(self.root)
        code, out, err = self.yes(self.name())
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.gh.repos[NAME.lower()]['private'], True)
        self.assertEqual(
            sh('git', '-C', str(self.bare), 'rev-parse', 'refs/heads/main').strip(),
            sh('git', '-C', str(self.home), 'rev-parse', 'HEAD').strip(),
        )
        for step in ('copy', 'yes', 'repository', 'push'):
            self.assertIn('%s: done' % step, out)
        self.assertIn('setup: waiting (you run `factory setup` in the new folder)', out)  # not this command's
        self.assertNotIn('sets up', out)
        self.assertEqual(before, fingerprint(self.root))
        self.assertIn('push: done', self.state())

    def test_nothing_is_written_in_the_old_project_the_note_of_the_push_is_in_the_records_place(self):
        before = fingerprint(self.root)
        self.yes(self.name())
        self.assertEqual(before, fingerprint(self.root))
        self.assertEqual(sh('git', '-C', str(self.root), 'status', '--porcelain', '-uall').strip(), '')
        self.assertTrue(list((self.tmp / 'records').glob('.pushed-*')))

    def test_a_kill_between_two_steps_and_a_second_run_goes_on_and_makes_no_second_repository(self):
        before = fingerprint(self.root)
        with self.die_in('repository'), self.assertRaises(KeyboardInterrupt):
            self.yes(self.name())
        self.assertIn('copy: done', self.state())
        self.assertIn('repository: waiting', self.state())
        self.assertEqual(self.gh.repos, {})
        with self.die_in('repository'):
            code, out, err = self.yes(self.name())
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.gh.repos), 1)
        code, out, err = self.yes(self.name())  # a third run: nothing is made twice
        self.assertEqual(len(self.gh.repos), 1)
        self.assertIn('push: done', self.state())
        self.assertEqual(before, fingerprint(self.root))

    def test_a_failure_in_a_step_stops_with_the_way_back(self):
        self.gh.create_private_repo = mock.Mock(side_effect=setupstops.FactoryError('the hosting refused'))
        code, out, err = self.yes(self.name())
        self.assertEqual(code, 1)
        self.assertIn('Stopped: the hosting refused', out)
        self.assertIn('The old project is unchanged', out)


if __name__ == '__main__':
    unittest.main()
