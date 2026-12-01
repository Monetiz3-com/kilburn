"""The project's formatter never breaks what set-up writes: a formatter the kit knows is given only the kinds of file
it is for, a JSON file that no longer reads after any formatter is put back as the kit wrote it (with one plain line),
and set-up ends only with settings the next command can read. Through set-up, with stand-in formatters and the real
one."""

import json
import os
import shutil
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import fake_bin, repo_with_origin, sh
from sfk.common import FactoryError

BREAKS_JSON = 'for f in "$@"; do printf "," >> "$f"; done\n'  # a formatter that leaves a trailing comma in every file


class TheFormatterNeverBreaksTheSettings(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def set_up(self, **answers):
        lines = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            code = wizard.run(
                self.root,
                out=lines.append,
                answers=dict(ANSWERS, project='existing', publish='n', **answers),
                env={},
            )
        return code, '\n'.join(lines)

    def written_files(self):
        return [self.root / '.factory' / 'config.json', self.root / 'docs' / 'plan' / 'wave-1.json']

    def test_a_formatter_that_breaks_json_leaves_every_file_set_up_wrote_readable_and_says_so_once_each(self):
        (self.root / 'tools').mkdir()
        (self.root / 'tools' / 'fmt.sh').write_text(BREAKS_JSON)
        code, said = self.set_up(format_cmd='sh tools/fmt.sh')
        self.assertEqual(code, 0, said)
        for f in self.written_files():
            json.loads(f.read_text())  # the kit's own reader
        self.assertIn('the formatter was not used on config.json: it left the file unreadable', said)
        self.assertIn('the formatter was not used on wave-1.json: it left the file unreadable', said)

    def test_a_python_formatter_the_kit_knows_is_never_given_a_json_or_markdown_file(self):
        bins = fake_bin(
            self.tmp, 'ruff', 'for f in "$@"; do echo "$f" >> "%s"; printf "," >> "$f"; done\n' % (self.tmp / 'seen')
        )
        (self.root / 'pyproject.toml').write_text('[tool.ruff]\nline-length = 100\n')
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'its own formatter', cwd=self.root)
        with mock.patch.dict(os.environ, {'PATH': bins + ':' + os.environ['PATH']}):
            code, said = self.set_up()
        self.assertEqual(code, 0, said)
        self.assertEqual(self.written_files()[0].read_text()[0], '{')
        for f in self.written_files():
            json.loads(f.read_text())
        seen = (self.tmp / 'seen').read_text().split() if (self.tmp / 'seen').exists() else []
        self.assertEqual([x for x in seen if not x.endswith(('.py', '.pyi'))], [], seen)  # never a settings or md file

    @unittest.skipUnless(shutil.which('ruff'), 'the real formatter is not installed here')
    def test_with_the_real_ruff_the_settings_are_read_back_after_set_up(self):
        (self.root / 'pyproject.toml').write_text('[tool.ruff]\nline-length = 100\n')
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'its own formatter', cwd=self.root)
        code, said = self.set_up()
        self.assertEqual(code, 0, said)
        for f in self.written_files():
            json.loads(f.read_text())

    def test_set_up_does_not_end_done_with_settings_the_next_command_cannot_read(self):
        with mock.patch.object(wizard, 'load_config', side_effect=FactoryError('the settings are not valid JSON')):
            code, said = self.set_up()
        self.assertNotEqual(code, 0)
        self.assertIn('PROBLEM', said)
        self.assertFalse((self.root / '.factory' / 'config.json').exists())  # nothing is left behind


if __name__ == '__main__':
    unittest.main()
