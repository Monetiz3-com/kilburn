"""The owner's life after a landing, found by the extra round on the fourth landing: each case is asked through the
command or the pass the owner's project runs, and fails when its fix is taken out."""

import contextlib
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the path)

import factory

from fake import FakeGitHub
from helpers import repo_with_origin, sh
from sfk import mergejob, release, runner
from sfk.common import fmt, load_config, now
from sfk.records import Records

CFG = {'repo': 'o/n', 'accounts': {'builder': 'bld', 'reviewer': 'rev', 'reviewer2': 'rev2'}}


def project(cfg=None):
    tmp, root = repo_with_origin()
    (root / '.factory').mkdir(exist_ok=True)
    (root / '.factory' / 'config.json').write_text(json.dumps(cfg or CFG))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'the project')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    return root, tmp


def ask(root, *argv):
    out, err = io.StringIO(), io.StringIO()
    with (
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = factory.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class RecordsVerify(unittest.TestCase):
    """`records verify` says what is wrong with a cut-off line, with no traceback."""

    def setUp(self):
        self.root, tmp = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.rec = Records(self.root / '.factory' / 'records')
        self.rec.append('run', {'a': 1}, run='r1', agent='builder')
        self.rec.append('run', {'a': 2}, run='r1', agent='builder')

    def test_a_cut_off_last_line_is_a_problem_with_a_verdict_not_a_traceback(self):
        text = self.rec.file.read_text()
        self.rec.file.write_text(text[: len(text) - 40])  # the last line cut in the middle
        code, out, err = ask(self.root, 'records', 'verify')
        self.assertEqual(code, 1, (out, err))
        self.assertIn('PROBLEM line 2 is not JSON', out)
        self.assertIn('chain broken', out)
        self.assertNotIn('Traceback', err)

    def test_a_last_line_cut_in_the_middle_of_a_character_is_the_same(self):
        with open(str(self.rec.file), 'ab') as f:
            f.write('{"seq": 3, "data": "é'.encode()[:-1])  # the second byte of the character is gone
        code, out, err = ask(self.root, 'records', 'verify')
        self.assertEqual(code, 1, (out, err))
        self.assertIn('chain broken', out)
        self.assertNotIn('Traceback', err)

    def test_a_line_that_is_json_but_not_an_entry_is_a_problem_too(self):
        with open(str(self.rec.file), 'a') as f:
            f.write('7\n')
        code, out, err = ask(self.root, 'records', 'verify')
        self.assertEqual(code, 1, (out, err))
        self.assertIn('PROBLEM line 3 is not JSON', out)
        self.assertNotIn('Traceback', err)

    def test_an_intact_chain_is_still_said_intact(self):
        code, out, _ = ask(self.root, 'records', 'verify')
        self.assertEqual((code, out.splitlines()[0]), (0, 'records: 2 entries, chain intact'))


RUNNER, LANDER = 'fac-runner', 'fac-lander'
MACHINE = dict(
    CFG,
    page_issue=9,
    checks_on='machine',
    accounts=dict(CFG['accounts'], runner=RUNNER, merger=LANDER),
)


class DeadMachine(unittest.TestCase):
    """with the checks on the machine, the runner says so on the page when the machine has gone quiet."""

    def setUp(self):
        self.root, tmp = project(MACHINE)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.gh = FakeGitHub(login=RUNNER)
        self.gh.add_issue(9, 'old page', labels=('factory-page',), title='Page')

    def machine_ran(self, when):
        self.gh.say(
            9,
            LANDER,
            '<!-- factory-heartbeat-machine %s -->\nLast pass of the machine.' % json.dumps({'at': fmt(when)}),
        )

    def after_pass(self):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            cfg = load_config(self.root)
            runner.after_pass(self.gh, cfg, self.root, out=lambda *_: None)

    def test_a_machine_that_has_not_run_for_two_wakes_is_on_the_page(self):
        self.machine_ran(now() - timedelta(hours=5))
        self.after_pass()
        self.assertIn('nothing has been checked since', self.gh.issue(9)['body'])

    def test_a_machine_that_runs_leaves_the_page_to_it(self):
        self.machine_ran(now() - timedelta(minutes=5))
        self.after_pass()
        self.assertEqual(self.gh.issue(9)['body'], 'old page')


class StoppedPage(unittest.TestCase):
    """when the settings on main are refused, the page's files say the factory is stopped, as the issue does."""

    def setUp(self):
        self.page_dir = None
        cfg = dict(CFG, page_issue=9, accounts=dict(CFG['accounts'], runner=RUNNER, merger=LANDER))
        self.site = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.site), ignore_errors=True)
        cfg['page_dir'] = str(self.site)
        self.root, tmp = project(cfg)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.gh = FakeGitHub(login=RUNNER)
        self.gh.add_issue(9, 'old page', labels=('factory-page',), title='Page')
        self.cfg = cfg

    def after_pass(self):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            runner.after_pass(self.gh, load_config(self.root), self.root, out=lambda *_: None)

    def test_the_page_files_say_stopped_when_main_settings_are_refused(self):
        self.after_pass()  # a page that is not stopped, in the page's folder
        site = self.site
        self.assertNotIn('is stopped', (site / 'index.html').read_text())
        old = json.loads((site / 'page.json').read_text())
        old['waiting'] = [
            {'item': 'card/1', 'title': 'Export', 'version': 'v1', 'values': ['approve'], 'sentence': 's'}
        ]
        (site / 'page.json').write_text(json.dumps(old))  # the files offered something to press
        (self.root / '.factory' / 'config.json').write_text(json.dumps(dict(self.cfg, nosuch_key=1)))
        sh('git', '-C', str(self.root), 'commit', '-qam', 'a settings change that is refused')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        self.after_pass()
        self.assertIn('The factory is stopped', self.gh.issue(9)['body'])
        self.assertIn('The factory is stopped', (site / 'index.html').read_text())
        data = json.loads((site / 'page.json').read_text())
        self.assertEqual(data['waiting'], [])  # nothing is offered under a stopped factory


