"""Both model tools get the same inbox skill, byte for byte, from `factory install`, and so the same
command and the same words reach a chat in either tool."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install

SKILL = 'factory-flow-inbox'


class BothToolsReadTheSameSkill(unittest.TestCase):
    def setUp(self):
        self.home, self.root = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)  # install acts in a project's own folder
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)

    def written(self, tool, folder):
        install.install(self.root, {}, tool, out=lambda *_: None)  # one project: its name is in the stamp
        root = self.root
        found = list(folder(root).glob('%s/SKILL.md' % SKILL))
        self.assertEqual(len(found), 1, tool)
        return found[0].read_bytes()

    def test_the_two_installed_files_are_the_same_bytes_and_the_kits_own_text(self):
        claude = self.written('claude-code', lambda root: root / '.claude' / 'skills')
        codex = self.written('codex', lambda root: self.home / '.codex' / 'skills')
        self.assertEqual(claude, codex)
        here = Path(__file__).resolve().parent.parent
        kit = (
            (here / 'skills' / 'flow' / 'inbox.md')
            .read_bytes()
            .replace(b'python3 $KIT/scripts/factory.py', install.RUN.encode())
            .replace(b'$KIT', install.POINTER.encode())
        )  # the pointer to the kit's folder, whole
        self.assertTrue(claude.startswith(kit.rstrip(b'\n')))  # the kit's text, then the stamp that names it
        self.assertIn(b'factory inbox ask', claude)


if __name__ == '__main__':
    unittest.main()
