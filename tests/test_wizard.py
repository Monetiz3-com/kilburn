"""setup: the guided config, asked interactively or answered from a file."""

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from adoption import adopt
from chatstart import answers as chat
from chatstart import names
from freshstart import chatside
from onboarding import wizard
from projectasks import projectchecks, projectqs
from protection import keys

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import FakeGitHub
from helpers import no_fetch, repo_with_origin, sh, trusted
from sfk.common import FactoryError, config_problems, load_config

FACTORY = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'

ANSWERS = {
    'repo': 'acme/widgets',
    'chat_family': 'codex',
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'acme-builder',
    'reviewer': 'acme-reviewer',
    'reviewer2': '',
    'runner': 'acme-runner',
    'merger': 'acme-lander',
    'logins_in': 'config',
    'parallel': '3',
    'owners': 'acme-owner',
    'test_cmd': 'npm test',
    'write': 'y',
    'doctor': 'n',
}


def without_typed(answers):
    """An answers file never holds what the owner types: the mode, the yes to write, the yes to send."""
    return {k: v for k, v in answers.items() if k not in chat.TYPED}


ONE_TOOL = dict(reviewer_model='claude')  # one tool does every job, so none is left without a guard (typed below)
TYPED_ONE_TOOL = 'go on\ny\ny\n\n\nno\n\ny\nn\n'  # as the next, with the yes to one family on both sides
TYPED_AT_THE_TERMINAL = (
    'go on\ny\n\n\nno\n\ny\nn\n'  # problems (gh is signed out), the remote, pool, mode, deploy, table, write, send
)


def at_a_terminal(args, text, **kw):
    """A process whose standard input is a real terminal (a pty), with `text` typed into it: the owner at a keyboard."""
    import pty

    master, slave = pty.openpty()
    proc = subprocess.Popen(args, stdin=slave, text=True, **kw)
    os.close(slave)
    os.write(master, text.encode())
    proc._master = master  # kept open until the process ends
    return proc


def quiet(*_):
    pass


def key_file():
    """A file standing for the owner's public key, outside every project (the wizard only checks where it is)."""
    path = Path(tempfile.mkdtemp()) / 'owner.pub'
    path.write_text('public key\n')
    return str(path)


KEY = key_file()
URL = 'https://approve.example.org/press'


def setUpModule():
    # the wizard tests are about the answers; the proof of the gate has its own tests (test_gate_proof.py)
    patcher = mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: [])
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)
    # nor does it reach GitHub: publishing the settings has its own tests (test_setup_finish.py)
    pub = mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1))
    pub.start()
    unittest.addModuleCleanup(pub.stop)
    label = mock.patch.object(adopt, 'safe_label', lambda gh, cfg: (cfg['label'], ''))  # nor does it ask which labels
    label.start()
    unittest.addModuleCleanup(label.stop)


def tearDownModule():
    unittest.case.doModuleCleanups()  # pytest skips them: the patches would outlive this file


# Every question an owner is asked, in its exact words (the end of each, where the default is shown, is cut off). A
# question added later fails the two tests that hold this list until someone decides it is an owner's question.
LANDER = "The account or app that lands work (the machine's own identity, or the one this computer's merge job uses)"
DEPLOY = (
    'When a change is merged here, does anything build or go live by itself? yes, no, or not sure; not sure counts as '
    'yes'
)
ACCOUNTS = (
    names.ASK,
    chatside.TOOL,
    LANDER,
    'The GitHub name of the account the builder AI uses. The factory needs two separate accounts, one that writes the '
    'code and one that reviews it, so that neither checks its own work; they may be accounts you already have',
    'The GitHub name of the second account, the one the reviewing AI uses (it must differ from the first)',
    keys.QUESTION,
    'The GitHub name you are signed in with on this computer (the factory could not read it)',
    projectqs.owner_ask(''),
    'Is this a practice project or real work? Practice: the AIs run as you on this computer, so use it only for '
    'something you can afford to lose. Real: work on a real project; next you choose where its agents run, in a '
    "container (which holds a copy of the tool's sign-in and nothing else of yours) or on this computer (with your "
    "account's reach). Answer practice or real",
    DEPLOY,
    chatside.REACH,
)
CLOSING = (
    'Numbers of the lines you want to be asked about instead, or Enter to go on',
    'Is this table right (y/n)',
    '\nWrite it (y/n)',
    'Send the settings to GitHub now, as a pull request (y/n)',
)
OWNER_QUESTIONS = {
    'existing': ACCOUNTS + (projectqs.NEED_NAMES % 'main',) + CLOSING,
    'new': ACCOUNTS
    + ('In one sentence, what is this project for? It goes in the README, which the first plan is checked against',)
    + CLOSING,
}


