"""G11: every message the owner sees says what happened, what it means and what to do next, in plain words. This file
collects the owner-facing messages from the real entries (`doctor`, the runner's park comment) and holds them to one
rule."""

import copy
import os
import re
import unittest
from unittest import mock

import _paths  # noqa: F401

import test_runner
from management import choicewords
from onboarding import setup
from test_setup import GH
from unfit import unfit

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import CFG
from helpers import fake_bin, not_a_mac, repo_with_origin
from sfk.common import FactoryError

# the first words of a message must not be a setting or variable name, a hash, a backtick command or a program name
BAD_START = re.compile(
    r'^(?:[a-z]+(?:[._][a-z0-9_]+)+\b|[A-Z][A-Z0-9]*_[A-Z0-9_]+|[0-9a-f]{7,}\b|`|factory\b|git\b|gh\b)'
)


def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s]


def leads_with_words(message):
    return not BAD_START.match(message)


def problems(lines):
    return [x[len('PROBLEM ') :] for x in lines if x.startswith('PROBLEM ')]


class Records(unittest.TestCase):
    """With the owner's records, every sentence that says where to approve points to the page."""

    def test_the_card_comment_and_the_pages_sentence_never_send_the_owner_to_the_pull_request(self):
        from sfk import flow, page

        cfg = dict(copy.deepcopy(CFG), approval_source='records')
        pr = {'number': 5, 'head': 'a' * 40}
        note = flow.merge_wait(pr, cfg, 'review', owner=True)['note']
        self.assertIn('on the page', note)
        self.assertNotIn('GitHub', note)
        f = {'state': {}, 'active': pr, 'number': 1}
        with_buttons = dict(cfg, approve_url='https://approve.example.org/x')
        sentence = page.offer(f, {'waiting': 'merge', 'waiting_head': 'a' * 40}, with_buttons)['sentence']
        self.assertNotIn('GitHub', sentence)
        self.assertIn('this page', sentence)
        bare = page.offer(f, {'waiting': 'merge', 'waiting_head': 'a' * 40}, cfg)['sentence']  # no buttons here
        self.assertNotIn('pull request', bare)
        self.assertIn('approve-local', bare)
        plain = flow.merge_wait(pr, dict(cfg, approval_source='review'), 'review', owner=True)['note']
        self.assertIn('PR #5 on GitHub', plain)  # without records the pull request is where an owner approves


