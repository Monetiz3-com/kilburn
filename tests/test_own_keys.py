"""A project may keep keys of its own in the settings file: set-up finds and names them, and doctor and install go on.
A key that looks like a typing mistake of a setting the kit knows is still refused."""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin
from sfk import common

FACTORY = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'


class AProjectsOwnKeys(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        (self.root / '.factory').mkdir()
        self.settings = self.root / '.factory' / 'config.json'

    def factory(self, *argv):
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env.update(FACTORY_ROOT=str(self.root), HOME=str(self.tmp))
        return subprocess.run(
            [sys.executable, str(FACTORY), *argv], env=env, capture_output=True, text=True, check=False
        )

    def set_up(self, existing):
        self.settings.write_text(json.dumps(existing))
        lines = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, project='existing'), env={})
        return '\n'.join(lines)

    def test_set_up_names_the_keys_keeps_them_and_doctor_and_install_go_on(self):
        said = self.set_up({'repo': 'acme/widgets', 'deploy_script': 'bin/deploy.sh', 'team_channel': 'ops'})
        self.assertIn('Your project keeps these settings of its own (deploy_script, team_channel)', said)
        written = json.loads(self.settings.read_text())
        self.assertEqual(written['own_keys'], ['deploy_script', 'team_channel'])
        self.assertEqual((written['deploy_script'], written['team_channel']), ('bin/deploy.sh', 'ops'))
        for argv in (('doctor',), ('install', '--tool', 'claude-code')):
            r = self.factory(*argv)
            self.assertNotIn('not a setting the kit knows', r.stdout + r.stderr, argv)

    def test_without_the_names_recorded_the_key_is_still_refused_by_install(self):
        self.settings.write_text(json.dumps({'repo': 'acme/widgets', 'deploy_script': 'x'}))
        r = self.factory('install', '--tool', 'claude-code')
        self.assertIn('deploy_script is not a setting the kit knows', r.stdout + r.stderr)

    def test_a_key_that_was_there_before_is_the_projects_own_even_when_it_looks_like_a_setting_and_is_said(self):
        said = self.set_up({'repo': 'acme/widgets', 'region': 'eu', 'wave_sizes': 3})
        self.assertIn(
            "region looks like the factory's setting repo; the factory does not read it. If you meant the factory's "
            'setting, change it and run set-up again.',
            said,
        )
        self.assertIn("wave_sizes looks like the factory's setting wave_size", said)
        self.assertEqual(json.loads(self.settings.read_text())['own_keys'], ['region', 'wave_sizes'])
        r = self.factory('doctor')
        self.assertNotIn('is not a setting the kit knows', r.stdout + r.stderr)

    def test_a_key_that_appears_later_is_still_refused_as_a_likely_typing_mistake(self):
        self.set_up({'repo': 'acme/widgets', 'deploy_script': 'x'})
        written = json.loads(self.settings.read_text())
        written['wave_sizes'] = 3  # typed after set-up: not in own_keys
        self.settings.write_text(json.dumps(written))
        r = self.factory('doctor')
        self.assertIn('wave_sizes is not a setting the kit knows (did you mean wave_size?)', r.stdout + r.stderr)
        self.assertNotIn('deploy_script is not a setting', r.stdout + r.stderr)  # the project's own key is still kept


class TheIgnoreFileNamesOnlyWhatTheKitWrote(unittest.TestCase):
    def test_a_skills_folder_the_project_owns_is_not_hidden(self):
        tmp, root = repo_with_origin()
        (root / '.claude' / 'skills' / 'mine').mkdir(parents=True)
        (root / '.claude' / 'skills' / 'mine' / 'SKILL.md').write_text('mine\n')
        subprocess.run(['git', 'add', '-A'], cwd=root, check=True, capture_output=True)
        subprocess.run(['git', 'commit', '-q', '-m', 'a skill of its own'], cwd=root, check=True, capture_output=True)
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(root, out=lambda *_: None, answers=dict(ANSWERS, project='existing'), env={})

        def ignored(rel):
            r = subprocess.run(['git', 'check-ignore', '-q', rel], cwd=root, check=False)
            return r.returncode == 0

        self.assertFalse(ignored('.claude/skills/mine/NEW.md'))  # a new file of the project's own skill shows
        self.assertFalse(ignored('.claude/skills/another/SKILL.md'))
        self.assertTrue(ignored('.claude/skills/factory-flow-setup/SKILL.md'))  # what install writes does not


