"""Set-up and `init` say which repository they act on, and stop, before a question or a call to GitHub, when the
settings, the owner's answer and the folder's remote do not name one repository."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import firstrun, setup, wizard

from helpers import repo_with_origin, sh
from sfk.common import FactoryError


class Asked(Exception):
    pass


def ask(prompt='', *_):
    raise Asked(prompt)


def project(settings_repo, remote='https://github.com/acme/widgets.git'):
    tmp, root = repo_with_origin()
    sh('git', '-C', str(root), 'remote', 'set-url', 'origin', remote)
    if settings_repo:
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps({'repo': settings_repo}))
    return root


def set_up(root):
    """Run set-up with a person who answers nothing; returns (said, refusal, asked, calls to GitHub)."""
    said, asked, calls = [], [], []

    def person(prompt='', *_):
        asked.append(prompt)
        raise Asked(prompt)

    github = mock.patch.object(firstrun, 'github_problem', side_effect=lambda *a: calls.append(a) or '')
    with github, mock.patch.object(firstrun, 'behind_main', return_value=''):
        try:
            wizard.run(root, ask=person, out=said.append)
        except FactoryError as e:
            return said, str(e), asked, calls
        except Asked:
            pass
    return said, '', asked, calls


class SetUp(unittest.TestCase):
    def test_a_settings_file_naming_another_repository_stops_set_up_before_any_question(self):
        said, why, asked, calls = set_up(project('acme/other'))
        self.assertIn('acme/other', why)
        self.assertIn('acme/widgets', why)
        self.assertIn('git remote set-url origin', why)
        self.assertEqual((asked, calls), ([], []))  # no question, and no call to GitHub

    def test_a_matching_folder_says_the_repository_and_goes_on_to_the_questions(self):
        said, why, asked, calls = set_up(project('Acme/Widgets'))
        self.assertEqual(why, '')
        self.assertTrue(said[0].startswith('settings are at ') and 'repository: Acme/Widgets' in said[0], said[:2])
        self.assertTrue(asked)

    def test_a_folder_with_no_settings_proposes_its_own_remote_and_goes_on(self):
        said, why, asked, calls = set_up(project(''))
        self.assertEqual(why, '')
        self.assertIn('repository: acme/widgets', said[0])

    def test_an_answer_that_names_another_repository_is_said_as_what_the_owner_said(self):
        root, said = project(''), []
        ready = mock.patch('chatstart.precheck.report', return_value=([], 0))  # the computer's own check has its tests
        with ready, self.assertRaises(FactoryError) as caught:  # the answers file route: the question is in the file
            wizard.run(root, answers={'repo': 'acme/elsewhere'}, out=said.append)
        self.assertIn('you said acme/elsewhere', str(caught.exception))
        self.assertIn('this folder is a copy of acme/widgets', str(caught.exception))
        self.assertNotIn('I found', str(caught.exception))

    def test_a_folder_that_has_no_github_address_is_not_a_mismatch(self):
        said, why, asked, calls = set_up(project('acme/widgets', remote='/somewhere/origin.git'))
        self.assertEqual(why, '')


class Init(unittest.TestCase):
    def test_init_stops_on_a_mismatch_before_it_writes(self):
        root = project('acme/other')
        said = []
        with self.assertRaises(FactoryError) as caught:
            setup.init(root, apply=True, out=said.append)
        self.assertIn('acme/other', str(caught.exception))
        self.assertFalse((root / '.github').exists())

    def test_init_says_its_repository_and_writes_on_a_new_project(self):
        root = project('')
        said = []
        setup.init(root, apply=True, out=said.append)
        self.assertIn('repository: acme/widgets', said[0])
        self.assertTrue((root / '.factory' / 'config.json').exists())

    def test_init_refuses_to_write_in_a_project_with_history_and_a_dry_run_only_says(self):
        root = project('')
        for n in (2, 3):
            (root / ('f%d.txt' % n)).write_text('x')
            sh('git', '-C', str(root), 'add', '-A')
            sh('git', '-C', str(root), 'commit', '-q', '-m', 'more %d' % n)
        with self.assertRaises(FactoryError) as caught:
            setup.init(root, apply=True, out=lambda *_: None)
        self.assertIn('setup', str(caught.exception))
        self.assertFalse((root / '.factory' / 'config.json').exists())
        setup.init(root, apply=False, out=lambda *_: None)  # a dry run writes nothing, and may still be asked


if __name__ == '__main__':
    unittest.main()