class Doctor(unittest.TestCase):
    def setUp(self):
        not_a_mac(self)
        self.tmp, _ = repo_with_origin()
        self.bins = fake_bin(self.tmp, 'gh', GH)
        fake_bin(self.tmp, 'codex', 'echo ok')
        fake_bin(self.tmp, 'claude', 'echo ok')
        p = mock.patch.dict(
            os.environ,
            {
                'PATH': self.bins + ':/usr/bin:/bin',
                'FACTORY_BUILDER_TOKEN': 'b1',
                'FACTORY_REVIEWER_TOKEN': 'r1',
                'FACTORY_REVIEWER2_TOKEN': 'x',
            },
        )
        p.start()
        self.addCleanup(p.stop)

    def broken(self):
        cfg = copy.deepcopy(CFG)
        cfg['merge_mode'] = 'bogus'  # a setting that is not usable
        cfg['models']['primary']['command'] = ['no-such-model-tool']  # a tool that is not installed
        return cfg

    def test_every_problem_doctor_prints_has_three_parts_and_leads_with_words(self):
        lines = []
        setup.doctor(self.broken(), out=lines.append)
        found = problems(lines)
        self.assertGreaterEqual(len(found), 3, lines)  # the setting, the token, the tool
        for msg in found:
            self.assertTrue(leads_with_words(msg), msg)
            self.assertEqual(unfit(msg), [], msg)
            self.assertGreaterEqual(len(sentences(msg)), 3, msg)  # what happened, what it means, what to do

    def test_a_missing_github_tool_is_said_in_three_parts_too(self):
        lines = []
        with mock.patch.dict(os.environ, {'PATH': '/nonexistent'}):
            setup.doctor(copy.deepcopy(CFG), out=lines.append)
        found = problems(lines)
        self.assertTrue(
            found and all(leads_with_words(m) and len(sentences(m)) >= 3 and not unfit(m) for m in found), lines
        )

    def test_a_model_tool_that_is_installed_and_not_signed_in_is_reported(self):
        fake_bin(self.tmp, 'claude', 'echo "Please sign in" >&2; exit 1')
        lines = []
        setup.doctor(copy.deepcopy(CFG), out=lines.append)
        found = [m for m in problems(lines) if 'not signed in' in m]
        self.assertEqual(len(found), 1, lines)
        self.assertTrue(leads_with_words(found[0]) and len(sentences(found[0])) >= 3, found)
        self.assertTrue(any('ok      ' in x and 'signed in' in x for x in lines), lines)  # the other tool answers

    def sign_in_lines(self, script, **cfg_more):
        fake_bin(self.tmp, 'claude', script)
        lines = []
        setup.doctor(dict(copy.deepcopy(CFG), **cfg_more), out=lines.append)
        return [x for x in lines if 'secondary' in x and ('model tool' in x or 'model is signed in' in x)], lines

    def test_a_tool_that_exits_0_without_answering_is_started_but_did_not_answer_not_signed_in(self):
        for script in (
            'exit 0',  # exits 0 and says nothing
            'echo "Error: unable to reach the service (connection refused)" >&2; exit 0',  # prints an error, exits 0
            'echo "API Error: connection refused"; exit 0',
        ):
            mine, lines = self.sign_in_lines(script)
            self.assertEqual(len(mine), 1, (script, lines))
            self.assertIn('started but did not answer', mine[0], script)
            self.assertNotIn('is signed in', mine[0], script)
            self.assertIn('check the network', mine[0], script)  # what the owner does
            self.assertTrue(leads_with_words(mine[0]) and len(sentences(mine[0])) >= 3 and not unfit(mine[0]), mine)

    def test_a_tool_that_hangs_is_started_but_did_not_answer_within_the_limit(self):
        mine, lines = self.sign_in_lines('sleep 30', signin_timeout_seconds=1)
        self.assertEqual(len(mine), 1, lines)
        self.assertIn('started but did not answer', mine[0])
        self.assertIn('did not answer within 1 seconds', mine[0])

    def test_a_tool_that_answers_is_signed_in_and_answered_and_one_that_says_sign_in_is_not_signed_in(self):
        mine, _ = self.sign_in_lines('echo ok')
        self.assertTrue(any('ok      ' in x and 'signed in and answered' in x for x in mine), mine)
        mine, _ = self.sign_in_lines('echo "Please sign in" >&2; exit 1')
        self.assertIn('installed but not signed in', mine[0])

    def test_what_counts_as_an_answer_is_each_tools_own_data(self):
        from sfk import adapters

        class Odd(adapters.Adapter):
            name = 'odd-answer'
            answered = r'42'

        adapters.register(Odd)
        self.addCleanup(adapters.RUNTIMES.pop, 'odd-answer')
        cfg = copy.deepcopy(CFG)
        cfg['models']['secondary'] = dict(cfg['models']['secondary'], runtime='odd-answer', command=['claude'])
        fake_bin(self.tmp, 'claude', 'echo ok')  # a good answer for most tools, but not for this one
        lines = []
        setup.doctor(cfg, out=lines.append)
        self.assertTrue(any('started but did not answer' in x and 'secondary' in x for x in lines), lines)
        fake_bin(self.tmp, 'claude', 'echo 42')
        lines = []
        setup.doctor(cfg, out=lines.append)
        self.assertTrue(any('ok      secondary model is signed in and answered' in x for x in lines), lines)

    def test_the_sign_in_check_runs_each_tool_once_with_a_one_line_prompt_and_a_time_limit(self):
        log = self.tmp / 'calls.txt'
        fake_bin(self.tmp, 'claude', 'cat >> %s; echo >> %s; echo ok' % (log, log))
        fake_bin(self.tmp, 'codex', 'cat >> %s; echo >> %s; echo ok' % (log, log))
        cfg = copy.deepcopy(CFG)
        cfg['signin_timeout_seconds'] = 30
        setup.doctor(cfg, out=lambda *_: None)
        asked = [x for x in log.read_text().splitlines() if x.strip()]
        self.assertEqual(len(asked), 2, asked)  # one run per model tool
        self.assertTrue(all(len(x) < 120 for x in asked), asked)  # a one-line prompt


