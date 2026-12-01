"""Skills are put where the owner can see: install names the skills folders before it writes, names a personal skill of
the same name and does not overwrite it, and never replaces a newer kit's skills without the owner's yes. Through
install, on a scratch home."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk.common import FactoryError


class Seen(unittest.TestCase):
    def setUp(self):
        self.home, self.root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)
        self.cfg, self.lines = {'repo': 'acme/alpha', 'project': 'existing'}, []  # an existing project: the home folder
        self.dir = self.home / '.claude' / 'skills'

    def go(self, **kw):
        return install.install(self.root, self.cfg, 'claude-code', out=self.lines.append, **kw)

    def skill(self, name='factory-flow-setup'):
        return self.dir / name / 'SKILL.md'

    def test_the_folders_are_shown_before_anything_is_written(self):
        seen = []
        real = install.Journal.write
        install.Journal.write = lambda j, p, t: (seen.append(len(self.lines)), real(j, p, t))[1]
        self.addCleanup(setattr, install.Journal, 'write', real)
        self.go()
        shown = [x for x in self.lines if 'Install writes the kit skills into' in x]
        self.assertEqual(len(shown), 1)
        self.assertIn(str(self.dir), shown[0])
        self.assertIn('read by every conversation here', shown[0])
        self.assertTrue(seen and min(seen) > self.lines.index(shown[0]))

    def test_a_personal_skill_of_the_same_name_is_named_and_kept(self):
        mine = 'name: factory-flow-setup\ndescription: my own way of setting up\n---\nmy words\n'
        self.skill().parent.mkdir(parents=True)
        self.skill().write_text('---\n' + mine)
        done = self.go(force=True)  # not even force replaces what the kit did not write
        self.assertEqual(self.skill().read_text(), '---\n' + mine)
        self.assertEqual(done['factory-flow-setup'], 'foreign')
        said = [x for x in self.lines if 'yours wins here' in x]
        self.assertTrue(said and 'factory-flow-setup' in said[0], self.lines)

    def newer_kit(self, project=''):
        """A kit set from a newer version, as an older format of stamp wrote it (no project) or as this one does."""
        with mock.patch.object(install, '__version__', '9.9.9'):
            self.go()
        for p in self.dir.glob('*/SKILL.md'):
            text = p.read_text()
            if not project:
                body = text[: text.rindex('<!-- factory-kit')].rstrip('\n')
                p.write_text(body + '\n<!-- factory-kit 9.9.9 sha256:%s -->\n' % install.digest(body))
        return {p: p.read_text() for p in self.dir.glob('*/SKILL.md')}

    def test_a_newer_kits_skills_are_named_and_kept_without_a_yes_and_replaced_with_it(self):
        for project in ('', 'x'):
            kept = self.newer_kit(project)
            with self.assertRaises(FactoryError) as e:
                self.go()
            self.assertIn('factory-flow-setup', str(e.exception))
            self.assertIn('9.9.9', str(e.exception))
            self.assertIn('if you did not install a newer Kilburn', str(e.exception))
            self.assertEqual({p: p.read_text() for p in kept}, kept)  # nothing was written
            with mock.patch.object(install, 'owner_asks') as asked:  # the owner's typed yes
                self.go(take_over=True)
            asked.assert_called_once()
            self.assertNotIn('9.9.9', self.skill().read_text())
            for p in kept:
                p.unlink()

    def test_a_take_over_is_the_owners_typed_yes_and_never_inside_an_agents_run(self):
        self.newer_kit('x')
        before = {p: p.read_text() for p in self.dir.glob('*/SKILL.md')}
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': '1'}), mock.patch.object(install, 'owner_asks') as asked:
            with self.assertRaises(FactoryError) as e:
                self.go(take_over=True)
        self.assertIn("owner's command", str(e.exception))
        self.assertFalse(asked.called)
        self.assertEqual({p: p.read_text() for p in self.dir.glob('*/SKILL.md')}, before)
        with self.assertRaises(FactoryError):  # no terminal: the real question refuses
            with mock.patch('sys.stdin', None):
                self.go(take_over=True)
        self.assertEqual({p: p.read_text() for p in self.dir.glob('*/SKILL.md')}, before)

    def test_a_planted_stamp_is_worded_as_possibly_wrong_and_its_project_is_cleaned(self):
        self.newer_kit('x')
        path = self.skill('factory-flow-build')
        text = path.read_text().replace('project:acme/alpha', 'project:evil\x1b[2Jname')
        path.write_text(text)
        with self.assertRaises(FactoryError) as e:
            self.go()
        self.assertNotIn('\x1b', str(e.exception))
        self.assertIn('evil', str(e.exception))
        self.assertIn(str(path), str(e.exception))

    def test_a_stamp_that_names_no_project_is_not_worded_as_none(self):
        self.newer_kit()
        with self.assertRaises(FactoryError) as e:
            self.go()
        self.assertNotIn('None', str(e.exception))
        self.assertIn('for a project it does not name', str(e.exception))

    def test_the_kits_own_skills_are_not_called_yours_on_a_second_install(self):
        self.go()
        self.lines.clear()
        self.go()
        self.assertEqual([x for x in self.lines if 'a skill of your own' in x], [], self.lines)

    def test_a_personal_skill_whose_name_differs_only_by_case_is_a_clash(self):
        folder = self.dir / 'Factory-Flow-Setup'
        folder.mkdir(parents=True)
        (folder / 'SKILL.md').write_text('---\nname: Factory-Flow-Setup\ndescription: mine\n---\nmy words\n')
        self.go()
        self.assertTrue([x for x in self.lines if 'a skill of your own named Factory-Flow-Setup' in x], self.lines)

    def doctor(self, tool_folders):
        """`doctor` on a project with the kit installed for both tools, and a skill of the owner's of the kit's name in
        each folder given; the lines it printed and the number of problems."""
        for tool in ('claude-code', 'codex'):
            install.install(self.root, self.cfg, tool, out=lambda _: None)
        name = 'factory-flow-setup'
        for folder in tool_folders:
            (folder / name).mkdir(parents=True, exist_ok=True)
            (folder / name / 'SKILL.md').write_text('---\nname: %s\ndescription: mine\n---\nmy words\n' % name)
        lines = []
        return lines, install.doctor(self.root, self.cfg, lines.append)

    def test_doctor_says_ok_and_no_problem_for_the_kits_own_skills_in_both_tools(self):
        lines, bad = self.doctor([])
        self.assertEqual(bad, 0, lines)
        self.assertEqual([x for x in lines if 'a skill of your own' in x], [])
        self.assertEqual(len([x for x in lines if x.startswith('ok ')]), 2, lines)

    def test_an_owners_skill_of_a_kit_name_is_a_problem_for_the_second_tool_too_and_there_is_no_ok_line(self):
        for folders, tool in (
            ([Path.home() / '.claude' / 'skills'], 'claude-code'),
            ([Path.home() / '.codex' / 'skills'], 'codex'),
        ):
            lines, bad = self.doctor(folders)
            said = [x for x in lines if 'a skill of your own named factory-flow-setup' in x]
            self.assertTrue(said and 'Rename it: mv' in said[0], (tool, lines))
            self.assertGreaterEqual(bad, 1)
            self.assertFalse([x for x in lines if x.startswith('ok ') and tool in x], (tool, lines))


if __name__ == '__main__':
    unittest.main()