@slow
class Setup(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        # these tests answer by hand but do not reach GitHub: its own tests are in test_w21_strangers_setup.py
        reach = mock.patch.object(wizard.firstrun, 'github_problem', lambda *a, **k: '')
        reach.start()
        self.addCleanup(reach.stop)

    @staticmethod
    def exact(asked):
        return tuple(x.rsplit(' [', 1)[0].rstrip(': ') if x.endswith(']: ') else x.rstrip(': ') for x in asked)

    def written(self):
        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def test_a_settings_file_that_becomes_a_link_while_set_up_runs_is_not_written_through(self):
        out = Path(tempfile.mkdtemp())
        (out / 'theirs.json').write_text('{"mine": 1}\n')
        config = self.root / '.factory' / 'config.json'

        def swapped(gh, cfg):  # the owner (or anything else) swaps the file for a link after set-up wrote it
            config.unlink()
            config.symlink_to(out / 'theirs.json')
            return 'another-label', 'the label was changed'

        with mock.patch.object(adopt, 'safe_label', swapped), self.assertRaises(FactoryError):
            wizard.run(self.root, out=quiet, answers=ANSWERS, env={})
        self.assertEqual((out / 'theirs.json').read_text(), '{"mine": 1}\n')

    def test_answers_write_a_usable_config(self):
        self.assertEqual(wizard.run(self.root, out=quiet, answers=ANSWERS, env={}), 0)
        cfg = self.written()
        self.assertEqual(cfg['repo'], 'acme/widgets')
        self.assertEqual(cfg['models']['secondary'], {'family': 'claude', 'command': wizard.FAMILIES['claude']})
        self.assertEqual(cfg['models']['primary'], {'family': 'gpt', 'command': wizard.FAMILIES['gpt']})
        self.assertEqual(cfg['accounts']['builder'], 'acme-builder')
        self.assertEqual(cfg['accounts']['reviewer'], 'acme-reviewer')
        self.assertEqual(cfg['parallel'], 3)
        self.assertEqual(cfg['owners'], ['acme-owner'])
        self.assertEqual(cfg['test_cmd'], 'npm test')
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            self.assertEqual(config_problems(load_config(self.root)), [])

    def test_mode_is_the_owners_own_answer_and_practice_by_default(self):
        wizard.run(self.root, out=quiet, answers=dict(ANSWERS, checks_on='computer'), env={})
        self.assertEqual(self.written()['mode'], 'practice')
        wizard.run(self.root, out=quiet, answers=dict(ANSWERS, checks_on='practice'), env={})
        self.assertEqual(self.written()['mode'], 'practice')  # the older way to say it, still understood
        with mock.patch('sfk.sandbox.real_work_problem', return_value=''):  # the container is named in the settings
            wizard.run(
                self.root,
                out=quiet,
                answers=dict(ANSWERS, mode='real', understood='yes'),
                env={},
                sandbox_level=lambda cfg: (False, 'ok      isolation: container'),
            )
        self.assertEqual(self.written()['mode'], 'real')

    def test_set_up_asks_nothing_about_how_the_model_tools_reach_their_service(self):
        """The owner is never asked a technical question: model_access is a settings row, and doctor says which."""
        asked = []
        with mock.patch('sfk.sandbox.real_work_problem', return_value=''):
            wizard.run(
                self.root,
                out=quiet,
                ask=lambda prompt: asked.append(prompt) or '',
                answers=dict(ANSWERS, mode='real', understood='yes'),
                env={},
                sandbox_level=lambda cfg: (False, 'ok      isolation: container'),
            )
        self.assertFalse([q for q in asked if 'subscription sign-ins' in q or 'API keys' in q], asked)
        self.assertNotIn('model_access', json.dumps(self.written()))

    def test_logins_kept_only_on_the_machine_are_refused_because_the_merge_job_reads_main(self):
        with self.assertRaises(FactoryError) as why:
            wizard.run(self.root, out=quiet, answers=dict(ANSWERS, logins_in='machine'), env={})
        self.assertIn('answer config', str(why.exception))
        enter = {k: v for k, v in ANSWERS.items() if k != 'logins_in'}  # Enter: the answer is taken as it is
        wizard.run(self.root, out=quiet, answers=enter, env={})
        self.assertEqual(self.written()['accounts']['builder'], 'acme-builder')

    def test_a_login_in_the_config_wins_over_the_environment(self):
        wizard.run(self.root, out=quiet, answers=ANSWERS, env={})
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_LOGIN': 'someone-else'}):
            self.assertEqual(load_config(self.root)['accounts']['builder'], 'acme-builder')

    def test_one_account_for_two_roles_is_refused(self):
        with self.assertRaisesRegex(FactoryError, 'another role'):
            wizard.run(self.root, out=quiet, answers=dict(ANSWERS, reviewer='ACME-builder'), env={})
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_an_agent_account_typed_as_an_owner_is_refused_with_the_sentence(self):
        for owner in ('acme-builder', 'ACME-Reviewer', 'acme-owner, acme-builder', 'acme-lander'):
            with self.subTest(owner=owner):
                with self.assertRaisesRegex(FactoryError, 'an account the AIs use'):
                    wizard.run(self.root, out=quiet, answers=dict(ANSWERS, owners=owner), env={})
                self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_nobody_to_approve_is_refused_before_anything_is_written(self):
        with self.assertRaisesRegex(FactoryError, 'someone has to approve'):
            wizard.run(self.root, out=quiet, answers=dict(ANSWERS, owners='-'), env={})
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_an_email_is_not_a_login(self):
        with self.assertRaisesRegex(FactoryError, 'not an email'):
            wizard.run(self.root, out=quiet, answers=dict(ANSWERS, builder='a' + '@example.com'), env={})

    def test_one_family_needs_an_explicit_yes(self):
        same = dict(ANSWERS, reviewer_model='claude')
        with self.assertRaisesRegex(FactoryError, 'different reviewing model'):
            wizard.run(self.root, out=quiet, answers=dict(same, one_family_ok='n'), env={})
        wizard.run(self.root, out=quiet, answers=dict(same, one_family_ok='y'), env={})
        self.assertFalse(self.written()['require_two_families'])

    def test_bad_counts_and_choices_are_refused(self):
        for bad in ({'parallel': '0'}, {'parallel': 'two'}, {'builder_model': 'x'}):
            with self.assertRaises(FactoryError, msg=bad):
                wizard.run(self.root, out=quiet, answers=dict(ANSWERS, **bad), env={})

    def test_a_settings_file_garbled_by_hand_is_set_aside_and_set_up_asks_again(self):
        cfg = self.root / '.factory' / 'config.json'
        cfg.parent.mkdir(exist_ok=True)
        first, second = '{"repo": "acme/widgets", "lander": ', '{"again": '
        cfg.write_text(first)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            import contextlib
            import io

            import factory

            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(err):
                factory.main(['doctor'])
            self.assertIn('Run set-up to start afresh', err.getvalue())  # the problem says the next step
        # the owner answers no to writing: nothing is moved and nothing is lost
        self.assertEqual(wizard.run(self.root, out=quiet, answers=dict(ANSWERS, write='n'), env={}), 1)
        self.assertEqual(cfg.read_text(), first)
        self.assertFalse(list(cfg.parent.glob('config.json.broken*')))
        lines = []
        self.assertEqual(wizard.run(self.root, out=lines.append, answers=ANSWERS, env={}), 0)
        self.assertEqual(self.written()['repo'], 'acme/widgets')
        self.assertEqual((cfg.parent / 'config.json.broken').read_text(), first)
        self.assertTrue(any('keep the old ones aside if you write' in x for x in lines), lines)
        cfg.write_text(second)  # garbled again: the first copy stays as it was
        self.assertEqual(wizard.run(self.root, out=quiet, answers=ANSWERS, env={}), 0)
        self.assertEqual((cfg.parent / 'config.json.broken').read_text(), first)
        self.assertEqual((cfg.parent / 'config.json.broken1').read_text(), second)

    def test_no_to_write_writes_nothing(self):
        self.assertEqual(wizard.run(self.root, out=quiet, answers=dict(ANSWERS, write='n'), env={}), 1)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_keys_it_does_not_ask_about_are_kept(self):
        path = self.root / '.factory' / 'config.json'
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                trusted(
                    self.root,
                    {
                        'repo': 'acme/widgets',
                        'risk_paths': {'db/**': 'database'},
                        'max_failures': 5,
                    },
                )
            )
        )
        wizard.run(self.root, out=quiet, answers=ANSWERS, env={})
        cfg = self.written()
        self.assertEqual(
            (cfg['risk_paths'], cfg['max_failures'], cfg['repo']), ({'db/**': 'database'}, 5, 'acme/widgets')
        )

    def test_interactive_blank_takes_the_default_and_a_wrong_answer_is_asked_again(self):
        path = self.root / '.factory' / 'config.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets'})))
        replies = iter(
            [
                '',  # no private names
                '',  # which tool this chat is: not said
                'acme-lander',
                'acme-builder',
                'acme-builder',  # same as the builder: asked again
                'acme-reviewer',
                '',  # not two accounts
                'acme-runner',  # no sign-in found on this computer: the one thing it cannot work out
                'acme-owner',  # who approves
                '',  # practice project
                'no',  # nothing goes live here
                'no',  # no cloud is reached
                'make test',  # a project with code and no runner the kit knows: it is asked how the tests run
                '',  # the commands that stay green: as found
                '',  # the checks its main branch requires could not be read: kept as they are
                '',  # no line of what the kit found is asked again
                '',  # which test tool the files do not show: left, the gate runs as unittest
                '',  # the table of accounts is right
                'y',  # write
                'y',  # put the settings on GitHub
            ]
        )
        asked, lines = [], []

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with mock.patch.object(wizard.setup, 'doctor', return_value=0):  # doctor has its own tests
            self.assertEqual(wizard.run(self.root, ask=ask, out=lines.append, env={}, prove=lambda *a: []), 0)
        cfg = self.written()
        self.assertEqual(cfg['repo'], 'acme/widgets')
        self.assertEqual(cfg['parallel'], 2)
        self.assertFalse([x for x in asked if 'approve a spec' in x], asked)
        self.assertNotIn('spec_review', cfg)  # set-up lands work by the job, where every spec is reviewed: no question
        self.assertEqual(cfg['accounts']['reviewer'], 'acme-reviewer')
        self.assertIn(
            '  that login already has another role: each role needs its own account, so give a different login', lines
        )
        self.assertFalse([x for x in asked if 'GitHub repository' in x or 'How many' in x], asked)
        self.assertTrue(asked[3].startswith('The GitHub name of the account the builder AI uses'))

    def test_an_existing_project_is_asked_only_what_an_owner_can_answer(self):
        for i in range(5):  # a project that is plainly not new: code, a build file, and a history
            (self.root / ('mod%d.py' % i)).write_text('x = %d\n' % i)
            (self.root / 'package.json').write_text('{"scripts": {"test": "jest"}}\n')
            sh('git', 'add', '-A', cwd=self.root)
            sh('git', 'commit', '-q', '-m', 'work %d' % i, cwd=self.root)
        (self.root / '.factory').mkdir()
        (self.root / '.factory' / 'config.json').write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets'})))
        replies = iter(  # five commits: a history, so the mode has no default and is typed
            [
                '',
                '',
                'acme-lander',
                'acme-builder',
                'acme-reviewer',
                '',  # not two accounts
                'acme-runner',
                'acme-owner',
                'practice',
                *(
                    'no',
                    'no',
                    '',
                    'test',
                    '',
                    '',
                    '',
                    '',
                ),  # deploy, cloud, commands, scripts (struck: test), names, who, ...
                'y',
                'y',
            ]
        )
        asked, lines = [], []

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with mock.patch.object(wizard.setup, 'doctor', return_value=0):  # doctor has its own tests
            self.assertEqual(wizard.run(self.root, ask=ask, out=lines.append, env={}), 0)
        said = projectchecks.commands_question(self.root)[1] + " Separated by ';' ('-' for none)"
        want = (
            ACCOUNTS + (said, projectqs.BY_NAME % ('test', ''), projectqs.NEED_NAMES % 'main', projectqs.WHO) + CLOSING
        )  # the commands that stay green, asked first
        self.assertEqual(self.exact(asked), want, asked)  # the number and the words of each
        text = '\n'.join(lines)
        self.assertEqual(self.written()['project'], 'existing')
        self.assertEqual(self.written()['agent_scripts_no'], ['test'])  # what the owner struck is written
        self.assertIn('I treat this as an existing project', text)
        for jargon in ('merge_mode', 'approval_source', 'NOT SET', '"old_queue_handover"', '"risk_paths"'):
            self.assertNotIn(jargon, text)  # nothing the owner cannot read, and no dump of the settings file
        self.assertIn('The factory lands work itself, under an account no AI uses', text)
        self.assertFalse((self.root / 'src').exists() or (self.root / 'tests').exists())
        self.assertIn('For whoever administers GitHub for you', text)
        listed = (
            self.root.parent / '.factory-records' / self.root.name / 'for-whoever-administers-github.txt'
        ).read_text()
        self.assertTrue(
            listed.startswith('Kilburn, the software factory for the GitHub repository acme/widgets, needs'), listed
        )
        self.assertIn("2. On the computer that runs the factory, store each account's token", listed)
        self.assertFalse((self.root / 'for-whoever-administers-github.txt').exists())  # beside the project, not in it
        self.assertIn("store each account's token", text.split('For whoever administers GitHub for you')[1])
        self.assertIn('Files of your own project that I would change:', text)
        self.assertIn('I leave alone: your source code', text)
        self.assertNotIn('README.md: add', text)  # an existing project's own README is not touched
        self.assertNotIn(
            'For the owner', (self.root / 'README.md').read_text() if (self.root / 'README.md').exists() else ''
        )
        self.assertIn('.gitignore: add', text)  # what is touched is listed, with why
        self.assertIn("so the factory's own working files are never saved", text)

    def test_a_new_project_is_asked_one_question_more_and_no_starter_questions(self):
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'only a README', cwd=self.root)
        (self.root / '.factory').mkdir()
        (self.root / '.factory' / 'config.json').write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets'})))
        replies = iter(
            [
                *(
                    '',
                    '',
                    'acme-lander',
                    'acme-builder',
                    'acme-reviewer',
                    '',
                    'acme-runner',
                    'acme-owner',
                    '',
                    'no',
                    'no',
                ),
                *('It sells widgets.', '', '', 'y', 'n'),
            ]
        )
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            self.assertEqual(wizard.run(self.root, ask=ask, out=quiet, env={}), 0)
        self.assertEqual(self.exact(asked), OWNER_QUESTIONS['new'], asked)

    def test_with_a_readable_sign_in_two_accounts_are_asked_in_the_first_hour_guides_order(self):
        # docs/FIRST_HOUR.md lists these in this order for the practice run: the lander and the runner's sign-in are
        # the owner's own login, read and not asked, and no second reviewer is asked
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'only a README', cwd=self.root)
        (self.root / '.factory').mkdir()
        (self.root / '.factory' / 'config.json').write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets'})))
        replies = iter(('', '', 'acme-builder', 'me', 'y', '', '', 'no', 'no', 'It sells widgets.', '', '', 'n'))
        asked = []

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with mock.patch.object(wizard, 'signed_in_login', lambda *a, **k: 'me'):
            with mock.patch.object(wizard.setup, 'doctor', return_value=0):
                wizard.run(self.root, ask=ask, out=quiet, env={})
        drop = (LANDER, 'The GitHub name you are signed in with on this computer (the factory could not read it)')
        want = tuple(
            projectqs.owner_ask('me') if q == projectqs.owner_ask('') else q for q in ACCOUNTS if q not in drop
        )
        self.assertEqual(self.exact(asked), want + OWNER_QUESTIONS['new'][len(ACCOUNTS) : -1], asked)  # no write

    def test_an_owner_can_say_no_ask_me_for_a_line_by_its_number(self):
        (self.root / '.factory').mkdir()
        (self.root / '.factory' / 'config.json').write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets'})))
        replies = iter(
            [
                '',
                '',
                'acme-lander',
                'acme-builder',
                'acme-reviewer',
                '',  # not two accounts
                'acme-runner',
                'acme-owner',
                '',
                'no',
                'no',
                'npm test',
                '',  # the commands that stay green: as found
                '',  # the checks its main branch requires could not be read: kept as they are
                '',  # who set the checks up: nobody named
                '2',
                'claude',
                'gpt',
                '',  # the commands that stay green, asked again
                '',  # the checks its main branch requires: kept as they are
                '',  # who set the checks up: nobody named
                '',  # the table of accounts is right
                'y',
                'n',
            ]
        )
        asked, lines = [], []

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(self.root, ask=ask, out=lines.append, env={}, prove=lambda *a: [])
        text = '\n'.join(lines)
        self.assertIn('2. I found Claude Code and Codex', text)
        self.assertTrue([x for x in asked if x.startswith('Model that writes specs')], asked)  # line 2, asked now
        self.assertEqual(self.written()['test_cmd'], 'npm test')  # the owner's own answer, asked when it was not found
        self.assertEqual(len([x for x in asked if 'GitHub name of the account' in x]), 1)  # nobody is asked twice

    def test_a_formatter_given_by_a_path_in_the_repository_runs_from_its_root_for_every_file_set_up_writes(self):
        (self.root / 'tools').mkdir()
        (self.root / 'tools' / 'fmt.sh').write_text(
            'for f in "$@"; do case "$f" in *lessons.md) echo formatted >> "$f";; esac; done\n'
        )
        lines = []
        wizard.run(
            self.root, out=lines.append, answers=dict(ANSWERS, format_cmd='sh tools/fmt.sh', publish='n'), env={}
        )
        text = '\n'.join(lines)
        self.assertNotIn('the formatter did not handle', text)  # it was found: it ran from the project's root
        self.assertTrue((self.root / '.factory' / 'lessons.md').read_text().endswith('formatted\n'))

    def test_the_repository_read_from_the_remote_is_said_not_asked(self):
        no_fetch(self)
        sh('git', 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git', cwd=self.root)
        lines = []
        wizard.run(
            self.root,
            out=lines.append,
            answers=dict({k: v for k, v in ANSWERS.items() if k != 'repo'}, repo_same='y'),
            env={},
        )
        self.assertIn('I found the repository acme/widgets, so I will set the factory up for it.', '\n'.join(lines))
        self.assertEqual(self.written()['repo'], 'acme/widgets')

    def test_a_folder_of_code_that_was_never_committed_is_an_existing_project(self):
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'empty', cwd=self.root)
        (self.root / 'src').mkdir()
        (self.root / 'src' / 'main.py').write_text('print(1)\n')  # never added: how an old folder starts
        lines = []
        wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, publish='n'), env={})
        self.assertIn('so I treat this as an existing project', '\n'.join(lines))
        self.assertEqual(self.written()['project'], 'existing')
        self.assertFalse((self.root / 'tests' / 'test_app.py').exists())  # no starter beside the owner's code

    def test_a_repository_with_a_long_history_and_no_code_is_asked_in_plain_words(self):
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)
        for i in range(5):
            (self.root / ('notes%d.md' % i)).write_text('note\n')
            sh('git', 'add', '-A', cwd=self.root)
            sh('git', 'commit', '-q', '-m', 'note %d' % i, cwd=self.root)
        asked = []

        replies = iter(
            ['acme/widgets', '', '', 'lander', 'b1', 'r1', '', 'rn', 'ow', 'practice', 'no', 'no', '', 'existing']
        )

        def ask(prompt):
            asked.append(prompt)
            return next(replies)

        with self.assertRaises(StopIteration):  # the answers after it are not what this test is about
            wizard.run(self.root, ask=ask, out=quiet, env={})
        self.assertTrue([x for x in asked if x.startswith('Does this repository already hold work you want to keep')])

    def test_a_repository_with_code_is_never_given_starter_code_even_if_the_owner_says_new(self):
        lines = []
        wizard.run(
            self.root, out=lines.append, answers=dict(ANSWERS, project='new', language='python', publish='n'), env={}
        )
        self.assertFalse((self.root / 'tests').exists() or (self.root / 'src').exists())
        self.assertIn('There is code in this repository, so I write no starter code into it.', lines)

    def test_ctrl_c_part_way_through_leaves_nothing_in_the_project(self):
        # The settings and files were written, then the owner pressed Ctrl-C: the next pull must not be refused
        answers = dict(ANSWERS, publish='n', doctor='y')
        with mock.patch.object(wizard.setup, 'doctor', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                wizard.run(self.root, out=quiet, answers=answers, env={})
        status = subprocess.run(
            ['git', '-C', str(self.root), 'status', '--porcelain'], capture_output=True, text=True
        ).stdout
        self.assertEqual(status.strip(), '')
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_ctrl_c_in_the_gate_proof_leaves_no_file_and_the_rerun_starts_from_the_project_as_it_was(self):
        # the slow proof was stopped; nothing may stay (.factory, .gitignore, docs/plan, docs/program)
        def stopped(*_):
            raise KeyboardInterrupt

        def status():
            return subprocess.run(
                ['git', '-C', str(self.root), 'status', '--porcelain', '-uall'], capture_output=True, text=True
            ).stdout.strip()

        before = status()
        with self.assertRaises(KeyboardInterrupt):
            wizard.run(self.root, out=quiet, answers=ANSWERS, env={}, prove=stopped)
        self.assertEqual(status(), before)
        lines = []
        wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, publish='n'), env={})
        self.assertTrue((self.root / '.factory' / 'config.json').exists())

    def test_a_gitignore_with_unsaved_edits_is_not_sent_in_the_settings_pull_request(self):
        # the pull request text came from the working copy, so the owner's unsaved lines would be published
        (self.root / '.gitignore').write_text('build/\n')
        for cmd in (['add', '.gitignore'], ['commit', '-qm', 'ignore']):
            subprocess.run(['git', '-C', str(self.root), *cmd], check=True, capture_output=True)
        (self.root / '.gitignore').write_text('build/\nprivate-notes/\n')
        lines = []
        rc = wizard.run(self.root, out=lines.append, answers=ANSWERS, env={})
        self.assertEqual(rc, 1)
        self.assertTrue(any('.gitignore' in x and 'not saved to git' in x for x in lines), lines)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertEqual((self.root / '.gitignore').read_text(), 'build/\nprivate-notes/\n')  # not touched

    def test_a_key_typed_into_a_command_is_refused_before_it_reaches_the_settings_pull_request(self):
        # the kit's own scan catches the same key, and set-up used to publish it without looking
        key = 'gh' + 'p_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        lines = []
        rc = wizard.run(
            self.root, out=lines.append, answers=dict(ANSWERS, test_cmd='API_KEY=%s npm test' % key), env={}
        )
        self.assertEqual(rc, 1)
        self.assertTrue(any('looks like a secret' in x for x in lines), lines)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())  # nothing kept, nothing published

    def test_tokens_are_named_never_shown(self):
        lines = []
        env = {'FACTORY_BUILDER_TOKEN': 'secret-value'}
        wizard.run(self.root, out=lines.append, answers=ANSWERS, env=env)
        text = '\n'.join(lines)
        self.assertNotIn('secret-value', text)
        self.assertNotIn('NOT SET', text)  # a missing token is for whoever administers GitHub, not the owner's screen
        self.assertIn('FACTORY_REVIEWER_TOKEN', text.split('For whoever administers GitHub for you')[1])

    def test_cli_setup_with_an_answers_file(self):
        sh('git', 'rm', '-q', 'app.py', cwd=self.root)  # an empty repository: a new project, which gets a starter
        sh('git', 'commit', '-q', '-m', 'empty', cwd=self.root)
        answers = self.root / 'answers.json'
        answers.write_text(
            json.dumps(without_typed(dict(ANSWERS, test_cmd='-', project='new', **ONE_TOOL)))
        )  # the starter's own test is proved for real
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['FACTORY_ROOT'] = str(self.root)
        proc = at_a_terminal(
            [sys.executable, str(FACTORY), 'setup', '--answers', str(answers)],
            TYPED_ONE_TOOL,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        out, err = proc.communicate(timeout=120)
        r = types.SimpleNamespace(returncode=proc.returncode, stdout=out, stderr=err)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.written()['accounts']['builder'], 'acme-builder')
        answers.write_text('[1]')
        r = subprocess.run(
            [sys.executable, str(FACTORY), 'setup', '--answers', str(answers)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(r.returncode, 0)

    def test_the_command_stopped_by_ctrl_c_terminate_or_hang_up_leaves_nothing_and_says_so_in_words(self):
        # a stopped planning tool or a closed terminal sends a signal, not an exception; the owner reads no trace
        import signal
        import time

        answers = Path(self.tmp) / 'answers.json'  # outside the project: the tree must end as it began
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['FACTORY_ROOT'] = str(self.root)
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            answers.write_text(  # set-up deletes the file when it ends, a stopped run too: written again for each
                json.dumps(without_typed(dict(ANSWERS, test_cmd='sleep 30', doctor='n', project='new', **ONE_TOOL)))
            )
            proc = at_a_terminal(
                [sys.executable, str(FACTORY), 'setup', '--answers', str(answers)],
                TYPED_ONE_TOOL,
                env=env,
                cwd=self.root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            end = time.monotonic() + 30
            while not (self.root / '.factory' / 'config.json').exists() and time.monotonic() < end:
                time.sleep(0.1)
            time.sleep(0.5)  # the proof of the tests is under way, with the settings already written
            proc.send_signal(sig)
            out, err = proc.communicate(timeout=60)
            self.assertNotEqual(proc.returncode, 0, sig)
            self.assertIn('stopped part way', out, (sig, out, err))
            self.assertNotIn('Traceback', err, sig)
            status = sh('git', 'status', '--porcelain', '-uall', cwd=self.root)
            self.assertEqual(status.strip(), '', (sig, status))

    def test_job_mode_refuses_machine_logins_instead_of_overriding(self):
        path = self.root / '.factory' / 'config.json'
        path.parent.mkdir(parents=True)
        signed = trusted(self.root, {'merge_mode': 'job'})
        path.write_text(json.dumps(signed))
        with self.assertRaisesRegex(FactoryError, 'answer config'):
            wizard.run(self.root, out=quiet, answers=dict(ANSWERS, logins_in='machine'), env={})
        self.assertEqual(json.loads(path.read_text()), signed)

    def test_a_dash_clears_an_optional_answer(self):
        path = self.root / '.factory' / 'config.json'
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                trusted(
                    self.root,
                    {
                        'accounts': {'reviewer2': 'acme-second'},
                        'owners': ['acme-owner'],
                        'test_cmd': 'make test',
                    },
                )
            )
        )
        replies = iter(
            ['acme/widgets', '', '', 'acme-lander', 'acme-builder', 'acme-reviewer', '', 'acme-runner', 'acme-owner']
            + ['', 'no', 'no', '', '', '', '', '', 'y', 'y']
        )
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):  # doctor has its own tests
            wizard.run(self.root, ask=lambda _: next(replies), out=quiet, env={})
        self.assertEqual(self.written()['accounts']['reviewer2'], 'acme-second')  # not asked: kept as it was
        answers = dict(ANSWERS, reviewer2='-', test_cmd='-', project='existing')
        wizard.run(self.root, out=quiet, answers=answers, env={})
        cfg = self.written()
        self.assertEqual((cfg['accounts']['reviewer2'], cfg['owners'], cfg['test_cmd']), ('', ['acme-owner'], ''))


