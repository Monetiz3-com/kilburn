"""Set-up speaks the chat side's words, through the real wizard: what an answers file may not give, a yes that
contradicts itself, the opening words, the account that lands work asked first, the private names, what the chat
states of itself, and the deploy question with a planted deploy workflow."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from chatstart import answers as chat
from chatstart import names, setupsays
from onboarding import wizard

from helpers import repo_with_origin, sh
from sfk import leaks, setupstops
from sfk.common import FactoryError

FILE = {  # what a chat's answers file may hold: nothing the owner must type
    'repo': 'acme/widgets',
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'acme-builder',
    'reviewer': 'acme-reviewer',
    'runner': 'acme-runner',
    'merger': 'acme-lander',
    'logins_in': 'config',
    'owners': 'acme-owner',
    'test_cmd': 'npm test',
    'doctor': 'n',
}
BASE = (  # what a person at a terminal types for the questions a test is not about
    ('GitHub repository', 'acme/widgets'),
    ('lands work', 'acme-lander'),
    ('builder AI', 'acme-builder'),
    ('reviewing AI', 'acme-reviewer'),
    ('signed in with', 'acme-runner'),
    ('approve under', 'acme-owner'),
    ('could not find how', 'make test'),
    ('Can this project', 'no'),  # Enter alone asks again, so a person types an answer
    ('When a change is merged', 'no'),
)
WORKFLOW = 'name: ship\non: push\njobs:\n  go:\n    steps:\n      - run: aws s3 sync . s3://live\n'


def second_tools_guard_shown(case):
    """For a test that is about something else than the arrangement of tools: the second tool's guard is taken as shown
    on a real run (it is not yet), so that no job is left without a tool. The test says so; the stop itself is held
    by test_an_arrangement_that_cannot_work.py, and a test that does not call this meets the stop."""
    from sfk import adapters

    patch = mock.patch.object(type(adapters.for_model({'command': ['codex']})), 'pretool_hook', True)
    patch.start()
    case.addCleanup(patch.stop)


class Setup(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        for target, name, new in (
            (wizard.gates, 'prove_gate', lambda *a, **k: []),
            (wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)),
            (adopt, 'safe_label', lambda gh, cfg: (cfg['label'], '')),
            (wizard.firstrun, 'github_problem', lambda *a, **k: ''),
            (wizard.setup, 'doctor', lambda *a, **k: 0),
        ):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.lines, self.asked = [], []

    def written(self):
        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def by_hand(self, says=(), **kw):
        """A person at a terminal: `says` maps a word of a prompt to the reply; everything else is Enter."""

        def ask(prompt):
            self.asked.append(prompt)
            got = next((v for k, v in tuple(says) + BASE if k in prompt), '')
            return got() if callable(got) else got

        return wizard.run(self.root, ask=ask, out=self.lines.append, env={}, **dict({'prove': lambda *a: []}, **kw))

    def said(self):
        return '\n'.join(self.lines)

    def deploy_workflow(self):
        (self.root / '.github' / 'workflows').mkdir(parents=True)
        (self.root / '.github' / 'workflows' / 'ship.yml').write_text(WORKFLOW)
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'a workflow that ships', cwd=self.root)
        sh(
            'git', 'push', '-q', 'origin', 'HEAD', cwd=self.root
        )  # the scan reads the default branch as the origin holds it


class TheOwnersOwnWordsAreNeverTakenFromAFile(Setup):
    def test_each_typed_key_in_a_file_is_refused_with_its_sentence_and_nothing_is_written(self):
        for key in chat.TYPED:
            with self.subTest(key=key), self.assertRaises(FactoryError) as e:
                wizard.run(self.root, out=self.lines.append, answers=dict(FILE, **{key: 'y'}), env={}, file=True)
            self.assertIn('"%s" must be typed by you' % key, str(e.exception))
            self.assertFalse((self.root / '.factory' / 'config.json').exists(), key)

    def test_a_typed_key_missing_from_the_file_is_asked_at_the_terminal(self):
        replies = iter(['practice', 'no', 'y', 'n'])  # the mode, what goes live, write, send
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return (
                next(replies) if prompt.startswith(('Is this a practice', 'When a change', '\nWrite', 'Send')) else ''
            )

        wizard.run(
            self.root,
            ask=ask,
            out=self.lines.append,
            answers=dict(FILE, project='new'),
            env={},
            prove=lambda *a: [],
            file=True,
        )
        self.assertEqual(self.written()['mode'], 'practice')
        self.assertEqual(len([x for x in asked if x.startswith('Is this a practice')]), 1)

    def test_the_same_answers_given_without_the_file_route_are_taken(self):  # a test or script is not a chat's file
        self.assertEqual(wizard.run(self.root, out=quiet, answers=dict(FILE, write='y', publish='n'), env={}), 0)
        self.assertEqual(self.written()['accounts']['merger'], 'acme-lander')

    def test_every_key_the_wizard_always_asks_is_in_the_answers_keys_or_typed(self):
        missing = sorted(k for k in wizard.ASKED if k not in chat.KEYS and k not in chat.TYPED)
        self.assertEqual(missing, [])


class AYesThatContradictsItselfIsAskedAgain(Setup):
    def test_write_is_asked_again_and_a_blank_is_a_no(self):
        with self.assertRaises(FactoryError):  # a contradiction three times is never taken as a yes
            self.by_hand([('Write it', 'yes, but no')])
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertIn(chat.ASK_AGAIN, self.said())
        self.assertEqual(len([x for x in self.asked if x.startswith('\nWrite')]), 3)

    def test_the_default_of_the_question_that_writes_files_is_no(self):
        self.assertEqual(self.by_hand(), 1)  # Enter at every question: nothing is written
        self.assertIn('nothing written', self.said())
        self.assertFalse((self.root / '.factory').exists())


class TheOpeningWordsAndTheLandingAccountFirst(Setup):
    def test_the_opening_is_said_before_the_first_question_and_the_lander_is_asked_before_the_builder(self):
        with mock.patch.object(wizard, 'signed_in_login', return_value=''):
            self.by_hand()
        text = self.said()
        shown = chat.opening(0, True)[0].replace('and you have 0;', 'and this computer shows 0 so far;')
        self.assertIn(shown, text)  # before any account is named the count is what this computer shows
        self.assertIn(chat.landing_words(''), text)
        lander = next(i for i, q in enumerate(self.asked) if q.startswith('The account or app that lands'))
        builder = next(
            i for i, q in enumerate(self.asked) if q.startswith('The GitHub name of the account the builder')
        )
        self.assertLess(lander, builder)

    def test_with_no_terminal_the_opening_says_what_no_terminal_means(self):
        said = []
        setupsays.opening(said.append, {}, 'someone', terminal=False)
        self.assertIn(chat.opening(3, False)[0], said)

    def test_the_mode_is_said_with_whether_the_owner_chose_it(self):
        self.by_hand([('Is this a practice', 'practice')])
        self.assertIn('mode: practice', self.said())
        self.assertNotIn('(you did not choose)', self.said())

    def test_a_missing_login_is_refused_with_the_sentence_for_its_role(self):
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, out=quiet, answers={k: v for k, v in FILE.items() if k != 'builder'}, env={})
        self.assertIn(chat.unknown_login('builder'), str(e.exception))

    def test_an_owner_name_with_a_space_is_given_one_without(self):
        replies = iter(['Ann Lee', 'ann-lee'])
        self.by_hand([('approve under', lambda: next(replies))])
        self.assertIn('for example: ann-lee', self.said())


class ThePrivateNamesAreKeptOutOfGit(Setup):
    def test_the_names_are_kept_when_set_up_writes_and_not_before(self):
        self.by_hand([('Which names must never', 'Acme, Globex'), ('Write it', 'n')])
        self.assertEqual(leaks.listed_terms(self.root), [])
        self.lines.clear()
        self.by_hand([('Which names must never', 'Acme, Globex'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(sorted(leaks.listed_terms(self.root)), ['Acme', 'Globex'])
        self.assertIn('Kept 2 private name(s)', self.said())
        self.assertEqual(names.parse('none'), [])


class WhatTheChatStatesOfItself(Setup):
    def test_the_count_and_the_tool_are_recorded_as_stated_and_the_judge_said(self):
        two = dict(builder_model='gpt', reviewer_model='claude')  # a chat that is Claude Code has Codex build
        given = dict(FILE, loaded='3,1,2', tool='Claude Code', **two)
        wizard.run(self.root, out=self.lines.append, answers=given, env={})
        self.assertEqual((given['chat_loaded'], given['chat_loaded_by']), ([3, 1, 2], 'stated'))
        self.assertEqual((given['chat_family'], given['chat_family_by']), ('claude', 'stated'))
        self.assertIn('This chat is Claude Code (stated by the chat, not measured).', self.said())

    def test_a_count_that_is_not_three_numbers_records_nothing(self):
        given = dict(FILE, loaded='many', tool='')
        wizard.run(self.root, out=quiet, answers=given, env={})
        self.assertNotIn('chat_loaded', given)
        self.assertNotIn('chat_family', given)
        with self.assertRaises(FactoryError):  # a tool that is neither is said, not guessed
            wizard.run(self.root, out=quiet, answers=dict(FILE, tool='the best one'), env={})


class TheDeployQuestion(Setup):
    NO_SANDBOX = 'practice mode has no sandbox'  # the core's refusal: practice is refused while a merge may go live

    def refused(self, **kw):
        """Practice with a merge that may go live is refused as soon as the deploy answer is given, nothing written."""
        with self.assertRaises(FactoryError) as caught:
            self.by_hand(**kw)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertIn(self.NO_SANDBOX, str(caught.exception))
        return caught.exception

    def test_a_deploy_workflow_fills_the_answer_with_yes_prints_the_signs_and_the_hazard_line(self):
        self.deploy_workflow()
        self.refused(says=[('When a change', 'yes'), ('Write it', 'y'), ('Send the', 'n')])
        text = self.said()
        self.assertIn('Files that can put this project live: .github/workflows/ship.yml.', text)
        self.assertTrue([q for q in self.asked if q.startswith('When a change is merged here')], self.asked)
        self.assertNotIn('[', [q for q in self.asked if q.startswith('When a change')][0])  # no answer is pre-filled
        self.assertFalse([q for q in self.asked if q.startswith('\nWrite')])  # refused before Write it is asked

    def test_not_sure_counts_as_yes_and_a_project_with_no_sign_is_not_warned(self):
        self.deploy_workflow()
        self.refused(says=[('When a change', 'not sure'), ('Write it', 'y'), ('Send the', 'n')])
        self.lines.clear()
        sh('git', 'rm', '-rq', '.github', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'no workflow', cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'HEAD', cwd=self.root)
        self.by_hand([('Write it', 'y'), ('Send the', 'n')])
        self.assertNotIn('live site in danger', self.said())
        self.assertEqual(self.written()['deploy_goes_live'], 'no')

    def test_a_no_over_signs_from_an_answers_route_is_refused_with_the_sentence(self):
        self.deploy_workflow()
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, out=quiet, answers=dict(FILE, deploy_goes_live='no', write='y'), env={})
        self.assertIn(chat.live_no_refused('no', ['.github/workflows/ship.yml'], False), str(e.exception))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_typed_no_is_recorded_through_the_one_function_and_the_by_field_is_never_written(self):
        self.deploy_workflow()
        with mock.patch('sfk.common.owner_asks'):  # the terminal and the typed sentence, which a test cannot give
            self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        cfg = self.written()
        self.assertEqual(cfg['deploy_goes_live'], 'no')
        self.assertNotIn('deploy_goes_live_by', cfg)
        self.assertTrue(setupstops.deploy_no_recorded(cfg, self.root))
        self.assertIn('Your words that nothing goes live here are recorded.', self.said())
        self.assertNotIn('live site in danger', self.said())

    def test_a_no_without_the_typed_words_is_kept_as_not_sure_and_said(self):
        self.deploy_workflow()
        no_terminal = FactoryError('there is no terminal here')
        with mock.patch('sfk.common.owner_asks', side_effect=no_terminal), self.assertRaises(FactoryError) as stop:
            self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertIn('No tool may run these jobs', str(stop.exception))  # kept as not sure: the unguarded tool stops
        self.assertIn('I keep your answer as "not sure"', self.said())
        self.assertIn('A merge here may put your live site in danger', self.said())
        self.assertFalse((self.root / '.factory' / 'config.json').exists())  # kept as not sure, so practice is refused
        self.assertIn(self.NO_SANDBOX, str(stop.exception))  # and the stop for practice mode comes with it


def quiet(*_):
    pass


if __name__ == '__main__':
    unittest.main()
