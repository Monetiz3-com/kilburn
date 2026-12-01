"""What a new developer meets in the pages, skills and names of the kit, held to the code (fifth landing).
Each test fails when the sentence it holds drifts from what the code does."""

import ast
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from commandline.parser import build_parser
from onboarding import install

ROOT = Path(__file__).resolve().parent.parent


def commands():
    """Every command the program takes: the parser's own table."""
    sub = [a for a in build_parser('x', '0')._actions if a.__class__.__name__ == '_SubParsersAction'][0]
    return set(sub.choices)


class InstalledMapNamesTheRealFolder(unittest.TestCase):
    """The map `install` writes says where the skills are: a folder that is there."""

    def setUp(self):
        self.root, self.home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)  # install acts in a project's own folder
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def named_folder(self, tool, instructions):
        install.install(self.root, {}, tool, out=lambda line: None)
        text = (self.root / instructions).read_text()
        found = re.search(r'installed in `([^`]+)`', text)
        self.assertTrue(found, text)
        return found.group(1)

    def test_the_project_tools_map_names_the_folder_from_the_project(self):
        named = self.named_folder('claude-code', 'CLAUDE.md')
        self.assertEqual(named, '.claude/skills')
        self.assertTrue((self.root / named).is_dir())

    def test_the_other_tools_map_names_the_folder_from_the_home_folder(self):
        named = self.named_folder('codex', 'AGENTS.md')
        self.assertEqual(named, '~/.codex/skills')
        self.assertTrue(Path(named.replace('~', str(self.home))).is_dir())


