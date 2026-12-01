"""The roster, asked through the command: who runs now, what finished lately, what waits and why, the controls in
force. It is read from GitHub and from nothing local that decides: the roster is the same with every local run record
removed, and a `Factory run:` line from an account that is not the factory's own enters nothing."""

import contextlib
import io
import json
import os
import shutil
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the path)

import factory
from management import controls, roster

from fake import FakeGitHub
from helpers import repo_with_origin, sh

RUNNER, LANDER = 'fac-runner', 'fac-lander'
CFG = {
    'repo': 'o/n',
    'page_issue': 9,
    'accounts': {'builder': 'bld', 'reviewer': 'rev', 'reviewer2': 'rev2', 'runner': RUNNER, 'merger': LANDER},
}
STARTED = 'Factory attempt: abc123 +1 (%s, started)'
NAME = 'acme/widgets/%d/%s/a-claude-code/try1'


def project(cfg=None):
    tmp, root = repo_with_origin()
    (root / '.factory').mkdir(exist_ok=True)
    (root / '.factory' / 'config.json').write_text(json.dumps(cfg or CFG))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'the project')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    return root, tmp


class Roster(unittest.TestCase):
    def setUp(self):
        self.setup_project()

    def setup_project(self, cfg=None):
        self.root, tmp = project(cfg)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.gh = FakeGitHub(login=RUNNER)

    def card(self, n, labels=('factory', 'stage/build')):
        self.gh.add_issue(n, 'Card %d' % n, labels=labels, title='Card %d' % n)

    def ask(self, *argv, controls_in_force=None, refused=None):
        out, err = io.StringIO(), io.StringIO()
        stand = [] if controls_in_force is None else controls_in_force
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}),
            mock.patch.object(factory, 'runner_gh', lambda cfg: self.gh),
            mock.patch.object(controls, 'details', lambda *a: stand),
            mock.patch.object(controls, 'refused', lambda *a: refused or []),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = factory.main(['roster', *argv])
        self.assertEqual(code, 0, err.getvalue())
        return out.getvalue()

    def test_a_running_agent_is_listed_with_its_role_and_since_when(self):
        self.card(1)
        self.gh.say(1, RUNNER, STARTED % 'builder')
        text = self.ask()
        self.assertRegex(text, r'Running now:\n  Running: card #1: builder, since 2026-')

    def test_an_agent_whose_run_ended_is_not_running(self):
        self.card(1)
        self.gh.say(1, RUNNER, STARTED % 'builder')
        self.gh.say(1, RUNNER, 'Factory run ended: builder')
        self.assertIn('Running now:\n  nothing', self.ask())

    def test_a_finished_run_is_listed_with_its_result_and_what_it_used(self):
        self.card(1)
        self.gh.say(1, RUNNER, 'Factory run: %s ok 1200 tokens 3.5 min' % (NAME % (1, 'reviewer')))
        self.assertRegex(
            self.ask(),
            r'Finished lately:\n  Finished: card #1: reviewer \(a claude-code\), ok \(1200 tokens, 3.5 min\)',
        )

    def test_only_the_last_runs_are_listed_oldest_dropped(self):
        self.card(1)
        for i in range(roster.LAST + 2):
            self.gh.say(1, RUNNER, 'Factory run: %s ok %d tokens 1.0 min' % (NAME % (1, 'builder'), i))
        text = self.ask()
        self.assertEqual(text.count('Finished: card #1'), roster.LAST)
        self.assertNotIn('(0 tokens', text)

    def test_a_run_line_from_anyone_but_the_factorys_own_accounts_enters_nothing(self):
        self.card(1)
        self.gh.say(1, 'mallory', 'Factory run: %s ok 1 tokens 1.0 min' % (NAME % (1, 'builder')))
        self.gh.say(1, LANDER, 'Factory run: %s ok 1 tokens 1.0 min' % (NAME % (1, 'builder')))
        self.assertIn('Finished lately:\n  nothing', self.ask())

    def test_a_card_that_waits_says_why_and_what_follows(self):
        self.card(2)
        state = {'ledger': 1, 'wait_until': '2099-01-01T00:00:00Z', 'wait_why': 'a usage limit'}
        self.gh.say(2, RUNNER, 'Factory state (kept by the runner).\n<!-- factory-state %s -->' % json.dumps(state))
        self.assertRegex(
            self.ask(),
            r'Waiting:\n  Waiting: card #2, waiting: a usage limit; retry after 2099-01-01T00:00:00Z\. It does not',
        )

    def test_a_card_that_asked_the_owner_something_says_what_it_waits_for(self):
        from inbox import store

        self.card(2)
        state = {'ledger': 1}
        self.gh.say(2, RUNNER, 'Factory state (kept by the runner).\n<!-- factory-state %s -->' % json.dumps(state))
        store.write(
            self.gh,
            CFG,
            'Which currency does the report use?',
            'a run',
            kind='question',
            card='2',
            run=NAME % (2, 'builder'),
            root=self.root,
        )
        self.assertRegex(self.ask(), r'card #2, .*Which currency does the report use\?')

    def test_a_halt_is_a_waiting_row_with_what_to_do(self):
        mark = '<!-- factory-halt %s -->\nHalted.' % json.dumps({'name': 'team', 'id': 'h1', 'why': 'a safety block'})
        self.gh.add_issue(9, 'page', labels=('factory-page',), title='Page')
        self.gh.say(9, LANDER, mark)
        text = self.ask()
        self.assertIn('the team halt: a safety block', text)
        self.assertIn('An owner runs `factory resume`', text)

    def test_a_control_in_force_is_listed_in_words_with_who_set_it(self):
        held = [
            {'scope': 'card:3', 'value': 'pause', 'who': 'the owner', 'at': '2026-11-01T10:00:00Z'},
            {'scope': 'pace', 'value': 'max-2', 'who': 'the owner', 'at': '2026-11-02T10:00:00Z'},
        ]
        text = self.ask(controls_in_force=held)
        self.assertIn('In force since 2026-11-01T10:00:00Z: Paused: no agent starts on this card.', text)
        self.assertIn('(set by the owner)', text)
        self.assertIn('At most 2 agents run at a time (set by the owner)', text)

    def test_an_owner_record_that_was_not_believed_is_said_not_dropped(self):
        text = self.ask(refused=[('control-1.json', 'it is not signed by an owner')])
        self.assertIn(
            'Records not believed:\n  Not believed: the owner record control-1.json was not believed: it is not signed',
            text,
        )
        self.assertNotIn('Records not believed', self.ask())

    def test_the_roster_is_the_same_with_every_local_run_record_removed(self):
        self.card(1)
        self.card(2)
        self.gh.say(1, RUNNER, STARTED % 'builder')
        self.gh.say(2, RUNNER, 'Factory run: %s ok 5 tokens 1.0 min' % (NAME % (2, 'reviewer')))
        runs = self.root / '.factory' / 'runs' / '1' / 'r1'
        runs.mkdir(parents=True)
        (runs / 'run.json').write_text(
            json.dumps(
                {'role': 'builder', 'side': 'a', 'tool': 'claude-code', 'name': NAME % (1, 'builder'), 'finished': ''}
            )
        )
        with_records = roster.rows(self.gh, self.cfg(), self.root)
        shutil.rmtree(self.root / '.factory' / 'runs')
        without = roster.rows(self.gh, self.cfg(), self.root)
        keep = ('kind', 'card', 'role', 'since', 'result', 'why')
        self.assertEqual([[r[k] for k in keep] for r in without], [[r[k] for k in keep] for r in with_records])
        self.assertEqual((with_records[0]['side'], with_records[0]['tool']), ('a', 'claude-code'))
        self.assertEqual(self.ask().count('Running: card #1: builder'), 1)

    def test_a_roster_that_read_only_local_files_would_lose_everything_when_they_go(self):
        # the removal proof: the rebuild test above fails for a roster that reads the local records alone
        self.card(1)
        self.gh.say(1, RUNNER, STARTED % 'builder')

        real = roster.running

        def local_only(root, card, comments, me):
            return real(root, card, [], me)  # no comment is read: only what the machine kept

        with mock.patch.object(roster, 'running', local_only):
            self.assertEqual(roster.rows(self.gh, self.cfg(), self.root), [])

    def test_a_run_that_began_and_left_no_end_is_said_to_have_ended_without_a_result(self):
        self.card(1)
        runs = self.root / '.factory' / 'runs' / '1' / 'r1'
        runs.mkdir(parents=True)
        rec = {
            'role': 'builder',
            'side': 'a',
            'tool': 'claude-code',
            'name': NAME % (1, 'builder'),
            'started': '2026-11-01T10:00:00Z',
        }
        (runs / 'run.json').write_text(json.dumps(dict(rec, finished='')))
        self.assertIn('Finished: card #1: builder (a claude-code), ended without a result', self.ask())

    def test_a_started_line_from_anyone_but_the_runner_shows_no_run(self):
        self.card(1)
        self.gh.say(1, 'mallory', STARTED % 'builder')
        self.gh.say(1, LANDER, STARTED % 'builder')
        self.assertIn('Running now:\n  nothing', self.ask())

    def test_an_ended_line_from_anyone_but_the_runner_does_not_hide_a_run_that_is_going(self):
        self.card(1)
        self.gh.say(1, RUNNER, STARTED % 'builder')
        self.gh.say(1, 'mallory', 'Factory run ended: builder')
        self.assertRegex(self.ask(), r'Running now:\n  Running: card #1: builder, since 2026-')

    def test_a_halt_that_only_a_file_knows_is_listed_with_no_page_issue(self):
        self.setup_project({k: v for k, v in CFG.items() if k != 'page_issue'})
        (self.root / '.factory' / 'halt').write_text(json.dumps({'reason': 'a safety block'}))
        (self.root / '.factory' / 'merge-halt').write_text('main was not what was checked\n')
        text = self.ask()
        self.assertIn('the team halt: a safety block', text)
        self.assertIn('the lander halt: main was not what was checked', text)
        self.assertIn('An owner runs `factory resume`', text)

    def test_the_runners_account_is_the_same_in_any_case(self):
        accounts = dict(CFG['accounts'], runner=RUNNER.upper())
        self.setup_project(dict(CFG, accounts=accounts))
        self.card(1)
        self.gh.say(1, RUNNER, STARTED % 'builder')
        self.gh.say(1, RUNNER, 'Factory run: %s ok 5 tokens 1.0 min' % (NAME % (1, 'reviewer')))
        text = self.ask()
        self.assertIn('Running: card #1: builder', text)
        self.assertIn('Finished: card #1: reviewer', text)

    def cfg(self):
        from sfk.common import load_config

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            return load_config(self.root)


if __name__ == '__main__':
    unittest.main()