class Parked(unittest.TestCase):
    """The comment a parked card gets, from the runner's own step."""

    def setUp(self):
        self.t = test_runner.RunnerTest('parked_builder')
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)
        self.w, _ = self.t.parked_builder()
        self.text = self.t.said('needs a person')[0]

    def test_the_park_comment_leads_with_words_and_no_hash_is_the_reason(self):
        body = self.text.split('Factory: needs a person. ', 1)[1]
        self.assertEqual([(x, unfit(x)) for x in body.splitlines() if unfit(x)], [])
        self.assertTrue(leads_with_words(body), body)
        reasons = [x for x in body.splitlines() if x and not x.startswith('-')][0]
        self.assertIsNone(re.search(r'\b[0-9a-f]{12}\b', reasons.split('(')[0]), reasons)  # a hash only in brackets

    def test_the_choices_are_named_in_words_and_never_as_a_command(self):
        for word in ('Drop it for now', 'Accept a simpler version', 'Allow more effort'):
            self.assertIn(word, self.text)
        self.assertNotIn('release-card', self.text)  # never a command: the page is where the owner chooses

        paged = choicewords.choices_text(
            1, {'parked': 'build'}, dict(self.t.cfg, approve_url='https://pages.example/approve')
        )
        self.assertNotIn('release-card', paged)
        self.assertIn('on the page', paged)
        self.assertIn('Drop it for now', paged)

    def test_a_card_whose_more_was_used_is_not_offered_it_again(self):
        from sfk import runner

        runner.release(self.t.gh, self.t.cfg, 1, choice='more')
        self.t.ticks(self.w, 30)
        later = self.t.said('needs a person')[-1]
        self.assertNotIn('Allow more effort', later)
        self.assertIn('Drop it for now', later)
        self.assertNotIn(
            'Allow more effort', choicewords.choices_text(1, {'parked': 'build', 'more_used': True}, self.t.cfg)
        )


class OneListOfChoices(unittest.TestCase):
    """The park comment, the page's buttons and the release refusals agree, from the runner's own park."""

    def test_more_used_on_the_spec_side_is_not_offered_on_a_later_build_park(self):
        from sfk import flow, page, runner
        from sfk.common import FactoryError

        t = test_runner.RunnerTest('parked_builder')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.gh.add_issue(1, test_runner.CARD)
        t.gh.land_spec(1)
        t.gh.say(1, t.gh.me, '<!-- factory-state {"spec_more": 3, "more_used": true} -->')  # more was used on the spec
        w = test_runner.World(t.gh)
        w.behave['builder'] = t.failing(w, spec=False)
        t.ticks(w, 30)
        self.assertEqual(t.gh.stage(1), ['stage/human'])
        text = t.said('needs a person')[0]
        _, state = flow.read_state(t.gh.comments(1), t.gh.login())
        self.assertEqual(state['parked'], 'build')
        self.assertNotIn('Allow more effort', text)
        self.assertNotIn('more', page.parked_values(state))
        with self.assertRaises(FactoryError):
            runner.release(t.gh, t.cfg, 1, choice='more')
        self.assertEqual(flow.allowed_choices(state), ['drop', 'simpler'])


def assert_plain(testcase, messages):
    """Each message leads with words and has three sentences (a multi-line message is judged by its first line)."""
    testcase.assertTrue(messages)
    for msg in messages:
        first = msg.splitlines()[0]
        testcase.assertTrue(leads_with_words(first), first)
        testcase.assertGreaterEqual(len(sentences(first)), 3, first)
        testcase.assertEqual(unfit(first), [], first)  # the whole message, not only its first words


class StubGitHub:
    """What `protect` and `merge_checks` ask of GitHub, answering with a fault."""

    def __init__(self, protection=None, fail_reading=False, fail_writing=False):
        self.prot, self.fail_reading, self.fail_writing = protection, fail_reading, fail_writing

    def protection(self, branch):
        if self.fail_reading:
            raise FactoryError('403 forbidden')
        return self.prot

    def branch_rules(self, branch):
        return []

    def file_on(self, branch, path, bom=False):
        return '', None

    def put_file(self, *a, **k):
        raise FactoryError('403 forbidden')

    def open_prs(self, strict=False):
        return []

    def branch_sha(self, name):
        return None

    def create_branch(self, name, sha):
        raise FactoryError('403 forbidden')

    repo = 'acme/widgets'

    def api(self, path='', *a, **k):
        if str(path).endswith('/collaborators?per_page=100'):  # who has write access: the owner does
            return [{'login': 'the-owner', 'permissions': {'push': True}}]
        return {'sha': 'a' * 40}

    def login(self):
        return 'someone'

    def r(self, tail):
        return tail

    def statuses(self, sha):
        return []


