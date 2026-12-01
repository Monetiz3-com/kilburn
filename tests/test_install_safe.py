"""G4: installing on an existing project breaks nothing of its own. T28 amendment: a user-level skill folder is shared
by every project on the computer, so its stamp names the project and the kit version."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install, wizard
from test_wizard import ANSWERS, quiet

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import FakeGitHub
from helpers import repo_with_origin, sh
from sfk import plan
from sfk.common import FactoryError

RULES = '# Our rules\nAuthoring is closed: do not add files here.\nRun `factory frobnicate` before you push.\n'


class Existing(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)
        self.lines = []
        (self.root / 'CLAUDE.md').write_text(RULES)
        (self.root / 'README.md').write_text('# The project\n')
        self.cfg = {'project': 'existing'}

    def go(self, cfg=None, tool='claude-code', **kw):
        return install.install(self.root, cfg or self.cfg, tool, out=self.lines.append, **kw)

    def open_the_rules(self):
        (self.root / 'docs').mkdir(exist_ok=True)
        (self.root / 'docs' / 'rules-decision.md').write_text('The owner opens the rules to the factory.\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'decision')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        return dict(self.cfg, rules_decision='docs/rules-decision.md')

    def test_without_the_opening_decision_the_instruction_file_is_byte_identical_and_skills_go_to_the_user_folder(self):
        before = (self.root / 'CLAUDE.md').read_bytes()
        self.go()
        self.assertEqual((self.root / 'CLAUDE.md').read_bytes(), before)
        self.assertFalse((self.root / '.claude').exists())
        self.assertTrue((self.home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())
        self.assertIn('left alone', '\n'.join(self.lines))

    def test_with_the_decision_on_main_the_map_and_the_project_folder_are_used(self):
        cfg = self.open_the_rules()
        self.go(cfg)
        self.assertIn(plan.MAP_BEGIN, (self.root / 'CLAUDE.md').read_text())
        self.assertTrue((self.root / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_a_decision_only_in_the_working_tree_does_not_open_the_rules(self):
        (self.root / 'docs').mkdir()
        (self.root / 'docs' / 'rules-decision.md').write_text('mine\n')  # never on main
        before = (self.root / 'CLAUDE.md').read_bytes()
        self.go(dict(self.cfg, rules_decision='docs/rules-decision.md'))
        self.assertEqual((self.root / 'CLAUDE.md').read_bytes(), before)

    def test_an_install_that_turns_a_project_check_red_is_undone_and_reported(self):
        cfg = self.open_the_rules()
        cfg['project_checks'] = ['test ! -d .claude', 'test -f README.md']  # a check that dislikes a skills folder
        before = (self.root / 'CLAUDE.md').read_bytes()
        with self.assertRaises(FactoryError) as e:
            self.go(cfg)
        self.assertIn('test ! -d .claude', str(e.exception))
        self.assertIn('put everything back', str(e.exception))
        self.assertFalse((self.root / '.claude').exists())
        self.assertEqual((self.root / 'CLAUDE.md').read_bytes(), before)

    def test_the_refusal_shows_what_the_check_itself_said(self):
        cfg = self.open_the_rules()
        cfg['project_checks'] = ['test ! -d .claude || { echo "boom: a skills folder is in the way"; exit 1; }']
        with self.assertRaises(FactoryError) as e:
            self.go(cfg)
        self.assertIn('Its last words were: boom: a skills folder is in the way', str(e.exception))

    def test_a_secret_a_check_printed_is_not_shown_in_the_refusal(self):
        cfg = self.open_the_rules()
        secret = 'ghp_' + 'a1B2c3D4e5' * 4
        (self.home / 'said.txt').write_text('token = %s\n' % secret)  # what the check prints, not in its command
        cfg['project_checks'] = ['test ! -d .claude || { cat %s; exit 1; }' % (self.home / 'said.txt')]
        with self.assertRaises(FactoryError) as e:
            self.go(cfg)
        self.assertNotIn(secret, str(e.exception))
        self.assertIn('Its last words were', str(e.exception))

    def test_a_flaky_check_that_passes_again_is_not_blamed_on_the_install(self):
        count = self.home / 'runs'
        # passes before, fails once after, passes again: the second of three runs fails
        flaky = 'n=$(cat %s 2>/dev/null || echo 0); echo $((n+1)) > %s; test $((n+1)) -ne 2' % (count, count)
        self.go(dict(self.cfg, project_checks=[flaky]))
        self.assertEqual(count.read_text().strip(), '3')  # run before, run after, run again
        self.assertTrue((self.home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_a_failure_part_way_undoes_what_was_written(self):
        real = install.Journal.write
        calls = []

        def broken(journal, path, text):
            calls.append(path)
            if len(calls) == 3:
                raise OSError('disk full')
            real(journal, path, text)

        with mock.patch.object(install.Journal, 'write', broken):
            with self.assertRaises(OSError):
                self.go()
        self.assertEqual(
            list((self.home / '.claude' / 'skills').glob('*/SKILL.md')) if (self.home / '.claude').exists() else [], []
        )

    def test_undoing_removes_only_the_folders_the_install_made(self):
        (self.home / '.claude' / 'skills').mkdir(parents=True)  # the user's own, empty
        cfg = dict(self.cfg, project_checks=['test ! -e %s/.claude/skills/factory-flow-setup' % self.home])
        with self.assertRaises(FactoryError):
            self.go(cfg)
        self.assertTrue((self.home / '.claude' / 'skills').is_dir())
        self.assertFalse((self.home / '.claude' / 'skills' / 'factory-flow-setup').exists())

    def test_a_check_that_failed_before_is_not_blamed_on_the_install(self):
        cfg = dict(self.cfg, project_checks=['false'])
        self.go(cfg)  # it failed before and fails after: not the install's doing
        self.assertTrue((self.home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_a_passing_project_check_lets_the_install_stand(self):
        self.go(dict(self.cfg, project_checks=['test -f README.md']))
        self.assertTrue((self.home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_doctor_lists_a_command_the_instruction_file_names_and_the_kit_lacks(self):
        lines = []
        install.doctor(self.root, self.cfg, lines.append)
        text = '\n'.join(lines)
        self.assertIn('factory frobnicate', text)
        self.assertIn('CLAUDE.md', text)

    def test_doctor_lists_skills_left_by_an_older_set(self):
        self.go()
        old = self.home / '.claude' / 'skills' / 'factory-flow-retired'
        old.mkdir()
        body = '---\nname: factory-flow-retired\ndescription: an old skill\n---\nold\n'
        (old / 'SKILL.md').write_text(install.stamped(body, 'acme'))
        lines = []
        install.doctor(self.root, self.cfg, lines.append)
        self.assertTrue(any('factory-flow-retired' in x and 'older set' in x for x in lines), lines)


class NoSettingsYet(unittest.TestCase):
    """An install on a repository with no factory settings yet but an instruction file already there: the original
    failure. It is an existing project, closed."""

    def test_the_command_writes_nothing_into_the_instruction_file_and_says_so(self):
        import sys

        root, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'CLAUDE.md').write_text(RULES)
        before = (root / 'CLAUDE.md').read_bytes()
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['HOME'] = str(home)
        env.pop('CODEX_HOME', None)
        factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        r = subprocess.run(
            [sys.executable, str(factory), 'install', '--tool', 'claude-code', '--before-set-up'],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((root / 'CLAUDE.md').read_bytes(), before)
        self.assertFalse((root / '.claude').exists())
        self.assertTrue((home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())
        self.assertIn('existing project', r.stdout)

    def test_after_set_up_the_reason_does_not_say_there_are_no_settings(self):
        import subprocess
        import sys

        root, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'CLAUDE.md').write_text(RULES)
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{"project": "existing"}')  # set-up has been merged
        env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
        env['HOME'] = str(home)
        env.pop('CODEX_HOME', None)
        factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        r = subprocess.run(
            [sys.executable, str(factory), 'install', '--tool', 'claude-code', '--before-set-up'],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('existing project', r.stdout)
        self.assertNotIn('no factory settings', r.stdout)

    def test_with_settings_that_say_new_the_map_is_added_as_before(self):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'CLAUDE.md').write_text('# Mine\n')
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{"project": "new"}')
        install.install(root, {'project': 'new'}, 'claude-code', out=lambda *_: None)
        self.assertIn(plan.MAP_BEGIN, (root / 'CLAUDE.md').read_text())


class SetUpOnAnExistingProject(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        (self.root / 'CLAUDE.md').write_text(RULES)
        (self.root / 'README.md').write_text('# The project\n')
        self.answers = dict(ANSWERS, project='existing')

    def run_(self, **extra):
        return wizard.run(
            self.root,
            out=quiet,
            answers=dict(self.answers, **extra),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )

    def test_set_up_leaves_every_existing_file_byte_identical_and_writes_only_its_own_new_ones(self):
        before = {n: (self.root / n).read_bytes() for n in ('CLAUDE.md', 'README.md', 'app.py')}
        self.assertEqual(self.run_(), 0)
        for n, b in before.items():
            self.assertEqual((self.root / n).read_bytes(), b, n)
        self.assertTrue((self.root / '.factory' / 'config.json').is_file())

    def other_commit_on_main(self):
        """Someone else's commit on main that does not touch the settings."""
        other = Path(tempfile.mkdtemp()) / 'other'
        sh('git', 'clone', '-q', str(self.tmp / 'origin.git'), str(other))
        (other / 'elsewhere.txt').write_text('x\n')
        sh('git', '-C', str(other), 'add', '-A')
        sh('git', '-C', str(other), '-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'elsewhere')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:main')

    def settings_merged_on_main(self, text):
        """A setting merged on main by someone else, which this copy has not pulled."""
        other = Path(tempfile.mkdtemp()) / 'other'
        sh('git', 'clone', '-q', str(self.tmp / 'origin.git'), str(other))
        (other / '.factory').mkdir(exist_ok=True)
        (other / '.factory' / 'config.json').write_text(text)
        sh('git', '-C', str(other), 'add', '-A')
        sh('git', '-C', str(other), '-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'a setting')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:main')

    def test_a_local_edit_of_the_settings_alone_is_not_a_setting_merged_on_main(self):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text('{"project": "existing"}\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), '-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'settings')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main')
        self.other_commit_on_main()  # main moved on by an unrelated commit: this copy is behind, settings the same
        (self.root / '.factory' / 'config.json').write_text('{"project": "existing", "parallel": 3}\n')  # a local edit
        self.assertEqual(self.run_(), 0)  # nothing was merged on main: set-up goes on

    def test_the_fetch_set_up_makes_is_given_a_short_time(self):
        from onboarding import firstrun

        seen = []

        def stalled(cmd, **kw):
            seen.append((cmd[3:5], kw.get('timeout')))
            return mock.Mock(returncode=124, stdout='')

        self.assertEqual(firstrun.behind_main(self.root, 'main', stalled), '')  # nothing to compare: it goes on
        self.assertEqual(seen[0], (['fetch', '-q'], 20))

    def test_a_copy_behind_main_whose_settings_changed_there_is_not_set_up_over_them(self):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text('{"project": "existing"}\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), '-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m', 'settings')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main')
        self.settings_merged_on_main('{"project": "existing", "parallel": 5}\n')  # merged after this copy was made
        before = (self.root / '.factory' / 'config.json').read_bytes()
        with self.assertRaises(FactoryError) as e:
            self.run_()
        self.assertIn('behind main, and its settings changed there', str(e.exception))
        self.assertIn('git pull', str(e.exception))
        self.assertEqual((self.root / '.factory' / 'config.json').read_bytes(), before)  # nothing was written
        sh('git', '-C', str(self.root), 'pull', '-q', '--ff-only', 'origin', 'main')  # updated: it goes on
        self.assertEqual(self.run_(), 0)

    def test_a_set_up_that_turns_a_project_check_red_is_undone_and_reported(self):
        lines = []
        left = wizard.run(
            self.root,
            out=lines.append,
            answers=dict(self.answers, project_checks='test ! -d .factory'),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        self.assertEqual(left, 1)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertIn('test ! -d .factory', '\n'.join(lines))
        self.assertIn('put everything back', '\n'.join(lines))
        self.assertIn('Its last words were:', '\n'.join(lines))

    def test_the_project_checks_are_kept_in_the_settings(self):
        self.run_(project_checks='test -f README.md; test -f app.py')
        cfg = json.loads((self.root / '.factory' / 'config.json').read_text())
        self.assertEqual(cfg['project_checks'], ['test -f README.md', 'test -f app.py'])


class SharedUserFolder(unittest.TestCase):
    """The user-level folder is shared by every project on the computer."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)
        self.a, self.b = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        for d in (self.a, self.b):
            subprocess.run(['git', 'init', '-q', str(d)], check=True)  # install acts in a project's own folder
        self.cfg_a, self.cfg_b = (
            {'repo': 'acme/alpha', 'project': 'existing'},
            {'repo': 'acme/beta', 'project': 'existing'},
        )
        self.lines = []

    def go(self, root, cfg, **kw):
        return install.install(root, cfg, 'claude-code', out=self.lines.append, **kw)

    def skill(self):
        return self.home / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md'

    def test_the_stamp_names_the_project_and_the_kit_version(self):
        self.go(self.a, self.cfg_a)
        last = self.skill().read_text().rstrip('\n').splitlines()[-1]
        self.assertIn('project:acme/alpha', last)
        self.assertIn(install.__version__, last)

    def test_an_older_stamp_without_a_project_still_reads(self):
        self.go(self.a, self.cfg_a)
        text = self.skill().read_text()
        body = text[: text.rindex('<!-- factory-kit')].rstrip('\n')
        self.skill().write_text(body + '\n<!-- factory-kit 0.0.1 sha256:%s -->\n' % install.digest(body))
        self.go(self.b, self.cfg_b)  # an older set of nobody's: replaced as an older kit's file always was
        self.assertIn('project:acme/beta', self.skill().read_text())

    def test_another_projects_newer_set_is_not_replaced_without_being_asked(self):
        with mock.patch.object(install, '__version__', '9.9.9'):
            self.go(self.a, self.cfg_a)
        before = self.skill().read_text()
        with self.assertRaises(FactoryError) as e:
            self.go(self.b, self.cfg_b)
        self.assertIn('acme/alpha', str(e.exception))
        self.assertIn('take-over', str(e.exception))
        self.assertEqual(self.skill().read_text(), before)
        with mock.patch.object(install, 'owner_asks'):  # the owner's typed yes, at a terminal
            self.go(self.b, self.cfg_b, take_over=True)
        self.assertIn('project:acme/beta', self.skill().read_text())

    def test_another_projects_older_set_is_brought_up_to_date(self):
        with mock.patch.object(install, '__version__', '0.0.1'):
            self.go(self.a, self.cfg_a)
        self.go(self.b, self.cfg_b)
        self.assertIn('project:acme/beta', self.skill().read_text())

    def test_the_same_project_installing_again_changes_nothing(self):
        self.go(self.a, self.cfg_a)
        before = self.skill().read_text()
        self.go(self.a, self.cfg_a)
        self.assertEqual(self.skill().read_text(), before)


if __name__ == '__main__':
    unittest.main()
