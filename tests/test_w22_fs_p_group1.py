"""Set-up's questions about the project's own checks and the repository's shape, through the real wizard: the commands
and the required check names, a person's own or an empty repository, who set the checks up, the services and the
database the tests need, Docker, the allowance from the measured run, and the choice of two accounts."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import gh_shapes
from chatstart import answers as chat
from onboarding import wizard
from projectasks import personal, projectqs
from test_chat_words_in_setup import FILE, Setup

from fake import FakeGitHub
from helpers import sh
from sfk.common import FactoryError


class Gh(FakeGitHub):
    """The stand-in with the reads the questions make: who owns the repository, its branches, what main requires."""

    def __init__(self, **kw):
        super().__init__(login=kw.pop('login', 'olive'))
        self.repo, self.rows, self.reads = 'acme/widgets', {}, []

    def api(self, path, ok404=False, paginate=False):
        self.reads.append(path)
        if path not in self.rows:
            raise FactoryError('HTTP 404')
        return self.rows[path]


def reads(owner='Organization', branches=('main',), required=None):
    gh = Gh()
    gh.rows = {
        'repos/acme/widgets': {'owner': {'type': owner}},
        'repos/acme/widgets/branches?per_page=1': [{'name': b} for b in branches],
        'repos/acme/widgets/collaborators?per_page=100': [],
    }
    gh.prot = {'required_status_checks': {'contexts': list(required)}} if required else None
    return gh


class RunSetUp(Setup):
    proof = staticmethod(lambda *a: [])

    def go(self, says=(), runner=None, **kw):
        runner = runner or reads()
        self.runner = runner
        return self.by_hand(
            list(says) + [('Write it', 'y'), ('Send the', 'n')], gh=(runner, FakeGitHub()), prove=self.proof, **kw
        )

    def project(self, files):
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'files', cwd=self.root)


class Unread(Gh):
    @gh_shapes.read
    def protection(self, branch):
        raise FactoryError('HTTP 502')


class TheProjectsOwnChecks(RunSetUp):
    def test_the_commands_in_the_scripts_are_offered_with_their_sentence_and_kept_as_answered(self):
        self.project({'package.json': json.dumps({'scripts': {'test': 'jest', 'lint': 'eslint .'}})})
        self.go([('Which must stay green', 'npm test')])
        self.assertTrue([q for q in self.asked if 'each run one check' in q and 'npm' in q], self.asked)
        self.assertEqual(self.written()['project_checks'], ['npm test'])

    def test_the_checks_main_already_requires_are_kept_and_said(self):
        self.project({'package.json': json.dumps({'scripts': {'test': 'jest'}})})
        self.go(runner=reads(required=['build-ci']))
        self.assertIn('build-ci', self.said())
        self.assertEqual(self.written()['project_required_checks'], ['build-ci'])

    def test_names_that_could_not_be_read_are_asked_and_what_was_kept_is_never_made_empty(self):
        self.project({'package.json': json.dumps({'scripts': {'test': 'jest'}})})
        self.go(runner=Unread())  # what main requires cannot be read
        self.assertTrue([q for q in self.asked if q.startswith('Which checks of your main branch must stay required')])
        self.assertEqual(self.written()['project_required_checks'], [])  # nothing was kept, and nothing is made up
        self.setUp()
        self.project({'package.json': json.dumps({'scripts': {'test': 'jest'}})})
        cfg = self.root / '.factory' / 'config.json'
        cfg.parent.mkdir(exist_ok=True)
        from helpers import trusted

        cfg.write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets', 'project_required_checks': ['kept']})))
        self.go([('Which checks of your main', '-')], runner=Unread())  # nothing named: what was kept stays
        self.assertEqual(self.written()['project_required_checks'], ['kept'])


class TheRepositorysShape(RunSetUp):
    def test_a_persons_own_repository_is_said_kept_and_closes_with_the_invitation(self):
        self.go(runner=reads(owner='User'))
        self.assertTrue(self.written()['personal_repo'])
        self.assertIn(personal.INVITE, self.said())

    def test_an_organisations_is_not(self):
        self.go(runner=reads(owner='Organization'))
        self.assertFalse(self.written()['personal_repo'])
        self.assertNotIn(personal.INVITE, self.said())

    def test_an_empty_repository_is_offered_a_first_commit_made_only_after_the_yes_to_writing(self):
        runner = reads(branches=())
        with mock.patch.object(personal, 'first_commit') as made:
            self.by_hand([('first commit', 'y'), ('Write it', 'n')], gh=(runner, FakeGitHub()))
            made.assert_not_called()  # the yes to the question is not the yes to writing
            self.setUp()
            self.by_hand([('first commit', 'y'), ('Write it', 'y'), ('Send the', 'n')], gh=(runner, FakeGitHub()))
            made.assert_called_once()
        self.assertTrue([q for q in self.asked if 'May I make its first commit' in q])
        asked_before = []
        with mock.patch.object(personal, 'first_commit', side_effect=lambda *a: asked_before.extend(self.asked)):
            self.setUp()
            self.by_hand([('first commit', 'y'), ('Write it', 'y'), ('Send the', 'n')], gh=(runner, FakeGitHub()))
        self.assertTrue(
            [q for q in asked_before if q.startswith('\nWrite it')], asked_before
        )  # after the yes to writing

    def test_the_first_commit_is_never_taken_from_a_file(self):
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, out=self.lines.append, answers=dict(FILE, first_commit='y'), file=True, env={})
        self.assertIn('"first_commit" must be typed by you', str(e.exception))
        self.assertIn('first_commit', chat.TYPED)


class CodeownersFromLoginsGitHubVouchesFor(RunSetUp):
    def test_a_typed_owner_name_that_is_no_account_is_said_and_left_out_of_the_owners_file(self):
        from copy import deepcopy

        from onboarding import setup

        from fake import CFG

        gh = reads()
        gh.rows['repos/acme/widgets/collaborators?per_page=100'] = [
            {'login': 'real-owner', 'permissions': {'admin': True, 'push': True}, 'role_name': 'admin'}
        ]
        cfg = dict(deepcopy(CFG), owners=['real-owner', 'imaginary'])
        lines = []
        setup.protect(cfg, apply=False, out=lines.append, gh=gh, root=self.root)
        said = '\n'.join(lines)
        self.assertIn('imaginary is not an account I can vouch for', said)
        self.assertNotIn('@imaginary', said)


class TheEnvironmentOfTheTests(RunSetUp):
    COMPOSE = 'services:\n  db:\n    image: postgres\n  web:\n    image: app\n'

    def test_services_a_database_and_docker_are_asked_only_where_the_files_show_them(self):
        self.go()
        self.assertFalse([q for q in self.asked if 'services' in q and 'tests may need' in q])

    def test_a_missing_docker_and_a_database_are_told_to_whoever_administers_github(self):
        self.project({'docker-compose.yml': self.COMPOSE, 'package.json': json.dumps({'scripts': {'test': 'jest'}})})
        with mock.patch('shutil.which', return_value=None):
            self.go(
                [('Which must run', 'db'), ('use a database', 'y'), ('Who set your checks up', 'the platform team')]
            )
        said = self.said()
        self.assertIn('Docker is not installed here', said)
        self.assertIn('Make a database for the tests alone', said)
        self.assertIn('The checks were set up by the platform team', said)

    def test_with_docker_there_the_missing_sentence_is_not_said(self):
        self.project({'docker-compose.yml': self.COMPOSE})
        with mock.patch('shutil.which', return_value='/usr/bin/docker'):
            self.go([('Which must run', 'db')])
        self.assertNotIn('Docker is not installed here', self.said())


class TheAllowanceFromTheMeasuredRun(RunSetUp):
    def test_the_measured_time_is_said_asked_and_written(self):
        def proof(root, cfg, out, took):
            took.append(90)  # the clean run took a minute and a half
            return []

        self.proof = proof
        self.go([('Allow up to', '9')])
        self.assertTrue([q for q in self.asked if q.startswith('Your tests took 2 minutes')], self.asked)
        self.assertEqual(self.written()['test_timeout_minutes'], 9)


class TwoAccountsNotThree(RunSetUp):
    def test_yes_makes_the_merger_and_the_runner_the_reviewer_and_says_what_rests_on_the_keys(self):
        from helpers import trusted

        cfg = self.root / '.factory' / 'config.json'  # a page exists already: the reviewing key is tried there
        cfg.parent.mkdir(exist_ok=True)
        cfg.write_text(json.dumps(trusted(self.root, {'repo': 'acme/widgets', 'page_issue': 7})))
        self.go([('Use two GitHub accounts', 'y')])
        cfg = self.written()
        self.assertEqual(cfg['accounts_pool'], 'two')
        self.assertEqual(cfg['accounts']['merger'], cfg['accounts']['reviewer'])
        self.assertEqual(cfg['accounts']['runner'], cfg['accounts']['reviewer'])
        self.assertIn(projectqs.POOL_SAYS, self.said())
        self.assertNotEqual(cfg['accounts']['builder'], cfg['accounts']['reviewer'])

    def test_the_default_is_three_accounts_and_a_file_cannot_choose_two(self):
        self.go()
        self.assertNotEqual(self.written().get('accounts_pool'), 'two')
        with self.assertRaises(FactoryError) as e:
            wizard.run(self.root, out=self.lines.append, answers=dict(FILE, accounts_pool='y'), file=True, env={})
        self.assertIn('"accounts_pool" must be typed by you', str(e.exception))


if __name__ == '__main__':
    unittest.main()
