"""No file the project tracks, or may come to track, holds this computer's path of the kit. Install writes it into one
file under `.factory/`, ignored locally from the moment it is written (before set-up has written a .gitignore); the map
and the skills name that file. Through install on a scratch project and a scratch home, with git's own dry run."""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import uninstall
from onboarding import install

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import leaks


class Pointer(unittest.TestCase):
    def setUp(self):
        self.root, self.home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        (self.root / 'app.py').write_text('print(1)\n')
        env = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        env.start()
        self.addCleanup(env.stop)

    def go(self, cfg=None, tool='claude-code'):
        install.install(self.root, cfg or {}, tool, out=lambda _: None)

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True, check=True).stdout

    def taken(self):
        """The files `git add -A` would take now."""
        return sorted(re.findall(r"add '(.*)'", self.git('add', '-A', '--dry-run')))

    def holds_no_path(self):
        taken = self.taken()
        self.assertIn('app.py', taken)
        for rel in taken:
            text = (self.root / rel).read_text()
            self.assertNotIn(str(install.KIT.resolve()), text, rel)
            self.assertNotIn(str(self.home), text, rel)
        self.assertEqual(leaks.scan_paths([self.root / x for x in taken], str(self.root)), {})  # the kit's own scan
        for rel in ('.factory/kit', '.claude/skills', '.codex/skills'):  # what holds the path is not taken at all
            self.assertFalse([x for x in taken if x.startswith(rel)], taken)
        return taken

    def test_a_new_project_before_set_up_takes_a_map_that_holds_no_path(self):
        self.go()  # no .gitignore: set-up has not run
        self.assertIn('CLAUDE.md', self.holds_no_path())  # the map is the project's, and it holds no path
        self.assertEqual((self.root / '.factory' / 'kit').read_text(), str(install.KIT.resolve()) + '\n')
        self.assertFalse((self.root / '.gitignore').exists())

    def test_an_existing_project_whose_skills_go_to_the_home_folder_also_takes_none(self):
        self.go({'project': 'existing'})
        self.assertNotIn('CLAUDE.md', self.holds_no_path())
        skills = [p.read_text() for p in (self.home / '.claude' / 'skills').glob('*/SKILL.md')]
        self.assertTrue([x for x in skills if install.POINTER in x])  # the skills that name the kit say where it is
        self.assertFalse([x for x in skills if str(install.KIT.resolve()) in x])

    def test_the_second_tool_too_and_a_second_install_adds_nothing(self):
        self.go(tool='codex')
        self.go(tool='codex')
        self.go()
        self.go()
        self.holds_no_path()
        exclude = (self.root / '.git' / 'info' / 'exclude').read_text().splitlines()
        self.assertEqual(len(exclude), len(set(exclude)))

    def test_the_command_line_the_map_gives_runs(self):
        self.go()
        line = re.search(r'`(K=[^`]*COMMAND)`', (self.root / 'CLAUDE.md').read_text()).group(1)
        r = subprocess.run(
            ['sh', '-c', line.replace('COMMAND', '--version')], cwd=str(self.root), capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(install.__version__, r.stdout + r.stderr)

    def test_going_back_lists_the_file(self):
        self.go()
        item = [i for i in uninstall.listing(self.root, {}, self.home) if str(self.root / '.factory' / 'kit') in i.undo]
        self.assertTrue(item and item[0].sure, item)  # among the kit's own working files, which go together

    def test_the_path_is_in_no_file_when_the_pointer_file_is_missing_on_another_clone(self):
        self.go()
        (self.root / '.factory' / 'kit').unlink()
        r = subprocess.run(
            ['sh', '-c', 'python3 "$(cat .factory/kit)"/scripts/factory.py --version'],
            cwd=str(self.root),
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(r.returncode, 0)  # it fails, it does not run something else

    def run_line(self, line, env=None):
        return subprocess.run(
            ['sh', '-c', line.replace('COMMAND', '--version')],
            cwd=str(self.root),
            env=env or os.environ,
            capture_output=True,
            text=True,
        )

    def test_a_missing_or_empty_pointer_file_fails_in_words_and_runs_nothing(self):
        self.go()
        line = re.search(r'`(K=[^`]*COMMAND)`', (self.root / 'CLAUDE.md').read_text()).group(1)
        pointer = self.root / '.factory' / 'kit'
        for state in ('missing', 'empty'):
            pointer.unlink(missing_ok=True)
            pointer.write_text('') if state == 'empty' else None
            r = self.run_line(line)
            said = r.stdout + r.stderr
            self.assertNotEqual(r.returncode, 0, state)
            self.assertIn('run factory install --tool NAME in this folder first', said, state)
            self.assertNotIn("can't open file", said, state)  # nothing was run from the root of the disk
            self.assertNotIn('No such file', said, state)
        pointer.write_text(str(install.KIT.resolve()) + '\n')
        self.assertEqual(self.run_line(line).returncode, 0)

    def test_a_project_that_un_ignores_the_file_is_told_in_one_sentence(self):
        for rules in ('.factory/*\n!.factory/kit\n', '/.factory/kit\n!.factory/kit\n'):
            self.setUp()  # a new project each time: the first install's exclude line stays
            (self.root / '.gitignore').write_text(rules)
            said = []
            install.install(self.root, {}, 'claude-code', out=said.append)
            told = [x for x in said if x.startswith('Git would take .factory/kit')]
            self.assertEqual(len(told), 1, (rules, said))
            self.assertIn('.gitignore', told[0])
            self.assertIn('scan', told[0])
        self.setUp()
        said = []
        install.install(self.root, {}, 'claude-code', out=said.append)
        self.assertEqual([x for x in said if 'Git would take' in x], [])

    def test_the_skills_an_agent_is_given_use_the_variable_the_launch_sets_and_never_the_pointer(self):
        from sfk import agents
        from sfk.common import DEFAULTS, merge

        cfg = merge(DEFAULTS, {})
        seen = ''
        for role in agents.ROLE_SKILLS:
            text = agents.skills(self.root, cfg, role)
            seen += text
            self.assertNotIn('.factory/kit', text, role)  # an agent's work area is a work tree: the file is not there
            self.assertNotIn('$KIT', text, role)
        self.assertIn('python3 $FACTORY_KIT/scripts/factory.py', seen)
        env = agents.safety_env(cfg, 'builder', '/w', '/r', tempfile.mkdtemp(), {})
        self.assertEqual(env['FACTORY_KIT'], str(agents.KIT))
        r = subprocess.run(
            ['sh', '-c', 'python3 $FACTORY_KIT/scripts/factory.py --version'],
            env=dict(os.environ, FACTORY_KIT=env['FACTORY_KIT']),
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
