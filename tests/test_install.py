"""factory install: the flow skills and a short map in each model tool, without touching what is not ours."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import plan
from sfk.common import FactoryError

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted(p.stem for p in (ROOT / 'skills' / 'flow').glob('*.md'))


class Install(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)  # install acts in a project's own folder
        self.home = Path(tempfile.mkdtemp())
        self.lines = []
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def go(self, tool='claude-code', cfg=None, **kw):
        return install.install(self.root, cfg or {}, tool, out=self.lines.append, **kw)

    def snapshot(self):
        return {
            str(p.relative_to(self.root)): (p.read_text(), p.stat().st_mtime_ns)
            for p in self.root.rglob('*')
            if p.is_file()
        }

    def skill_files(self):
        return sorted((self.root / '.claude' / 'skills').glob('*/SKILL.md'))

    def test_every_flow_skill_is_written_in_the_form_the_tool_reads_with_the_kit_version(self):
        self.go()
        files = self.skill_files()
        self.assertEqual(len(files), len(SKILLS))
        text = files[0].read_text()
        self.assertTrue(text.startswith('---\nname: factory-'))
        self.assertIn('factory-kit %s' % install.__version__, text)

    def test_the_map_is_between_markers_and_at_most_one_hundred_lines(self):
        self.go()
        text = (self.root / 'CLAUDE.md').read_text()
        self.assertIn(plan.MAP_BEGIN, text)
        self.assertIn(install.END, text)
        block = text.split(plan.MAP_BEGIN)[1].split(install.END)[0]
        self.assertLessEqual(len(block.strip().splitlines()), 100)
        self.assertIn('factory-flow-setup', block)

    def test_a_map_of_very_many_skills_is_still_at_most_one_hundred_lines(self):
        kit = Path(tempfile.mkdtemp())
        (kit / 'skills' / 'flow').mkdir(parents=True)
        for i in range(300):
            (kit / 'skills' / 'flow' / ('s%03d.md' % i)).write_text('---\nname: s%d\ndescription: d\n---\nbody\n' % i)
        install.install(self.root, {}, 'claude-code', kit=kit, out=self.lines.append)
        block = (self.root / 'CLAUDE.md').read_text().split(plan.MAP_BEGIN)[1].split(install.END)[0]
        self.assertLessEqual(len(block.strip().splitlines()), 100)

    def test_installing_twice_changes_nothing(self):
        self.go()
        before = self.snapshot()
        self.go()
        self.assertEqual(self.snapshot(), before)  # bytes and modification times

    def test_a_skill_edited_by_hand_is_reported_not_overwritten_unless_asked(self):
        self.go()
        path = self.skill_files()[0]
        path.write_text(path.read_text().replace('# ', '# my own words ', 1))
        edited = path.read_text()
        self.lines.clear()
        self.go()
        self.assertEqual(path.read_text(), edited)
        self.assertTrue(any('edited by hand' in x and path.parent.name in x for x in self.lines), self.lines)
        self.go(force=True)
        self.assertNotEqual(path.read_text(), edited)
        self.assertEqual(install.states(self.root, {}, 'claude-code')[path.parent.name], 'current')

    def test_a_note_appended_after_the_footer_is_an_edit_and_force_replaces_it(self):
        # it used to be called "not written by the kit" and could never be replaced
        self.go()
        path = self.skill_files()[0]
        path.write_text(path.read_text() + '\nMy own note at the end.\n')
        edited = path.read_text()
        self.lines.clear()
        self.go()
        self.assertEqual(path.read_text(), edited)
        self.assertTrue(any('edited by hand' in x and path.parent.name in x for x in self.lines), self.lines)
        self.assertFalse(any('not written by the kit' in x for x in self.lines), self.lines)
        self.go(force=True)
        self.assertNotEqual(path.read_text(), edited)
        self.assertEqual(install.states(self.root, {}, 'claude-code')[path.parent.name], 'current')

    def test_a_formatter_written_as_a_list_runs_on_every_file_install_writes(self):
        from test_release import script

        log = Path(tempfile.mkdtemp()) / 'log'
        for cmd in ([script('echo "$# $1" >> "%s"' % log)], [script('echo "$# $1" >> "%s"' % log), '{files}']):
            log.write_text('')
            self.lines.clear()
            self.root = Path(tempfile.mkdtemp())
            subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
            self.go(cfg={'format_cmd': cmd})
            self.assertFalse(any('did not handle' in x for x in self.lines), self.lines)
            self.assertGreaterEqual(len(log.read_text().splitlines()), len(SKILLS))
            self.assertTrue(all(ln.startswith('1 ') for ln in log.read_text().splitlines()), log.read_text())

    def test_a_file_the_kit_did_not_write_is_never_overwritten_or_deleted(self):
        own = self.root / '.claude' / 'skills' / 'mine'
        own.mkdir(parents=True)
        (own / 'SKILL.md').write_text('mine')
        clash = self.root / '.claude' / 'skills' / 'factory-flow-setup'
        clash.mkdir()
        (clash / 'SKILL.md').write_text('someone else wrote this')
        self.go()
        self.go(force=True)  # --force replaces a skill the kit wrote and a person edited, never someone else's file
        self.assertEqual((own / 'SKILL.md').read_text(), 'mine')
        self.assertEqual((clash / 'SKILL.md').read_text(), 'someone else wrote this')
        self.assertTrue(any('not written by the kit' in x for x in self.lines), self.lines)

    def test_an_older_untouched_skill_is_brought_up_to_date(self):
        self.go()
        path = self.skill_files()[0]
        old = path.read_text()
        path.write_text(old.replace('factory-kit %s' % install.__version__, 'factory-kit 0.0.1'))
        self.assertEqual(install.states(self.root, {}, 'claude-code')[path.parent.name], 'older')
        self.go()
        self.assertEqual(path.read_text(), old)

    def test_an_instruction_file_with_its_own_text_keeps_it_before_and_after(self):
        f = self.root / 'CLAUDE.md'
        f.write_text('# Mine\nrule one\n')
        (
            self.root / '.factory'
        ).mkdir()  # set-up recorded this as a new project: without settings the file is left alone
        (self.root / '.factory' / 'config.json').write_text('{"project": "new"}')
        self.go()
        self.assertTrue(f.read_text().startswith('# Mine\nrule one\n'))
        f.write_text(f.read_text() + '\nafter the block\n')
        self.go()
        self.go(force=True)
        text = f.read_text()
        self.assertTrue(text.startswith('# Mine\nrule one\n'))
        self.assertTrue(text.endswith('after the block\n'))
        self.assertEqual(text.count(plan.MAP_BEGIN), 1)

    def test_a_broken_marker_pair_is_refused_and_nothing_is_written(self):
        f = self.root / 'CLAUDE.md'
        f.write_text('x\n' + plan.MAP_BEGIN + '\nno end\n')
        with self.assertRaises(FactoryError):
            self.go()
        self.assertEqual(f.read_text(), 'x\n' + plan.MAP_BEGIN + '\nno end\n')
        self.assertFalse((self.root / '.claude').exists())

    def test_the_second_tool_defaults_to_its_user_level_folder_and_honours_its_home_variable(self):
        self.go('codex')
        self.assertTrue((self.home / '.codex' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())
        self.assertIn(plan.MAP_BEGIN, (self.root / 'AGENTS.md').read_text())
        elsewhere = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {'CODEX_HOME': str(elsewhere)}):
            self.go('codex')
        self.assertTrue((elsewhere / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_a_project_level_folder_is_an_override_and_beats_the_home_variable(self):
        cfg = {'install_targets': {'codex': {'skills_dir': '.codex/skills', 'instructions': 'AGENTS.md'}}}
        with mock.patch.dict(os.environ, {'CODEX_HOME': str(Path(tempfile.mkdtemp()))}):
            self.go('codex', cfg)
        self.assertTrue((self.root / '.codex' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())

    def test_a_skill_without_a_name_or_a_description_is_refused_and_nothing_is_written(self):
        for front in ('name: s1', 'description: d'):
            kit = Path(tempfile.mkdtemp())
            (kit / 'skills' / 'flow').mkdir(parents=True)
            (kit / 'skills' / 'flow' / 'ok.md').write_text('---\nname: ok\ndescription: fine\n---\nbody\n')
            (kit / 'skills' / 'flow' / 'bad.md').write_text('---\n%s\n---\nbody\n' % front)
            with self.assertRaises(FactoryError):
                install.install(self.root, {}, 'claude-code', kit=kit, out=self.lines.append)
            self.assertFalse((self.root / '.claude').exists())

    def test_a_config_override_of_the_table(self):
        cfg = {'install_targets': {'codex': {'skills_dir': 'tool/skills', 'instructions': 'RULES.md'}}}
        self.go('codex', cfg)
        self.assertTrue((self.root / 'tool' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())
        self.assertIn(plan.MAP_BEGIN, (self.root / 'RULES.md').read_text())

    def test_an_unknown_tool_is_refused(self):
        with self.assertRaises(FactoryError):
            self.go('notepad')

    def test_a_skills_dir_that_leaves_the_project_is_refused_unless_it_is_in_the_home_folder(self):
        with self.assertRaises(FactoryError):
            self.go(
                cfg={'install_targets': {'claude-code': {'skills_dir': '../elsewhere', 'instructions': 'CLAUDE.md'}}}
            )


class Doctor(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        mock.patch.dict(os.environ, {'HOME': tempfile.mkdtemp()}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def test_a_tool_never_installed_is_only_information(self):
        lines = []
        bad = install.doctor(self.root, {}, lines.append)
        self.assertEqual(bad, 0)
        self.assertTrue(any('not installed' in x for x in lines), lines)

    def test_a_missing_skill_is_reported_by_name(self):
        install.install(self.root, {}, 'claude-code', out=lambda x: None)
        (self.root / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').unlink()
        lines = []
        bad = install.doctor(self.root, {}, lines.append)
        self.assertEqual(bad, 1)
        self.assertTrue(any('PROBLEM' in x and 'factory-flow-setup' in x and 'missing' in x for x in lines), lines)

    def test_a_complete_install_is_reported_as_in_place_at_the_kit_version(self):
        install.install(self.root, {}, 'claude-code', out=lambda x: None)
        lines = []
        self.assertEqual(install.doctor(self.root, {}, lines.append), 0)
        self.assertTrue(any('claude-code' in x and install.__version__ in x and 'in place' in x for x in lines), lines)


class Command(unittest.TestCase):
    def test_the_command_installs_into_the_project(self):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{}')
        r = subprocess.run(
            ['python3', str(ROOT / 'scripts' / 'factory.py'), 'install', '--tool', 'claude-code'],
            cwd=root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((root / '.claude' / 'skills' / 'factory-flow-setup' / 'SKILL.md').is_file())


if __name__ == '__main__':
    unittest.main()