class HotfixOnProd(unittest.TestCase):
    """production holds a change main does not: no release is offered, and the page says why."""

    def setUp(self):
        from test_mergejob import FEATURE

        from repo_helpers import Project

        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'staging_cmd': 'true',
            'verify_cmd': 'true',
            'production_cmd': 'true',
        }
        self.p = Project(rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def machine(self):
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def hotfix_on_prod(self):
        root = str(self.p.root)
        fix = sh(
            'git', '-C', root, '-c', 'user.name=x', '-c', 'user.email=x@x', 'commit-tree', 'HEAD^{tree}', '-m', 'fix'
        )
        sh('git', '-C', root, 'push', '-q', 'origin', '%s:refs/heads/prod' % fix.strip())  # not part of main's history

    def test_a_release_is_offered_when_prod_is_behind_main(self):
        self.machine()
        self.assertEqual(len(release.release_items(self.p.gh, self.p.cfg(), self.p.root)), 1)
        self.assertNotIn('moved on without the factory', self.p.gh.issues_[7]['body'])

    def test_no_release_is_offered_and_the_page_says_why_when_prod_holds_a_change_main_does_not(self):
        self.machine()  # stages the newest version
        self.hotfix_on_prod()
        self.machine()
        self.assertEqual(release.release_items(self.p.gh, self.p.cfg(), self.p.root), [])
        body = self.p.gh.issues_[7]['body']
        self.assertIn('Production has moved on without the factory: it holds a change that main does not', body)
        self.assertIn('Merge what is on the prod branch into main', body)


class BackgroundChild(unittest.TestCase):
    """a command that starts a helper and returns is done when it returns, not when the helper ends."""

    def setUp(self):
        self.root, tmp = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.sha = sh('git', '-C', str(self.root), 'rev-parse', 'HEAD').strip()

    @staticmethod
    def end(pid):
        """Ends the helper the test started, if it is still there: one that is already gone (the computer's own cleanup
        of a session, a helper that ended by itself) is what the cleanup wants, not an error."""
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass

    def run_at(self, cmd, minutes=0.2):
        cfg = {'release_timeout_minutes': minutes}
        started = time.time()
        return release.run_at(self.root, cfg, self.sha, cmd, dict(os.environ)), time.time() - started

    def test_a_command_that_leaves_a_helper_running_returns_at_once_with_its_own_exit(self):
        done, took = self.run_at('sleep 30 & echo started')
        self.assertEqual((done.returncode, done.stdout.strip()), (0, 'started'))
        self.assertLess(took, 8)  # the limit is 12 seconds: it must not wait for the helper

    def test_a_helper_that_left_the_group_holding_the_output_is_not_waited_for_and_leaves_no_reader(self):
        from helpers import SETSID

        threads = threading.active_count()
        done, took = self.run_at(SETSID + ' sleep 30 & echo $!')  # the helper keeps the command's output open
        self.addCleanup(self.end, int(done.stdout.split()[0]))
        self.assertEqual(done.returncode, 0)
        self.assertLess(took, 8)
        self.assertEqual(threading.active_count(), threads)  # nothing is left reading a pipe for the helper

    def test_a_command_that_runs_past_its_limit_is_still_ended_and_called_timed_out(self):
        done, took = self.run_at('echo begun; sleep 30', minutes=0.05)
        self.assertEqual(done.returncode, 124)
        self.assertIn('begun', done.stdout)
        self.assertIn('timed out', done.stderr)
        self.assertLess(took, 12)


if __name__ == '__main__':
    unittest.main()
