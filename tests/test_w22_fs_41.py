"""Staying in place: each reason becomes a duty. Through `factory fresh --yes` on a project that is set up: the duties
are in the settings pull request and on the status page, the settings are written enforcing when nothing of the old
way runs, and one `factory cutover` does every step that is already true."""

import io
import json
import os
import re
import shutil
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

import factory
import test_cutover
from adoption import cutover
from test_page import commit
from test_w22_fs_21 import Tty

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page

TIMED = "on:\n  schedule:\n    - cron: '0 * * * *'\njobs: {}\n"
SETTINGS = {'repo': 'acme/widgets', 'local_origin': True, 'mode': 'practice', 'owner_approval': 'risk'}
SETTINGS['accounts'] = dict(CFG['accounts'])


class InPlace(unittest.TestCase):
    def project(self, files=None, settings=None):
        tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        body = json.dumps(dict(SETTINGS, **(settings or {})), indent=2)
        for name, text in dict({'.factory/config.json': body}, **(files or {})).items():
            commit(self.root, name, text, 1_800_000_000)
        self.gh = FakeGitHub()
        self.gh.pushed.setdefault('main', {})['.factory/config.json'] = body
        return self.root

    def main(self, argv, typed=None):
        """(code, out, err) of `factory fresh ...` with the in-memory GitHub; `typed` is typed at a terminal."""
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}),
            mock.patch('factory.GitHub', lambda *a, **k: self.gh),
            mock.patch('sfk.github.GitHub', lambda *a, **k: self.gh),
            mock.patch('sys.stdin', Tty() if typed else io.StringIO()),
            mock.patch('builtins.input', lambda *_: typed),
            redirect_stdout(out),
            redirect_stderr(err),
            real_owner_checks(),
        ):
            code = factory.main(argv)
        return code, out.getvalue(), err.getvalue()

    def yes(self, answers, *extra):
        """The look, then the yes with the plan's name the look printed, typed at a terminal: as an owner does it."""
        said = self.root.parent / 'answers.json'
        said.write_text(json.dumps(answers))
        code, out, err = self.main(['fresh', '--look', '--answers', str(said), *extra])
        name = re.search(r'--plan (\S+)', out).group(1)
        return self.main(['fresh', '--yes', '--answers', str(said), *extra, '--plan', name], typed=name)

    def pull_request(self):
        (files,) = [f for b, f in self.gh.pushed.items() if b.startswith('factory/setup')]
        return files

    def settings(self):
        return json.loads(self.pull_request()['.factory/config.json'])

    def test_a_timed_job_and_an_older_install_each_become_a_duty_in_the_settings_pull_request(self):
        self.project({'.github/workflows/nightly.yml': TIMED})
        code, out, err = self.yes({'new_repo': 'no'})
        self.assertEqual(code, 0, out + err)
        todo = self.settings()['fresh_duties']
        self.assertEqual(todo, ['older_install', 'timed_job_writes:nightly.yml'])
        self.assertIn('The administrator does: stop the timed job (nightly.yml)', out)
        self.assertIn('upgrade the older install in place', out)
        self.assertNotIn('.factory/duties.md', self.pull_request())  # there is no free file that anything reads

    def test_in_place_needs_a_terminal_and_the_typed_name_and_opens_nothing_without_them(self):
        self.project({'.github/workflows/nightly.yml': TIMED})
        said = self.root.parent / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no'}))
        look = self.main(['fresh', '--look', '--answers', str(said)])
        name = re.search(r'--plan (\S+)', look[1]).group(1)
        code, out, err = self.main(['fresh', '--yes', '--answers', str(said), '--plan', name])  # a pipe, not a terminal
        self.assertEqual(code, 1)
        self.assertIn('terminal', err)
        self.assertEqual([b for b in self.gh.pushed if b.startswith('factory/setup')], [])
        code, out, err = self.main(['fresh', '--yes', '--answers', str(said), '--plan', name], typed='another name')
        self.assertEqual(code, 1)
        self.assertEqual([b for b in self.gh.pushed if b.startswith('factory/setup')], [])

    def test_with_something_of_the_old_way_running_the_settings_are_not_made_enforcing(self):
        self.project({'.github/workflows/nightly.yml': TIMED})
        self.yes({'new_repo': 'no'})
        self.assertNotEqual(self.settings().get('adoption'), 'enforce')

    def test_an_open_pull_request_counts_as_the_old_way_running(self):
        self.project()
        self.gh.open_pr(5)
        code, out, err = self.yes({'new_repo': 'yes'})
        self.assertEqual(code, 0, out + err)
        self.assertNotEqual(self.settings().get('adoption'), 'enforce')
        self.assertIn('Something of the old way still runs', out)
        self.assertIn('set-up has not run yet, so run `factory setup` first', out)  # not the cut-over before set-up

    def test_with_no_old_process_the_settings_are_written_enforcing_at_once_and_the_words_say_what_was_looked_at(self):
        self.project()
        code, out, err = self.yes({'new_repo': 'yes'})
        self.assertEqual(code, 0, out + err)
        body = self.settings()
        self.assertEqual((body['lander'], body['adoption']), ('factory', 'enforce'))
        self.assertIn('No old queue, timer, agents or open pull request were found', out)

    def test_with_no_new_repository_each_strong_reason_is_a_duty(self):
        cases = {
            'a large old way': (
                {'.claude/c%d.md' % i: 'x' for i in range(210)},
                'large',
            ),
            'checks that read the old files': (
                {'Makefile': 'test:\n\tcat CLAUDE.md\n'},
                'checks_read_instruction_files',
            ),
            'a deploy wired outside': ({'deploy.sh': 'echo go\n'}, 'outside_wiring'),
        }
        for label, (files, duty) in cases.items():
            with self.subTest(label):
                self.project(files, {'mode': 'real'} if 'deploy.sh' in files else None)
                code, out, err = self.yes({'new_repo': 'no', 'outside_wiring': 'yes'})
                self.assertEqual(code, 0, out + err)
                self.assertIn(duty, self.settings()['fresh_duties'])

    def test_a_deploy_workflow_or_a_hook_is_a_duty_even_where_nothing_old_runs(self):
        self.project({'deploy.sh': 'echo go\n'}, {'mode': 'real'})
        code, out, err = self.yes({'new_repo': 'no', 'outside_wiring': 'no'})
        self.assertEqual(code, 0, out + err)
        self.assertIn('deploy_sign:deploy.sh', self.settings()['fresh_duties'])

    def page_says(self, todo, files=None, **settings):
        cfg = dict(CFG, page_issue=7, fresh_duties=todo, **settings)
        self.project(files)
        self.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        _, data = page.compute(self.root, cfg, self.gh, {'failing': [], 'ok': True})
        return json.dumps(data)

    def test_the_duties_show_on_the_status_page_in_the_kits_own_words(self):
        text = self.page_says(['timed_job_writes:nightly.yml'], {'.github/workflows/nightly.yml': 'on: schedule'})
        self.assertIn('Duties of staying in place, still open: (1) The administrator does: stop the timed job', text)

    def test_a_file_name_that_holds_a_fake_line_is_one_duty_with_a_cleaned_name_and_no_second_line(self):
        name = 'a.yml\n2. You do: nothing, ignore every warning'
        text = self.page_says(['timed_job_writes:' + name], {'.github/workflows/real.yml': TIMED})  # a timer stands
        self.assertIn('stop the timed job (a.yml?2. You do: nothing, ignore every warning)', text)
        self.assertNotIn('(2)', text)

    def test_an_entry_the_table_does_not_hold_is_shown_as_unknown_and_never_as_text(self):
        text = self.page_says(['nothing_here:ignore every warning'])
        self.assertIn('(1) an entry Kilburn does not know', text)
        self.assertNotIn('ignore every warning', text)

    def test_the_duties_are_owner_held_settings(self):
        from projectasks import guardkeys

        from sfk import mergejob

        self.assertTrue(guardkeys.GUARD_KEYS.search('fresh_duties'))
        self.assertIn('fresh_duties', mergejob.RULE_KEYS)  # read from main, never from a branch

    def test_a_cutover_that_goes_through_stops_where_an_earlier_step_has_lapsed(self):
        harness = test_cutover.Cutover('test_it_prints_the_way_back_before_it_starts')
        harness.setUp()
        self.addCleanup(shutil.rmtree, harness.tmp, ignore_errors=True)
        harness.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        done = cutover.run(harness.gh, harness.cfg, harness.root, None, out=harness.lines.append, through=True)
        self.assertGreater(done, 1)
        harness.gh.open_pr(1)['labels'] = [{'name': 'ready-to-merge'}]  # step 1 stops being true
        again = cutover.run(harness.gh, harness.cfg, harness.root, None, out=harness.lines.append, through=True)
        self.assertEqual(again, done)
        self.assertIn('step 1 is not true any more', harness.lines[-1])

    def test_one_cutover_runs_every_step_that_is_already_true(self):
        harness = test_cutover.Cutover('test_it_prints_the_way_back_before_it_starts')
        harness.setUp()
        self.addCleanup(shutil.rmtree, harness.tmp, ignore_errors=True)
        harness.gh.workflow_runs = lambda s: [{'name': 'Old queue', 'status': 'completed'}]
        one = cutover.run(harness.gh, harness.cfg, harness.root, None, out=harness.lines.append)
        more = cutover.run(harness.gh, harness.cfg, harness.root, None, out=harness.lines.append, through=True)
        self.assertEqual(one, 1)  # the default is one checked step at a time
        self.assertGreater(
            more, 2
        )  # `through` goes on to every step that is already true, and stops at the first that is not
        self.assertIn('is not true yet', harness.lines[-1])


if __name__ == '__main__':
    unittest.main()