NINE = dict(
    ANSWERS,
    project='existing',
    checks_on='cloud',
    approval_public_key=KEY,
    approve_url=URL,
    approval_sync='true {store}',
    merger='acme-lander',
    services='aws|hosting|production|AWS_PROD_KEY; db|database|staging|DB_STAGING_URL|psql -c 1',
    staging_cmd='./deploy staging',
    verify_cmd='./verify',
    production_cmd='./deploy prod',
    risk_extra='src/pay/**=spend',
    attempts='4',
    review_rounds='2',
    wave_size='4',
    lessons_lines='80',
)
# a project whose settings run a release is not in practice mode once main holds them: these tests use none
NO_RELEASE = dict(NINE, staging_cmd='', verify_cmd='', production_cmd='')


@slow
class NineQuestions(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.lines = []

    def run_(self, answers=NINE):
        self.lines.clear()
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))  # the page issue the stand-in publish names
        builder.create_branch('main', 'x')
        return wizard.run(
            self.root,
            out=self.lines.append,
            answers=answers,
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )

    def written(self):
        return json.loads((self.root / '.factory' / 'config.json').read_text())

    def test_set_up_that_fails_or_is_stopped_at_each_step_leaves_the_project_as_it_was(self):
        # every exit after the first write puts it back (the kit's error, GitHub's, a full disk, Ctrl-C)
        from adoption import adopt
        from onboarding import publish as publishing

        from sfk.common import FactoryError

        def stops(*_, **__):
            raise KeyboardInterrupt

        def github(*_, **__):
            raise FactoryError('GitHub is not answering')

        def disk(*_, **__):
            raise OSError('No space left on device')

        steps = [
            ('the proof of the tests', {'prove': stops}, None),
            ('the label check', {}, (adopt, 'safe_label', github)),
            ('the pull request', {}, (publishing, 'publish', github)),
            ('the pull request, stopped', {}, (publishing, 'publish', stops)),
            ('the doctor', {}, (wizard.setup, 'doctor', disk)),
            ('the formatter', {}, (wizard, 'formatted', disk)),
        ]
        for name, extra, patch in steps:
            self.setUp()
            runner, builder = FakeGitHub(), FakeGitHub()
            runner.add_issue(7, 'page', labels=('factory-page',))
            builder.create_branch('main', 'x')
            kw = dict(prove=lambda *a: [], gh=(runner, builder), env={}, out=self.lines.append)
            kw.update(extra)
            before = sh('git', 'status', '--porcelain', '-uall', cwd=self.root)
            ctx = mock.patch.object(*patch[:2], patch[2]) if patch else mock.MagicMock()
            with ctx:
                try:
                    rc = wizard.run(self.root, answers=dict(NINE, publish='y', doctor='y', format_cmd='true'), **kw)
                except (FactoryError, KeyboardInterrupt, OSError):
                    rc = 'raised'  # the command shows it in words; what matters here is that the tree is as it was
            self.assertNotEqual(rc, 0, name)
            self.assertEqual(sh('git', 'status', '--porcelain', '-uall', cwd=self.root), before, name)
            self.assertTrue(any('Nothing in your project was kept' in x for x in self.lines), (name, self.lines))

    def test_each_of_the_nine_answers_is_in_the_written_config(self):
        self.assertEqual(self.run_(), 0)
        cfg = self.written()
        self.assertEqual((cfg['project'], cfg['adoption']), ('existing', 'observe'))
        self.assertEqual(cfg['accounts']['builder'], 'acme-builder')  # 2
        self.assertEqual(cfg['models']['secondary']['family'], 'claude')  # 3
        self.assertEqual(cfg['parallel'], 3)  # 4
        self.assertEqual(cfg['checks_on'], 'machine')  # 5: asked as cloud, stored as the setting's value
        self.assertEqual(
            cfg['services'][0],
            {'name': 'aws', 'for': 'hosting', 'environment': 'production', 'secret': 'AWS_PROD_KEY'},
        )  # 6
        self.assertEqual(cfg['services'][1]['check'], 'psql -c 1')
        self.assertEqual(
            (cfg['staging_cmd'], cfg['verify_cmd'], cfg['production_cmd']),
            ('./deploy staging', './verify', './deploy prod'),
        )  # 7
        self.assertEqual(cfg['risk_paths']['src/pay/**'], 'spend')  # 8
        self.assertIn('**/billing/**', cfg['risk_paths'])  # the seed list
        self.assertEqual(
            (cfg['max_failures'], cfg['max_review_rounds'], cfg['wave_size'], cfg['lessons_max_lines']), (4, 2, 4, 80)
        )  # 9

    def test_a_new_project_is_enforced_from_the_start(self):
        self.run_(dict(NINE, project='new'))
        self.assertNotIn('adoption', self.written())

    def test_one_account_for_both_roles_or_no_reviewer_is_refused(self):
        with self.assertRaises(FactoryError):
            self.run_(dict(NINE, reviewer=NINE['builder']))
        with self.assertRaises(FactoryError):
            self.run_(dict(NINE, reviewer=''))
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_a_secret_value_in_place_of_its_name_is_refused(self):
        for bad in ('sk-live 1234', 'x' * 80, 'a b'):
            with self.assertRaises(FactoryError):
                self.run_(dict(NINE, services='aws|hosting|production|%s' % bad))

    def test_a_service_for_an_unknown_environment_is_refused(self):
        with self.assertRaises(FactoryError):
            self.run_(dict(NINE, services='aws|hosting|testing|AWS_KEY'))

    def test_a_second_run_with_the_same_answers_changes_nothing(self):
        from repo_helpers import commit_all, git_

        self.run_(NO_RELEASE)
        commit_all(self.root, 'the settings landed')  # nothing to change only once main has them
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        files = {
            p: (p.read_text(), p.stat().st_mtime_ns)
            for p in self.root.rglob('*')
            if p.is_file() and '.git' not in p.parts
        }
        self.assertEqual(self.run_(NO_RELEASE), 0)
        again = {
            p: (p.read_text(), p.stat().st_mtime_ns)
            for p in self.root.rglob('*')
            if p.is_file() and '.git' not in p.parts
        }
        self.assertEqual(again, files)
        self.assertIn('nothing to change', '\n'.join(self.lines))

    def test_a_second_run_with_one_changed_answer_shows_only_that_change(self):
        from repo_helpers import commit_all, git_

        self.run_(NO_RELEASE)
        commit_all(self.root, 'the settings landed')  # the file counts as the kit's own once main holds it
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.run_(dict(NO_RELEASE, attempts='5'))
        shown = '\n'.join(self.lines)
        self.assertIn('"max_failures": 5', shown)
        self.assertIn('"max_failures": 4', shown)
        self.assertNotIn(
            'acme/widgets', shown.split('\n', 1)[1]
        )  # unchanged lines are not repeated (the first line says the repository)
        self.assertEqual(self.written()['max_failures'], 5)

    def test_where_checks_run_is_stored_as_runner_or_machine_and_shown_back_as_computer_or_cloud(self):
        self.run_(dict(NINE, checks_on='computer'))
        self.assertEqual(self.written()['checks_on'], 'runner')
        self.run_(dict(NINE, checks_on='machine', project='new'))
        self.assertEqual(self.written()['checks_on'], 'machine')
        # the same key and values the runner and the machine pass read (one setting, never two)
        from sfk import common, mergejob

        self.assertEqual(common.DEFAULTS['checks_on'], 'runner')
        self.assertIn('checks_on', mergejob.RULE_KEYS)
        self.assertEqual(common.rule_problems(dict(common.DEFAULTS, checks_on='machine')), [])
        self.assertIn('your cloud machine', (self.root / 'README.md').read_text())
        with self.assertRaises(FactoryError):
            self.run_(dict(NINE, checks_on='somewhere'))

    def test_a_pasted_secret_value_in_place_of_its_name_is_refused(self):
        for value in (
            'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8',
            'AKIA' + 'IOSFODNN7EXAMPLE',
            'xo' + 'xb-1234567890-' + 'abcdefghij',
        ):
            with self.assertRaises(FactoryError) as e:
                self.run_(dict(NINE, services='db|data|staging|%s' % value))
            self.assertIn('NAME', str(e.exception))
            self.assertNotIn(value, str(e.exception))

    def test_the_plan_templates_and_an_empty_lessons_file_are_written_and_never_overwritten(self):
        mine = self.root / 'docs' / 'plan' / 'requirement.md'  # (a file where the master document goes stops set-up)
        mine.parent.mkdir(parents=True)
        mine.write_text('my own requirement\n')
        self.run_()
        self.assertEqual(mine.read_text(), 'my own requirement\n')
        self.assertTrue((self.root / 'docs' / 'program' / 'PRD.md').is_file())
        self.assertTrue((self.root / 'docs' / 'plan' / 'wave-1.json').is_file())
        lessons = (self.root / '.factory' / 'lessons.md').read_text()
        self.assertIn('## Build', lessons)
        self.assertEqual(len([x for x in lessons.splitlines() if x]), 4)

    def test_set_up_ignores_the_installed_skills_and_the_runners_files_and_keeps_the_owners_own_lines(self):
        (self.root / '.gitignore').write_text('build/')  # the owner's own line, with no newline at the end
        sh('git', '-C', str(self.root), 'add', '.gitignore')
        sh('git', '-C', str(self.root), 'commit', '-qm', 'ignore')
        self.run_(dict(NINE, project='new'))
        text = (self.root / '.gitignore').read_text()
        self.assertTrue(text.startswith('build/\n.factory/work/'), text)
        skill = self.root / '.claude' / 'skills' / 'factory-flow-plan' / 'SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text('x\n')
        (self.root / '.factory' / 'slots').mkdir(parents=True)
        (self.root / '.factory' / 'slots' / 'capacity.json').write_text('{}')
        sh('git', '-C', str(self.root), 'add', '-A')
        staged = sh('git', '-C', str(self.root), 'diff', '--cached', '--name-only')
        self.assertNotIn('.claude/skills', staged)
        self.assertNotIn('.factory/slots', staged)
        self.run_(dict(NINE, project='new'))  # a second run adds nothing twice
        self.assertEqual((self.root / '.gitignore').read_text(), text)

    def test_the_owner_section_of_the_readme_is_between_markers_and_the_rest_is_untouched(self):
        readme = self.root / 'README.md'
        readme.write_text('# My product\nwords before\n')
        sh('git', '-C', str(self.root), 'add', 'README.md')
        sh('git', '-C', str(self.root), 'commit', '-qm', 'readme')
        new = dict(NINE, project='new')  # an existing project's own README is left alone (test_install_safe.py)
        self.run_(new)
        text = readme.read_text()
        self.assertTrue(text.startswith('# My product\nwords before\n'))
        self.assertIn(wizard.OWNER_BEGIN, text)
        self.assertIn('acme-owner', text)
        readme.write_text(text + 'words after\n')
        sh(
            'git', '-C', str(self.root), 'commit', '-qam', 'merged'
        )  # the first pull request landed, and an edit after it
        self.run_(dict(new, owners='acme-owner,second-owner'))
        again = readme.read_text()
        self.assertTrue(again.startswith('# My product\nwords before\n'))
        self.assertTrue(again.endswith('words after\n'))
        self.assertIn('second-owner', again)
        self.assertEqual(again.count(wizard.OWNER_BEGIN), 1)

    def test_no_secret_is_asked_for_and_the_set_up_says_where_it_goes(self):
        self.run_()
        shown = '\n'.join(self.lines)
        self.assertIn('AWS_PROD_KEY', shown)
        self.assertIn('Never here', shown)


if __name__ == '__main__':
    unittest.main()
