"""Points the reviews found in set-up, driven where it fits through the whole first day's harness (the real command
line, a pseudo-terminal, a real answers file): the kind of project a file must say, a repository with no commit, text
that is not text typed at a question, the end of input at a typed question, the account that lands real work asked for
at a terminal, the name the owner approves under, and what the doctor says as set-up ends."""

import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes
from chatstart import endings
from onboarding import wizard
from test_chat_words_in_setup import FILE, Setup
from test_the_whole_first_day import ANSWERS, TYPED_REAL

from helpers import need_openssl, needs_sockets, sh
from sfk import common, sandbox
from sfk.common import FactoryError


class TheNameTheOwnerApprovesUnder(Setup):
    def test_the_owners_own_sign_in_is_a_name_to_approve_under_and_an_ai_account_is_refused_with_its_roles(self):
        self.by_hand([('approve under', 'acme-runner'), ('Write it', 'n')])  # the account the owner is signed in with
        self.assertFalse([q for q in self.asked if 'approve under' in q and 'is an account the AIs use' in self.said()])
        self.setUp()
        with self.assertRaises(FactoryError) as caught:
            self.by_hand([('approve under', 'acme-builder')])
        text = str(caught.exception)
        self.assertIn('acme-builder is an account the AIs use (it is the builder account)', text)
        self.assertIn("an approval under it would be an AI's own", text)

    def test_the_same_rule_holds_for_an_answers_file(self):
        with self.assertRaises(FactoryError) as caught:
            wizard.run(self.root, out=self.lines.append, answers=dict(FILE, owners='acme-builder'), env={})
        self.assertIn('is an account the AIs use (it is the builder account)', str(caught.exception))

    def test_set_up_asks_for_the_github_login_and_says_why(self):
        from projectasks import projectqs

        self.by_hand([('approve under', 'acme-owner'), ('Write it', 'n')])
        ask = next(q for q in self.asked if 'will you approve under' in q)
        self.assertIn('Which GitHub login will you approve under', ask)
        self.assertIn('would leave you unable to land your own work', ask)
        self.assertNotIn('any other name is safe', ask)
        self.assertIn('(this computer is signed in as olive)', projectqs.owner_ask('olive'))

    def test_the_login_this_computer_reports_is_the_default_and_an_agents_login_is_never_offered(self):
        file = {k: v for k, v in dict(FILE, project='existing').items() if k != 'owners'}
        with mock.patch.object(wizard, 'signed_in_login', return_value='olive'):
            self.by_hand(
                [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')], answers=file, file=True
            )
        self.assertEqual(self.written()['owners'], ['olive'])  # the account this computer is signed in as
        self.setUp()
        with mock.patch.object(wizard, 'signed_in_login', return_value='acme-builder'):  # an agent's own account
            with self.assertRaises(FactoryError) as why:  # no made-up name is offered in its place
                self.by_hand(
                    [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')], answers=file, file=True
                )
        self.assertIn('someone has to approve', str(why.exception))

    def test_a_made_up_default_name_is_refused_by_protect_before_anything_is_written(self):
        from onboarding import setup
        from test_protect import RepoGitHub, cfg

        gh = RepoGitHub()
        with self.assertRaises(FactoryError) as caught:
            setup.protect(cfg(owners=['owner']), apply=True, out=lambda *_: None, gh=gh)  # GitHub vouches for the-owner
        self.assertIn('owner is not an account I can vouch for', str(caught.exception))
        self.assertEqual((gh.files, gh.prot, gh.branches, gh.prs), ({}, None, {}, []))

    SAYS = [('practice or real', 'practice'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')]

    def test_with_two_accounts_account_two_may_be_the_owners_own_login_in_practice_and_is_then_the_lander_and_runner(
        self,
    ):
        own = dict(FILE, owners='acme-owner', reviewer='acme-runner', merger='acme-runner')  # account two: the owner's
        self.by_hand(self.SAYS + [('two GitHub accounts', 'y')], answers=dict(own, project='existing'), file=True)
        written = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(written['accounts_pool'], 'two')
        self.assertEqual({written['accounts'][k] for k in ('reviewer', 'merger', 'runner')}, {'acme-runner'})
        self.assertEqual(written['mode'], 'practice')

    def test_without_two_accounts_the_same_login_for_two_roles_is_still_refused(self):
        own = dict(FILE, reviewer='acme-runner', merger='acme-runner')
        with self.assertRaises(FactoryError) as caught:
            self.by_hand(self.SAYS + [('two GitHub accounts', 'n')], answers=dict(own, project='existing'), file=True)
        self.assertIn('already has another role', str(caught.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())


class TheContainerTheOwnerNamedIsKept(Setup):
    def on_main(self, sandbox, stamped):
        """A first set-up, then the settings as they are on main with a container named (by hand, or by `choose`)."""
        from freshstart import older

        self.by_hand(
            [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')],
            answers=dict(FILE, project='existing'),
            file=True,
        )
        path = self.root / '.factory' / 'config.json'
        body = dict(json.loads(path.read_text()), sandbox=sandbox)
        path.write_text(json.dumps(older.restamp(body) if stamped else body))
        for args in (
            ('add', '-f', '.factory/config.json'),
            ('commit', '-qm', 'the container'),
            ('push', '-q', 'origin', 'HEAD'),
            ('fetch', '-q', 'origin'),
        ):
            sh('git', *args, cwd=self.root)
        self.lines.clear()
        return path

    def again(self):
        self.by_hand(
            [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')],
            answers=dict(FILE, project='existing'),
            file=True,
        )
        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def test_a_container_named_by_hand_on_main_is_kept_by_the_next_set_up_with_the_word_main_holds(self):
        path = self.on_main({'runtime': 'docker', 'image': 'mine', 'where': 'this-computer'}, stamped=False)
        written = self.again()
        self.assertEqual(written['sandbox'], {'runtime': 'docker', 'image': 'mine', 'where': 'this-computer'})
        self.assertNotIn('sandbox: found', self.said())  # it is not a value "found, not used, now the default"
        self.assertTrue(path.exists())

    def test_a_container_recorded_by_choose_is_kept_too(self):
        self.on_main({'runtime': 'podman', 'image': 'mine', 'where': 'container'}, stamped=True)
        self.assertEqual(self.again()['sandbox'], {'runtime': 'podman', 'image': 'mine', 'where': 'container'})

    def real_run(self, stamped, **kw):
        replies = {
            'practice or real': 'real',
            'I understand this has not run': 'yes',
            'When a change': 'no',
            'Write it': 'y',
            'Send the': 'n',
        }
        replies['To accept, type'] = 'this computer'  # when it is asked, the owner types the words
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next((v for k, v in replies.items() if k in prompt), '')

        wizard.run(
            self.root, ask=ask, out=self.lines.append, env={}, file=True, prove=lambda *a: [],
            answers=dict(FILE, project='existing', merger='acme-lander'), **kw,
        )  # fmt: skip
        return asked

    def test_real_work_with_a_container_keeps_every_key_of_it_to_its_end_whichever_file_it_was_in(self):
        box = {'runtime': 'docker', 'image': 'mine', 'where': 'container', 'network_allow': ['example.com']}
        for stamped in (True, False):
            with self.subTest(stamped=stamped):
                self.setUp()
                self.on_main(box, stamped=stamped)
                asked = self.real_run(stamped, sandbox_level=lambda cfg: (False, ''))
                self.assertEqual([q for q in asked if 'To accept, type' in q], [])
                self.assertEqual(self.written()['sandbox'], box)  # runtime, image, network and where, all of it
                self.assertEqual(self.written()['mode'], 'real')

    def test_the_recorded_choice_of_this_computer_on_main_is_kept_and_not_asked_again(self):
        for stamped in (True, False):
            with self.subTest(stamped=stamped):
                self.setUp()
                self.on_main({'where': 'this-computer'}, stamped=stamped)
                asked = self.real_run(stamped)
                self.assertEqual([q for q in asked if 'To accept, type' in q], [])
                self.assertEqual(self.written()['sandbox'], {'where': 'this-computer'})

    def test_a_choice_of_this_computer_that_main_does_not_hold_is_never_taken_from_a_file(self):
        self.on_main({}, stamped=False)  # main holds no sandbox
        path = self.root / '.factory' / 'config.json'
        path.write_text(json.dumps(dict(json.loads(path.read_text()), sandbox={'where': 'this-computer'})))  # a file
        asked = self.real_run(False)
        self.assertEqual(len([q for q in asked if 'To accept, type' in q]), 1)  # the owner is asked, in their own words

    def test_real_work_with_a_container_named_does_not_ask_where_agents_run(self):
        self.on_main({'runtime': 'docker', 'image': 'mine'}, stamped=False)
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return {'practice or real': 'real', 'I understand this has not run': 'yes'}.get(
                next((k for k in ('practice or real', 'I understand this has not run') if k in prompt), ''),
                {'When a change': 'no', 'Write it': 'y', 'Send the': 'n'}.get(
                    next((k for k in ('When a change', 'Write it', 'Send the') if k in prompt), ''), ''
                ),
            )

        wizard.run(
            self.root,
            ask=ask,
            out=self.lines.append,
            env={},
            answers=dict(FILE, project='existing', merger='acme-lander'),
            file=True,
            prove=lambda *a: [],
            sandbox_level=lambda cfg: (False, ''),
        )
        self.assertEqual([q for q in asked if 'To accept, type' in q], [])
        self.assertNotIn('Real work then needs a container', self.said())

    def test_real_work_with_no_container_named_asks_for_the_runtime_and_the_image_and_writes_them(self):
        replies = {
            'practice or real': 'real',
            'I understand this has not run': 'yes',
            'Which container runtime': 'Podman',
            'The image the agents': 'my-image',
            'Write it': 'y',
            'Send the': 'n',
        }
        self.by_hand(list(replies.items()), answers=None, file=True, sandbox_level=lambda cfg: (False, ''))
        asked = self.asked
        self.assertTrue([q for q in asked if q.startswith('Which container runtime')])
        self.assertEqual(self.written()['sandbox'], {'runtime': 'podman', 'image': 'my-image'})

    def test_a_file_that_does_not_name_a_container_is_still_refused_in_real_work_in_the_old_words(self):
        with self.assertRaises(FactoryError) as caught:
            self.by_hand(
                [('practice or real', 'real'), ('I understand this has not run', 'yes')],
                answers=dict(FILE, project='existing'),
                file=True,
                sandbox_level=lambda cfg: (False, ''),
            )
        self.assertIn('its agents are not set to run in a sandbox', str(caught.exception))


class TheOwnersFileAndTheDoctor(unittest.TestCase):
    def doctor(self, **kw):
        from onboarding import setup
        from test_protect import RepoGitHub, cfg

        gh, c, lines = RepoGitHub(), cfg(**kw), []
        with mock.patch.object(setup, 'GitHub', lambda *a, **k: gh):
            setup.merge_checks(c, lines.append, gh=gh)
        return '\n'.join(lines)

    def test_a_name_that_is_no_login_is_no_problem_of_the_doctors_own_making(self):
        text = self.doctor(owners=['owner'])  # GitHub vouches for the-owner only: the name to approve under is a word
        self.assertNotIn('PROBLEM The owners file is not as the factory needs it', text)
        self.assertIn('is not an account I can vouch for', text)

    def test_a_login_with_write_access_is_still_held_to_the_file(self):
        self.assertIn('PROBLEM The owners file is not as the factory needs it', self.doctor(owners=['the-owner']))


class TheSameAnswersChangeNothing(Setup):
    def test_a_second_run_with_the_same_answers_writes_nothing_and_sends_the_same_settings(self):
        sent = []

        def publish(body, *a, **k):
            sent.append(body)
            return dict(body, page_issue=7), 1

        def prove(root, cfg, out, took):
            took.append(60)  # the tests took a minute on this computer: twice that is below the 30 that stands
            return []

        says = [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'y')]
        for i in range(2):
            self.lines.clear()
            with mock.patch.object(wizard.publishing, 'publish', publish):
                with mock.patch.object(wizard, 'find_servers', return_value=('make up', 'make down')):  # servers
                    self.by_hand(says, answers=dict(FILE, project='existing'), file=True, prove=prove)
            for args in (
                ('add', '-Af'),
                ('commit', '-qm', 'set-up', '--allow-empty'),
                ('push', '-q', 'origin', 'HEAD'),
                ('fetch', '-q', 'origin'),
            ):
                sh('git', *args, cwd=self.root)  # the settings land on main, as the owner merges them
            if i == 0:
                first = self.written()
        self.assertEqual([x for x in self.lines if x.startswith('wrote ')], [], self.lines)
        plain = [{k: v for k, v in b.items() if k not in ('kit_setup', 'page_issue')} for b in sent]  # stamp, issue
        self.assertEqual(plain[0], plain[1], 'the second run would send other settings than the first')
        self.assertEqual(self.written(), first)
        self.assertNotIn('changes from', self.said())


class TheOldTestsStayOnThePageUntilDone(Setup):
    def test_the_tests_that_read_the_older_install_are_a_duty_in_the_settings_and_on_the_page(self):
        from freshstart import duties

        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text(json.dumps({'repo': 'acme/widgets', 'test_cmd': 'make'}))
        (self.root / 'tests').mkdir(exist_ok=True)
        (self.root / 'tests' / 'test_old_settings.py').write_text("open('.factory/config.json')\n")
        for args in (('add', '-Af'), ('commit', '-qm', 'an older install'), ('push', '-q', 'origin', 'HEAD')):
            sh('git', *args, cwd=self.root)
        self.by_hand(
            [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')],
            answers=dict(FILE, project='existing'),
            file=True,
        )
        written = self.written()
        self.assertEqual(written['fresh_duties'], ['old_tests:tests/test_old_settings.py'])
        page = ' '.join(duties.page_lines(self.root, written))
        self.assertIn('retire or update these tests of the older install', page)
        self.assertIn('tests/test_old_settings.py', page)
        sh('git', 'rm', '-q', 'tests/test_old_settings.py', cwd=self.root)  # the tests are retired
        self.assertEqual(duties.page_lines(self.root, written), [])  # the duty is done: the page no longer shows it


class TheNamedImageMustBeHere(Setup):
    def runtime(self, has_image):
        """A container program that answers its version, and says whether it holds the image."""

        def run(cmd, **kw):
            code = 0 if cmd[1:3] != ['image', 'inspect'] or has_image else 1
            return types.SimpleNamespace(returncode=code, stdout='24.0\n', stderr='no such image' * (code != 0))

        return mock.patch.multiple(sandbox, run=run, tool_problem=lambda cfg: ('', run(['docker', 'version'])))

    def cfg(self):
        return {'sandbox': {'runtime': 'docker', 'image': 'mine'}, 'mode': 'real'}

    def test_the_level_says_what_to_build_when_the_image_is_missing(self):
        with self.runtime(False):
            problem, line = sandbox.level(self.cfg())
        self.assertTrue(problem)
        self.assertIn('the image mine is not on this computer: build it', line)
        self.assertIn('docker build -t mine .', line)

    def test_a_name_that_is_no_image_name_is_refused_before_it_reaches_the_program_or_a_printed_line(self):
        asked = []

        def run(cmd, **kw):
            asked.append(cmd)
            return types.SimpleNamespace(returncode=0, stdout='24.0\n', stderr='')

        for name in ('--privileged', '-v', 'my image', 'a\nb', 'a\x1bb', ''):
            with self.subTest(name=name), mock.patch.object(sandbox, 'run', run):
                why = sandbox.image_problem('docker', name)
            self.assertIn('is not a name docker takes', why)
            self.assertTrue(why.isprintable(), why)  # no control character is said back
        self.assertEqual(asked, [])  # the program was never asked

    def test_a_program_that_does_not_answer_in_time_is_not_told_as_a_missing_image(self):
        slow = types.SimpleNamespace(returncode=124, stdout='', stderr='')
        with mock.patch.object(sandbox, 'run', lambda cmd, **kw: slow):
            why = sandbox.image_problem('docker', 'mine')
        self.assertIn('docker did not answer in time when asked whether the image mine is on this computer', why)
        self.assertNotIn('is not on this computer: build it', why)

    def test_the_level_is_clean_when_the_image_is_here(self):
        with self.runtime(True):
            problem, line = sandbox.level(self.cfg())
        self.assertFalse(problem, line)

    def test_set_up_in_real_work_stops_for_a_missing_image_and_writes_nothing(self):
        replies = {
            'practice or real': 'real',
            'I understand this has not run': 'yes',
            'When a change': 'no',
            'Write it': 'y',
        }
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next((v for k, v in replies.items() if k in prompt), '')

        with self.runtime(False), self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root,
                ask=ask,
                out=self.lines.append,
                env={},
                answers=dict(FILE, project='existing', sandbox_runtime='docker', sandbox_image='mine'),
                file=True,
                prove=lambda *a: [],
            )
        self.assertIn('the image mine is not on this computer', str(caught.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())


class TheMachineNeverHoldsAnOwnersSignInInRealWork(unittest.TestCase):
    """The rule is where the settings are judged, so doctor, the gates and a switch from practice to real all refuse."""

    def problems(self, **kw):
        base = {
            'repo': 'acme/widgets',
            'mode': 'real',
            'accounts_pool': 'two',
            'accounts': {'builder': 'bot-b', 'reviewer': 'olive', 'merger': 'olive', 'runner': 'olive'},
            'owners': ['olive'],
        }
        cfg = common.merge(common.DEFAULTS, dict(base, **kw))
        return [p for p in common.config_problems(cfg) if 'is also an owner' in p]

    def test_two_accounts_with_account_two_as_the_owner_is_refused_in_real_work(self):
        got = self.problems()
        self.assertEqual(len(got), 1, got)
        self.assertIn('in real work the reviewer account olive is also an owner', got[0])

    def test_the_same_settings_in_practice_mode_are_accepted(self):
        self.assertEqual(self.problems(mode='practice'), [])  # the switch to real is what makes it a problem

    def test_an_at_sign_before_a_name_is_the_same_login_on_either_side(self):
        two = {'builder': 'bot-b', 'reviewer': 'olive', 'merger': 'olive', 'runner': 'olive'}
        self.assertEqual(len(self.problems(owners=['@olive'])), 1)  # the owner's name has the @, the account has not
        at = dict(two, reviewer='@olive', merger='@olive', runner='@olive')
        self.assertEqual(len(self.problems(accounts=at)), 1)  # the account has it, the owner's name has not
        self.assertEqual(len(self.problems(accounts=at, owners=['@OLIVE'])), 1)  # and case is no difference

    def test_another_account_two_or_another_owner_is_accepted(self):
        two = {'builder': 'bot-b', 'reviewer': 'bot-r', 'merger': 'bot-r', 'runner': 'bot-r'}
        self.assertEqual(self.problems(accounts=two), [])
        self.assertEqual(self.problems(owners=['someone']), [])

    def test_every_account_an_agent_or_the_merge_job_acts_as_is_held_to_it(self):
        for role in ('builder', 'reviewer', 'reviewer2', 'merger'):
            with self.subTest(role=role):
                acc = {
                    'builder': 'bot-b',
                    'reviewer': 'bot-r',
                    'reviewer2': 'bot-r2',
                    'merger': 'bot-m',
                    'runner': 'olive',
                }
                got = self.problems(accounts_pool='three', accounts=dict(acc, **{role: 'olive'}))
                self.assertEqual(len(got), 1, got)

    def test_the_runner_is_the_owners_own_sign_in_by_design_and_is_left_out(self):
        acc = {'builder': 'bot-b', 'reviewer': 'bot-r', 'merger': 'bot-m', 'runner': 'olive'}
        self.assertEqual(self.problems(accounts_pool='three', accounts=acc), [])


class ASecretGivenAsAnAnswerIsNeverShownBack(Setup):
    KEY = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'

    def test_what_set_up_changes_names_the_key_and_not_a_value_that_looks_like_a_secret(self):
        from freshstart import older

        lines = older.changes({'owners': [self.KEY], 'test_cmd': 'make'}, {'owners': ['olive'], 'test_cmd': 'npm test'})
        text = '\n'.join(lines)
        self.assertNotIn(self.KEY, text)
        self.assertIn('owners: changed (a value that looks like a secret is not shown)', text)
        self.assertIn('test_cmd: found make, now npm test', text)  # an ordinary value is still said

    def test_set_up_over_an_older_file_that_holds_one_says_the_key_and_never_the_value(self):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text(json.dumps({'repo': 'acme/widgets', 'owners': [self.KEY]}))
        sh('git', 'add', '-Af', cwd=self.root)
        sh('git', 'commit', '-qm', 'an older install', cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'HEAD', cwd=self.root)
        try:
            self.by_hand(
                [('practice or real', 'practice'), ('Write it', 'y'), ('Send the', 'n')],
                answers=dict(FILE, project='existing'),
                file=True,
            )
        except FactoryError as e:
            self.lines.append(str(e))
        self.assertNotIn(self.KEY, self.said())
        self.assertIn('owners', self.said())  # the key is still named

    def test_the_old_value_beside_a_question_is_not_a_secret_either(self):
        from freshstart import older

        self.assertNotIn(self.KEY, older.beside({'owners': [self.KEY]}, 'owners'))
        self.assertIn('found, not used: make', older.beside({'test_cmd': 'make'}, 'test_cmd'))


class TheSettingsOfTheOldAutomation(unittest.TestCase):
    def problems(self, **kw):
        base = {'repo': 'acme/widgets', 'accounts': {'builder': 'bot-b', 'reviewer': 'bot-r', 'merger': 'bot-m'}}
        return common.config_problems(common.merge(common.DEFAULTS, dict(base, **kw)))

    def test_an_account_of_the_old_automation_that_is_no_login_is_refused_and_a_login_is_not(self):
        for entry in ('not a login', 5, '', '-x', 'a/b', ['x']):
            with self.subTest(entry=entry):
                got = [p for p in self.problems(old_agent_accounts=[entry]) if 'old_agent_accounts' in p]
                self.assertTrue(got, entry)
        for entry in ('old-agent', '@Old-Agent', 'helper[bot]', ' old-agent '):
            with self.subTest(entry=entry):
                self.assertEqual([p for p in self.problems(old_agent_accounts=[entry]) if 'old_agent' in p], [])

    def test_the_items_of_a_command_that_is_a_list_must_be_text(self):
        for key in ('classifier_cmd', 'monitor_cmd', 'approval_sync'):
            with self.subTest(key=key):
                self.assertTrue([p for p in self.problems(**{key: ['ok', 5]}) if key in p])
                self.assertEqual([p for p in self.problems(**{key: ['ok', 'also']}) if key in p], [])


class TheAdministratorsListIsOneRound(unittest.TestCase):
    def test_the_guards_left_empty_are_said_once_with_the_count_of_the_last_round(self):
        asker = wizard.Asker(ask=lambda prompt: '', out=lambda *_: None)
        six = {k: 'x (%s): look at it, then run it' % k for k in 'abcdef'}
        seven = dict(six, g='x (g): look at it, then run it')
        asker.later('another step')
        asker.guards(*endings.empties(six))
        asker.guards(*endings.empties(seven))  # the second round of the questions
        lefts = [x for x in asker.admin if 'guards empty' in x]
        self.assertEqual(len(lefts), 1, asker.admin)
        self.assertIn('You left 7 guards empty', lefts[0])
        self.assertIn('another step', asker.admin)  # what else was said stays

    def test_a_single_guard_left_is_replaced_the_same_way(self):
        asker = wizard.Asker(ask=lambda prompt: '', out=lambda *_: None)
        asker.guards(*endings.empties({'a': 'one sentence', 'b': 'another'}))
        asker.guards(*endings.empties({'a': 'one sentence'}))
        self.assertEqual(asker.admin, ['one sentence'])


class TheTimeAllowedForTheTests(unittest.TestCase):
    class Answers:
        """What the owner's Enter does at a question: the default is the answer."""

        def __init__(self):
            self.extra, self.lines = set(), []

        def out(self, line):
            self.lines.append(line)

        def __call__(self, key, prompt, default='', check=None):
            return default

    def ask(self, seconds, now):
        from projectasks import projectqs

        a = self.Answers()
        return projectqs.timeout(a, [seconds], {'test_timeout_minutes': now}), a.lines

    def test_a_quicker_measured_run_never_lowers_what_stands_and_says_nothing(self):
        got, lines = self.ask(60, 30)  # twice the measured run would be 5: the second run with the same answers
        self.assertEqual((got, lines), (30, []))

    def test_a_slower_measured_run_raises_it_and_says_so(self):
        got, lines = self.ask(50 * 60, 30)
        self.assertEqual(got, 100)
        self.assertEqual(lines, ['The time allowed for your tests changes from 30 to 100 minutes.'])


class TheOldFileOnMainAtTheEndOfSetUp(unittest.TestCase):
    LINE = (
        'PROBLEM the settings on main cannot be read: old_key is not a setting the kit knows. Nothing can say who '
        'lands work or what protects main. Fix the file on main.'
    )

    def doctor(self, just_set_up):
        from onboarding import setup
        from test_protect import cfg

        lines = []

        def check(c, say, root, short=False):
            say(self.LINE)
            return 1

        with mock.patch.object(setup, 'check_setup', check):
            count = setup.doctor(cfg(), lines.append, root=None, just_set_up=just_set_up)
        return count, '\n'.join(lines)

    def test_at_the_end_of_set_up_it_is_a_step_that_names_the_merge_and_not_a_problem(self):
        count, text = self.doctor(True)
        self.assertEqual(count, 0, text)
        self.assertIn('to do   the settings on main cannot be read', text)
        self.assertIn('Merge the settings pull request set-up names above, which replaces that file', text)
        self.assertNotIn('Fix the file on main', text)

    def test_in_a_later_run_it_is_still_a_problem(self):
        count, text = self.doctor(False)
        self.assertEqual(count, 1, text)
        self.assertIn('PROBLEM the settings on main cannot be read', text)


class TheKindOfProjectAFileMustSay(Setup):
    def run_with(self, **kw):
        answers = {k: v for k, v in dict(FILE, **kw).items() if v != '<absent>'}
        wizard.run(self.root, ask=lambda p='': 'practice' if 'practice or real' in p else 'n', out=self.lines.append,
                   answers=answers, file=True, env={})  # fmt: skip

    def test_an_absent_a_null_and_an_empty_kind_are_all_refused_the_same_way(self):
        for value in (None, '', '<absent>'):
            with self.subTest(project=value):
                self.setUp()
                with self.assertRaises(FactoryError) as caught:
                    self.run_with(project=value)
                self.assertIn('"project"', str(caught.exception))
                self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_kind_that_is_none_of_the_two_is_refused_and_the_two_are_taken(self):
        with self.assertRaises(FactoryError):
            self.run_with(project='banana')
        for kind in ('new', 'existing'):
            self.setUp()
            try:
                self.run_with(project=kind)
            except FactoryError as e:
                self.assertNotIn('"project"', str(e), kind)  # whatever else stops it, not the kind


class ARepositoryWithNoCommit(unittest.TestCase):
    def test_existing_work_in_an_empty_repository_is_a_plain_stop_not_a_trace(self):
        root = Path(tempfile.mkdtemp())
        os.system('git init -q %s' % root)
        lines = []
        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                root,
                ask=lambda p='': 'practice' if 'practice or real' in p else 'n',
                out=lines.append,
                answers=dict(FILE, project='existing'),
                file=True,
                env={},
            )
        self.assertIn('it has no commit yet', str(caught.exception))
        self.assertIn('Nothing was written', str(caught.exception))


class TextThatIsNotText(unittest.TestCase):
    def test_bytes_typed_at_a_question_are_read_as_text_and_nothing_later_meets_them(self):
        bad = '\udcff\udcfe\x00\udc80\xc3('  # what a terminal gives for bytes that are not text
        asker = wizard.Asker(ask=lambda prompt: bad, out=lambda *_: None)  # the one place every typed answer passes
        got = asker('about', 'A question', '')
        got.encode('utf-8')  # raised UnicodeEncodeError for the lone surrogates when a later write met them
        self.assertIn('\xc3(', got)  # what could be read is kept


class TheEndOfInputAtATypedQuestion(unittest.TestCase):
    def test_owner_asks_ends_in_a_plain_refusal_and_not_in_an_end_of_file_error(self):
        with _paths.real_owner_checks(), mock.patch.object(common, 'need_terminal'):
            with mock.patch('builtins.input', side_effect=EOFError), self.assertRaises(FactoryError) as caught:
                common.owner_asks('say that nothing goes live here', 'no, nothing goes live here')
        self.assertIn('the input ended', str(caught.exception))

    def test_set_up_keeps_a_no_as_not_sure_when_the_typed_words_cannot_be_typed(self):
        from test_chat_words_in_setup import TheDeployQuestion

        case = TheDeployQuestion('test_not_sure_counts_as_yes_and_a_project_with_no_sign_is_not_warned')
        case.setUp()
        self.addCleanup(case.doCleanups)  # the case is not run by the runner: its patches are stopped here
        case.deploy_workflow()
        with mock.patch('builtins.input', side_effect=EOFError):
            try:
                case.by_hand([('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
            except FactoryError as e:
                self.assertNotIn('EOF', type(e).__name__)
        self.assertNotIn('Traceback', case.said())


@needs_sockets
class TheWholeDayAtATerminal(unittest.TestCase):
    """The real command, a real terminal, on a project with code and on an empty repository, to the end."""

    TYPED_REAL_NO_FILE = [
        (r'the repository you mean', 'y'),
        (r'must never appear', 'none'),
        (r'Which tool is this chat', 'claude'),
        (r'Allow one model family for both', 'y'),
        (r'account the builder AI uses', 'bot-build'),
        (r'the second account, the one the reviewing AI', 'bot-review'),
        (r'two GitHub accounts', 'n'),
        (r'GitHub name you are signed in with', 'the-owner'),
        (r'GitHub login will you approve under', 'owner'),
        (r'Which commands must stay green', '-'),
        (r'Which must stay green', ''),
        (r'Which must run for the tests', '-'),
        (r'Do your tests use a database', 'n'),
        (r'Numbers of the lines you want to be asked about', ''),
        (r'before they count as stuck', ''),
        (r'practice or real', 'real'),
        (r'I understand this has not run for real', 'yes'),
        (r'To accept, type: this computer', 'this computer'),
        (r'lands work in real work', 'bot-merge'),
        (r'does anything build or go live', 'no'),
        (r'cloud account or a server, where', 'no'),
        (r'Hide these files from the kit', 'y'),
        (r'Is this table right', 'y'),
        (r'Write it', 'y'),
        (r'type its name \(no, nothing goes live here\)', 'no, nothing goes live here'),
        (r'type its name \(no, nothing here reaches a cloud\)', 'no, nothing here reaches a cloud'),
        (r'Send the settings to GitHub now', 'y'),
    ]

    def test_real_work_typed_at_a_terminal_asks_for_the_account_that_lands_and_goes_on(self):
        need_openssl()
        files, executable, kept = shapes.clean_small()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        r = day.run('setup', tty=True, typed=self.TYPED_REAL_NO_FILE, limit=240)
        self.assertNotIn('Traceback', r.out)
        self.assertIn('lands work in real work', r.out)
        self.assertNotIn('real work needs its own landing account', r.out)

    def test_the_doctor_at_the_end_of_a_terminal_set_up_calls_a_next_step_a_to_do(self):
        need_openssl()
        files, executable, kept = shapes.clean_small()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        r = day.run(
            'setup', tty=True, answers=dict(ANSWERS, project='existing'), typed=self.TYPED_REAL_NO_FILE, limit=240
        )
        self.assertEqual(r.code, 0, r.out[-400:])
        self.assertNotIn('PROBLEM Branch protection is not as the factory needs it', r.out)
        self.assertNotIn('PROBLEM The owners file is not as the factory needs it', r.out)
        self.assertIn('to do   The token for the reviewer account', r.out)  # a next step is a to-do, not a problem
        self.assertNotIn('(run protect --apply)', r.out)

    def pool_of_two(self, mode, reviewer):
        """The real command, a terminal and an answers file; the owner types yes to two accounts. (typed, code, out)"""
        need_openssl()
        files, executable, kept = shapes.clean_small()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        typed = [(a, 'y' if a == r'two GitHub accounts' else b) for a, b in self.TYPED_REAL_NO_FILE]
        typed = [(a, b) for a, b in typed if a != r'practice or real'] + [(r'practice or real', mode)]
        r = day.run('setup', tty=True, answers=dict(ANSWERS, reviewer=reviewer), typed=typed, limit=240)
        return day, r

    def roles(self, out):
        """{role: its GitHub account} from the table of who runs what, as set-up prints it."""
        rows = [x.split(' | ') for x in out.splitlines() if x.startswith('info    ') and ' | ' in x]
        return {
            r[0].split()[-1]: r[2] for r in rows if len(r) > 2 and r[0].split()[-1] in ('reviewer', 'merger', 'runner')
        }

    def test_with_two_accounts_in_practice_account_two_may_be_the_owners_own_login(self):
        day, r = self.pool_of_two('practice', 'the-owner')  # the owner is signed in as the-owner
        self.assertNotIn('Traceback', r.out)
        self.assertIn('opened the settings pull request', r.out)  # the doctor's own lines about keys come after it
        self.assertEqual(self.roles(r.out), {'reviewer': 'the-owner', 'merger': 'the-owner', 'runner': 'the-owner'})

    def test_with_two_accounts_in_real_work_the_owners_own_login_is_refused_for_account_two_and_nothing_is_written(
        self,
    ):
        day, r = self.pool_of_two('real', 'the-owner')
        self.assertNotEqual(r.code, 0)
        self.assertIn('real work needs an account for account two that is not the one you sign in with', r.out)
        self.assertIn('Two accounts with your own login as account two is for practice mode', r.out)
        self.assertNotIn('opened the settings pull request', r.out)
        self.assertNotIn('Write it', r.out)

    def test_with_two_accounts_in_real_work_another_account_two_goes_on(self):
        day, r = self.pool_of_two('real', 'bot-review')
        self.assertNotIn('Traceback', r.out)
        self.assertNotIn('real work needs an account for account two', r.out)
        self.assertIn('opened the settings pull request', r.out)
        self.assertEqual(self.roles(r.out), {'reviewer': 'bot-review', 'merger': 'bot-review', 'runner': 'bot-review'})

    def test_in_real_work_no_account_an_agent_holds_is_the_owners_own_sign_in_by_whichever_role(self):
        need_openssl()
        for role in ('builder', 'reviewer'):
            with self.subTest(role=role):
                files, executable, kept = shapes.clean_small()
                day = firstday.Day(files, executable, kept=kept)
                self.addCleanup(day.close)
                typed = [(a, 'n' if a == r'two GitHub accounts' else b) for a, b in self.TYPED_REAL_NO_FILE]
                r = day.run('setup', tty=True, answers=dict(ANSWERS, **{role: 'the-owner'}), typed=typed, limit=240)
                self.assertNotEqual(r.code, 0)
                self.assertIn('in real work the %s account is held by the machine or an agent' % role, r.out)
                self.assertNotIn('opened the settings pull request', r.out)

    def test_typed_at_a_terminal_two_accounts_with_the_owners_own_login_in_practice_can_be_typed_in_order(self):
        need_openssl()
        files, executable, kept = shapes.clean_small()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        typed = [
            (r'the repository you mean', 'y'),
            (r'must never appear', 'none'),
            (r'Which tool is this chat', 'claude'),
            (r'Allow one model family for both', 'y'),
            (r'account or app that lands work', ''),  # the default: the account the owner is signed in with
            (r'account the builder AI uses', 'bot-build'),
            (r'the second account, the one the reviewing AI', 'the-owner'),
            (r'two GitHub accounts', 'y'),
            (r'GitHub name you are signed in with', 'the-owner'),
            (r'GitHub login will you approve under', 'owner'),
            (r'Which must stay green', ''),
            (r'Who set your checks up', '-'),
            (r'Do your tests use a database', 'n'),
            (r'Numbers of the lines you want to be asked about', ''),
            (r'before they count as stuck', ''),
            (r'practice or real', 'practice'),
            (r'does anything build or go live', 'no'),
            (r'cloud account or a server, where', 'no'),
            (r'Hide these files from the kit', 'y'),
            (r'Is this table right', 'y'),
            (r'Write it', 'y'),
            (r'type its name \(no, nothing here reaches a cloud\)', 'no, nothing here reaches a cloud'),
            (r'Send the settings to GitHub now', 'y'),
        ]
        answers = {k: v for k, v in dict(ANSWERS, reviewer='the-owner').items() if k != 'merger'}  # the lander: typed
        r = day.run('setup', tty=True, answers=answers, typed=typed, limit=240)
        self.assertNotIn('already has another role', r.out)
        self.assertIn('opened the settings pull request', r.out)
        self.assertEqual(self.roles(r.out), {'reviewer': 'the-owner', 'merger': 'the-owner', 'runner': 'the-owner'})

    def test_a_typed_yes_stands_for_the_run_when_the_owner_asks_to_be_asked_about_a_line_again(self):
        need_openssl()
        files, executable, kept = shapes.clean_small()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        typed = [(a, '1' if 'Numbers of the lines' in a else b) for a, b in self.TYPED_REAL_NO_FILE]
        typed = [(r'Who set your checks up', '-'), (r'Does this repository already hold work', 'existing')] + typed
        r = day.run('setup', tty=True, typed=typed, limit=240)
        self.assertEqual(
            r.out.count('Is this the repository you mean?'), 1, r.out
        )  # the typed words are not asked twice
        self.assertEqual(r.out.count('I understand this has not run for real" (yes or no)'), 1, r.out)
        self.assertNotIn('You did not say yes', r.out)
        self.assertNotIn('The answers file', r.out)  # no answers file in this run
        self.assertNotIn('Read this to the owner', r.out)  # and no chat
        self.assertIn('Does this repository already hold work', r.out)  # the line the owner chose was asked again

    def test_an_empty_repository_with_a_file_that_says_existing_stops_in_plain_words(self):
        need_openssl()
        files, executable, kept = shapes.empty_folder()
        day = firstday.Day(files, executable, kept=kept)
        self.addCleanup(day.close)
        r = day.run('setup', tty=True, answers=dict(ANSWERS, project='existing'), typed=TYPED_REAL, limit=120)
        self.assertNotIn('Traceback', r.out)
        self.assertNotIn('MapError', r.out)


if __name__ == '__main__':
    unittest.main()