class AProjectsOwnMasterDocument(unittest.TestCase):
    def test_set_up_shows_the_two_lines_and_writes_nothing_without_the_owners_typed_yes(self):
        tmp, root = repo_with_origin()
        (root / 'docs' / 'program').mkdir(parents=True)
        (root / 'docs' / 'program' / 'PRD.md').write_text("# The team's own product document\n")
        before = sorted(str(p.relative_to(root)) for p in root.rglob('*') if '.git' not in p.parts)
        said = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            with self.assertRaises(wizard.FactoryError) as e:
                wizard.run(root, out=said.append, answers=dict(ANSWERS, project='existing'), env={})
        self.assertEqual(str(e.exception), common.CHAT_SAYS)  # no terminal: the yes is the owner's own
        self.assertTrue(any('docs/program/PRD.md' in x for x in said))
        self.assertEqual(sorted(str(p.relative_to(root)) for p in root.rglob('*') if '.git' not in p.parts), before)

    def test_a_refusal_after_the_typed_yes_gives_the_file_back_byte_for_byte_and_the_words_are_true(self):
        import sys

        tmp, root = repo_with_origin()
        (root / 'docs' / 'program').mkdir(parents=True)
        own = root / 'docs' / 'program' / 'PRD.md'
        original = b"\xef\xbb\xbf# The team's own document\r\n\r\nIts own words.\r\n## Later\r\nNone"
        own.write_bytes(original)
        said = []
        with (
            _paths.real_owner_checks(),
            mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: True)),
            mock.patch('builtins.input', lambda prompt='': 'yes'),
            mock.patch.object(wizard, 'config_problems', return_value=['a problem']),  # a later stage refuses
        ):
            wizard.run(root, ask=lambda *a: '', out=said.append, answers=dict(ANSWERS, project='existing'), env={})
        self.assertTrue(any(x.startswith('Added the two lines') for x in said), said)  # it did write, after the yes
        self.assertIn('Nothing in your project was kept', ' '.join(said))
        self.assertEqual(own.read_bytes(), original)  # and the words are true: the file is as it was

    def test_with_the_owners_yes_set_up_adds_the_two_lines_keeps_the_file_and_goes_on_and_the_check_is_content(
        self,
    ):
        tmp, root = repo_with_origin()
        (root / 'docs' / 'program').mkdir(parents=True)
        own = root / 'docs' / 'program' / 'PRD.md'
        original = "# The team's own product document\n\nIts own words.\n"
        own.write_text(original)
        with (
            _paths.real_owner_checks(),
            mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: True)),
            mock.patch('builtins.input', lambda prompt='': 'yes'),
            mock.patch.object(wizard.setup, 'doctor', return_value=0),
        ):
            wizard.run(root, ask=lambda *a: '', out=lambda *_: None, answers=dict(ANSWERS, project='existing'), env={})
        from sfk import plan

        text = own.read_text()
        self.assertTrue(text.startswith(original))  # the project's own words are as they were
        self.assertEqual(text[len(original) :], '%s\n%s\n' % (plan.REQ_BEGIN, plan.REQ_END))
        own.write_text(
            text.replace(plan.REQ_END, '- R-1: a thing a person can do\n' + plan.REQ_END)
            + '\n## Architecture\nParts.\n\n## Outside services\nNone.\n'
        )
        self.assertEqual([x for x in plan.check(root, None) if x.startswith(plan.PRD)], [])  # and needs nothing more