class EveryCommandNamedIsACommand(unittest.TestCase):
    """The program's own text and the parser name the same commands."""

    def test_the_docstring_of_factory_py_sends_the_reader_to_the_lists_that_cannot_go_stale(self):
        """A list of commands kept by hand in a docstring went stale (seventeen were missing): the docstring points at
        `--help`, which is the parser's own table, and at the commands page."""
        doc = (ROOT / 'scripts' / 'factory.py').read_text().split('"""')[1]
        self.assertIn('--help', doc)
        self.assertIn('docs/COMMANDS.md', doc)
        self.assertNotRegex(doc, r'(?m)^  (?:%s)\b' % '|'.join(sorted(commands())))  # no list of them

    def test_every_factory_command_the_scripts_name_in_their_text_exists(self):
        """`factory halt` was named in a docstring before it was a command."""
        files = subprocess.run(
            ['git', 'ls-files', 'scripts'], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.split()
        named = re.compile(r'`factory (?:\.py )?([a-z][a-z-]*)')
        found, bad = 0, []
        for name in (f for f in files if f.endswith('.py')):
            try:
                tree = ast.parse((ROOT / name).read_text())
            except (SyntaxError, ValueError):
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    for word in named.findall(node.value):
                        found += 1
                        if word not in commands():
                            bad.append('%s: `factory %s`' % (name, word))
        self.assertGreater(found, 100)  # the scan reads what it should
        self.assertEqual(bad, [])


class SkillsNameEveryOwnerCommand(unittest.TestCase):
    """The skills the chat reads tell it to hand the owner the line for each command the guard keeps from agents:
    the list there is held to the guard's own table, so the two cannot drift apart again."""

    def sentence(self, path):
        text = ' '.join(Path(path).read_text().split())
        return re.search(r"Run an owner's command \(([^)]*)\): hand the owner the line", text)

    def test_each_skill_lists_every_command_the_guard_refuses_to_an_agent(self):
        from sfk.hook import OWNER_ONLY, SHOWING

        for path in (
            ROOT / 'skills' / 'flow' / 'setup.md',
            ROOT / 'skills' / 'flow' / 'plan-intake.md',
            ROOT / 'docs' / 'SKILLS.md',
        ):
            found = self.sentence(path)
            self.assertTrue(found, "%s: no list of the owner's commands" % path.name)
            said = found.group(1)
            for name in OWNER_ONLY:
                self.assertRegex(said, r'(?<![\w-])%s(?![\w-])' % re.escape(name), '%s: %s' % (path.name, name))
            for name in SHOWING:
                self.assertIn('`%s`' % name, said, '%s: %s' % (path.name, name))


class WhatTheChatDoesAfterTheMerge(unittest.TestCase):
    """FIRST_HOUR says the chat pulls `main`, sets the branch protection and installs the skills once the owner has
    merged the settings pull request: the set-up skill it reads says so, in that order, with the commands."""

    def test_the_set_up_skill_gives_the_steps_the_first_hour_promises_in_the_same_order(self):
        page = ' '.join((ROOT / 'docs' / 'FIRST_HOUR.md').read_text().split())
        self.assertRegex(page, r'It pulls `main`,\s+sets the branch protection and installs the skills')
        step = [ln for ln in (ROOT / 'skills' / 'flow' / 'setup.md').read_text().split('\n') if ln.startswith('4. ')]
        self.assertEqual(len(step), 1)
        said = ' '.join(step[0].split())
        positions = [
            said.find(w) for w in ('merged', 'pull `main`', '`factory protect --apply`', '`factory install --tool')
        ]
        self.assertNotIn(-1, positions, said)
        self.assertEqual(positions, sorted(positions), said)


class ProtectIsOnThePagesThatSetUp(unittest.TestCase):
    """The step that sets the branch protection (`protect --apply`) is on the pages a new owner follows, after the
    merge of the settings pull request and before the skills."""

    def text(self, name):
        return ' '.join((ROOT / name).read_text().split())

    def test_the_quick_start_has_the_step_between_the_merge_and_the_install(self):
        page = self.text('docs/QUICKSTART.md')
        positions = [
            page.find(w)
            for w in ('Merge the settings pull request', 'factory.py protect --apply', 'factory.py install --tool')
        ]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_the_readme_names_it_in_the_step_of_the_first_hour_that_does_it(self):
        self.assertIn('`factory protect --apply`', self.text('README.md'))


class FactoryIsShortForTheFullFormOnEveryPage(unittest.TestCase):
    """There is no program called `factory`. A reader-facing page that writes `factory COMMAND` gives the full form
    (`python3 .../scripts/factory.py`) or says once, before its first use, that `factory` is short for it."""

    def test_every_page_gives_the_full_form_before_its_first_factory_command(self):
        pages = [ROOT / 'README.md', ROOT / 'SECURITY.md', ROOT / 'THREAT_MODEL.md'] + sorted(
            (ROOT / 'docs').glob('*.md')
        )
        named = re.compile(r'`factory (?:%s)\b' % '|'.join(sorted(commands())))
        full = re.compile(r'python3 (?:\$KIT/|\$\{KIT\}/|\./)?(?:[\w./$-]*/)?scripts/factory\.py')
        checked, bad = 0, []
        for page in pages:
            text = page.read_text()
            first = named.search(text)
            if not first:
                continue
            checked += 1
            said = full.search(text)
            if not said or said.start() > first.start():
                bad.append('%s: line %d' % (page.name, text[: first.start()].count('\n') + 1))
        self.assertGreater(checked, 20)  # the scan reads the pages that write commands
        self.assertEqual(bad, [], 'pages that write `factory COMMAND` before they say what it is')


class FactoryIsNotACommandUntilSaidSo(unittest.TestCase):
    """There is no program called `factory`: a skill or a map that writes `factory doctor` says once what it means."""

    SAID = 'command here is run as `python3 $KIT/scripts/factory.py COMMAND`'

    def test_every_skill_that_writes_a_factory_command_says_what_factory_is(self):
        named = re.compile(r'`factory (?:%s)\b' % '|'.join(sorted(commands())))
        said = []
        for path in sorted((ROOT / 'skills' / 'flow').glob('*.md')):
            text = path.read_text()
            if named.search(text):
                said.append(path.name)
                self.assertIn(self.SAID, text, '%s writes `factory ...` and never says what it is' % path.name)
        self.assertGreater(len(said), 8)  # the scan reads the skills that write commands

    def test_the_map_in_the_instruction_file_says_it_too(self):
        root, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)  # install acts in a project's own folder
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            install.install(root, {}, 'claude-code', out=lambda line: None)
        self.assertIn('is run as `%s COMMAND`' % install.RUN, (root / 'CLAUDE.md').read_text())


if __name__ == '__main__':
    unittest.main()