class EveryProblemLine(unittest.TestCase):
    """Every PROBLEM line set-up and doctor print, and every roadblock the page shows, from the real functions."""

    def test_protection_and_owners_file_problems(self):
        cfg = copy.deepcopy(CFG)
        cfg['owners'] = ['the-owner']
        for gh in (StubGitHub(fail_reading=True), StubGitHub(protection={})):
            lines = []
            setup.merge_checks(cfg, lines.append, gh=gh)
            assert_plain(self, problems(lines))
        lines = []
        setup.merge_checks(cfg, lines.append, gh=StubGitHub(protection={'required_pull_request_reviews': {'a': 1}}))
        assert_plain(self, problems(lines))

    def test_a_failed_write_of_the_owners_file(self):
        cfg = copy.deepcopy(CFG)
        cfg['owners'] = ['the-owner']
        lines = []
        with self.assertRaises(FactoryError):
            setup.protect(cfg, apply=True, out=lines.append, gh=StubGitHub(protection={}))
        assert_plain(self, problems(lines))

    def test_isolation_that_cannot_be_used(self):
        cfg = copy.deepcopy(CFG)
        cfg['sandbox'] = {'runtime': 'docker'}
        lines = []
        with mock.patch('shutil.which', side_effect=lambda x: None if x == 'docker' else '/bin/x'):
            with mock.patch.object(setup, 'merge_checks', return_value=[]):
                with mock.patch.object(setup, 'signed_in', return_value=True):
                    with mock.patch.object(setup.GitHub, 'login', return_value=cfg['accounts']['builder']):
                        setup.doctor(cfg, out=lines.append)
        assert_plain(self, [m for m in problems(lines) if 'isolation' in m.lower()])

    def test_the_outside_services(self):
        from sfk import services

        base = copy.deepcopy(CFG)
        service = {'name': 'aws', 'for': 'hosting', 'environment': 'production', 'secret': 'S1', 'check': 'true'}
        for extra in (
            {'services': [service]},  # no secret command
            {'services': [service], 'secret_cmd': ['false']},  # the secret is missing
        ):
            lines = []
            services.doctor(dict(base, **extra), lines.append)
            assert_plain(self, problems(lines))

    def test_a_skill_that_is_missing_or_out_of_date(self):
        import subprocess
        import tempfile
        from pathlib import Path

        from onboarding import install

        root, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)  # install acts in a project's own folder
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            install.install(root, {'project': 'new'}, 'claude-code', out=lambda *_: None)
            (root / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').unlink()
            lines = []
            install.doctor(root, {'project': 'new'}, lines.append)
        assert_plain(self, problems(lines))

    def test_the_pages_roadblocks(self):
        import test_page

        t = test_page.Page('test_failing_readings_are_roadblocks')
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.cfg['owner_items_max'] = 1
        t.gh.add_issue(31, 'x', labels=('factory', 'stage/human'), title='Wait')
        t.gh.post_status(t.gh.pr_sha if hasattr(t.gh, 'pr_sha') else 'a' * 40, 'x', 'success', 'x')
        notes = ['hidden checks: the folder old matches no task', 'main is unstable: failed once, passed once']
        readings = {'failing': ['open_prs_over_2_days'], 'open_prs_over_2_days': 3}
        t.post(readings)
        from sfk import page

        body, _ = page.compute(t.root, t.cfg, t.gh, readings=readings, notes=notes)
        blocks = [x[2:] for x in body.split('## Roadblocks')[1].split('##')[0].strip().splitlines()]
        self.assertGreaterEqual(len(blocks), 3, body)
        assert_plain(self, blocks)


class EverySetUpProblemLine(unittest.TestCase):
    def setUp(self):
        from helpers import repo_with_origin

        self.tmp, self.root = repo_with_origin()

    def run_wizard(self, extra=None, prove=lambda *a: [], gh=None):
        from onboarding import wizard
        from test_wizard import ANSWERS

        from fake import FakeGitHub

        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict(ANSWERS, **(extra or {})),
            env={},
            prove=prove,
            gh=gh or (FakeGitHub(), FakeGitHub()),
        )
        return lines

    def test_a_gate_that_cannot_catch_a_fault(self):
        from sfk import gates

        lines = self.run_wizard({'project': 'new', 'test_cmd': 'true', 'language': 'python'}, prove=gates.prove_gate)
        assert_plain(self, problems(lines))

    def test_a_project_check_that_turned_red(self):
        lines = self.run_wizard({'project': 'existing', 'project_checks': 'test ! -d .factory'})
        assert_plain(self, problems(lines))

    def test_a_settings_pull_request_that_could_not_be_opened(self):
        from fake import FakeGitHub

        builder = FakeGitHub()
        builder.branch_sha = lambda name: None
        lines = self.run_wizard(gh=(FakeGitHub(), builder))
        assert_plain(self, problems(lines))


if __name__ == '__main__':
    unittest.main()
