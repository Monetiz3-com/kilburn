"""An address is never printed with its login; an owner's own files in a tool's folder make a folder a project; the
old instruction files of more tools are held."""

import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import repo, surfacenames

from helpers import repo_with_origin
from repo_helpers import git_, write
from sfk import setupstops, surfacerules
from sfk.common import FactoryError, hide_login


class TheAddress(unittest.TestCase):
    def test_an_address_that_cannot_be_read_is_said_without_its_login(self):
        _, root = repo_with_origin()
        git_(root, 'remote', 'set-url', 'origin', 'https://olive:pw' + '@' + 'example.com/onlyone')
        with self.assertRaises(FactoryError) as e:
            repo.detect_repo(root)
        self.assertNotIn('olive', str(e.exception))
        self.assertIn('https://example.com/onlyone', str(e.exception))

    def test_a_login_is_never_part_of_a_repository_name(self):
        self.assertEqual(repo.parse_remote('https://olive:pw' + '@' + 'github.com/acme/widgets.git'), 'acme/widgets')
        self.assertEqual(repo.parse_remote('https://olive:pw' + '@' + 'example.com/a/b.git'), 'example.com/a/b')
        self.assertIsNone(repo.parse_remote('https://olive:pw' + '@' + 'example.com/onlyone'))


class TheLogin(unittest.TestCase):
    def test_every_form_of_an_address_with_a_login_is_shown_without_it(self):
        at = '@'
        for url, shown in (
            ('https://olive:pw' + at + 'example.com/acme/widgets', 'https://example.com/acme/widgets'),
            ('https://olive:p' + at + 'ss' + at + 'example.com/r', 'https://example.com/r'),  # the password holds @
            ('https://olive:p/ss' + at + 'example.com/r', 'https://example.com/r'),  # and a slash
            ('olive:pw' + at + 'example.com:acme/widgets.git', 'example.com:acme/widgets.git'),  # the scp form
            ('x-access-token:TOKEN' + at + 'example.com/o/r', 'example.com/o/r'),  # no scheme
            ('git' + at + 'example.com:o/r.git', 'example.com:o/r.git'),
            ('ssh://git' + at + 'example.com:2222/o/r', 'ssh://example.com:2222/o/r'),
            ('https://example.com/o/r', 'https://example.com/o/r'),  # none: unchanged
            ('/some/folder/origin.git', '/some/folder/origin.git'),
        ):
            self.assertEqual(hide_login(url), shown, url)
            self.assertNotIn('pw', hide_login(url) if 'pw' in url else '')
            self.assertNotIn('TOKEN', hide_login(url))

    def test_a_form_that_is_not_understood_says_only_that_it_holds_a_login(self):
        for url in ('olive:pw' + '@' + 'two words', 'https://u:' + 'p@' + '[::1', '?x=1' + '@' + '%%'):
            self.assertEqual(hide_login(url), 'an address with a login (hidden)', url)


class TheFolder(unittest.TestCase):
    def folder(self, files):
        root = Path(tempfile.mkdtemp())
        write(root, files)
        return setupstops.folder_stop(root, home='/nowhere')

    def test_the_kits_own_folders_alone_are_an_empty_folder(self):
        self.assertEqual(self.folder({'.factory/x.json': '{}', '.claude/skills/flow/SKILL.md': 'x'}), 'empty')

    def test_an_owners_own_files_in_a_tool_folder_make_it_a_project(self):
        for name in ('.claude/settings.json', '.codex/hooks/pre.sh', '.agents/config.yml'):
            self.assertEqual(self.folder({name: 'x'}), 'files', name)


class TheOldWay(unittest.TestCase):
    def test_the_instruction_files_of_more_tools_are_held(self):
        for name in (
            '.clinerules',
            '.roo/rules/a.md',
            '.aider.conf.yml',
            '.continue/config.json',
            'sub/' + 'CLAUDE' + '.local.md',
            'AGENT.md',
            'CONVENTIONS.md',
        ):
            self.assertTrue(surfacerules.holds(name, {}), name)
        self.assertFalse(surfacerules.holds('src/aider.py', {}))
        self.assertIn('.aider*', surfacenames.NAMES)


if __name__ == '__main__':
    unittest.main()
