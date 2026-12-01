"""The settings rows of the fresh start and the first day through a chat: each has its default, a wrong value is
refused in one line by the commands an owner runs, and the settings page says the same as the code."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory

from sfk import common

ROWS = {
    'agent_surfaces': [],
    'surface_choice': '',
    'deploy_handling': '',
    'deploy_goes_live': '',
    'deploy_goes_live_by': '',
    'destructive_reach': '',
    'signin_dirs': {},
    'project_required_checks': [],
    'kit_setup': '',
    'fresh_old_files': 200,
    'fresh_old_bytes': 5000000,
    'keep_file_lines': 40,
    'plan_requirements_max': 150,
    'chat_max_instruction_files': 3,
    'chat_max_hooks': 0,
    'chat_max_allow_rules': 20,
}


def run(setting, command='queue'):
    """What `factory <command>` says, and its code, on a project whose settings file holds `setting`."""
    root = Path(tempfile.mkdtemp())
    (root / '.factory').mkdir()
    (root / '.factory' / 'config.json').write_text(json.dumps(dict({'repo': 'acme/widgets'}, **setting)))
    err = io.StringIO()
    with (
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        contextlib.redirect_stderr(err),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        code = factory.main([command])
    return code, err.getvalue()


class TheRows(unittest.TestCase):
    def test_each_row_starts_as_the_plan_says(self):
        for key, value in ROWS.items():
            self.assertEqual(common.DEFAULTS[key], value, key)
        self.assertEqual(common.DEFAULTS['agent_deny'], [])  # the kit's own list is the package's: this adds to it

    def test_a_wrong_choice_is_refused_in_one_line_by_the_commands(self):
        for key, bad, good in (
            ('surface_choice', 'maybe', 'hidden'),
            ('destructive_reach', 'perhaps', 'unsure'),
            ('deploy_goes_live', 'maybe', 'yes'),
            ('deploy_goes_live_by', 'a friend', 'file'),
        ):
            with self.subTest(key=key):
                code, said = run({key: bad})
                self.assertEqual(code, 1)
                self.assertIn(key, said)
                self.assertEqual(len(said.splitlines()), 1, said)
                self.assertNotIn(key, run({key: good})[1])

    def test_the_three_answers_about_old_files_and_the_three_about_reach_are_all_taken(self):
        for key, values in (
            ('surface_choice', ('', 'new-home', 'hidden', 'visible')),
            ('destructive_reach', ('', 'yes', 'no', 'unsure')),
        ):
            for v in values:
                self.assertEqual(common.kind_problems(common.merge(common.DEFAULTS, {key: v})), [], (key, v))

    def test_a_no_with_no_deploy_signs_is_taken_whoever_is_said_to_have_given_it(self):
        for by in ('', 'file', 'owner'):
            self.assertNotIn(
                'deploy_goes_live', run({'deploy_goes_live': 'no', 'deploy_goes_live_by': by}, 'status')[1]
            )

    def test_a_sign_in_folder_is_named_for_a_side_that_exists(self):
        for bad in ({'third': '/x'}, {'primary': ''}, {'primary': 3}):
            with self.subTest(bad=bad):
                code, said = run({'signin_dirs': bad}, 'status')
                self.assertEqual(code, 1)
                self.assertIn('signin_dirs', said)
        self.assertNotIn('signin_dirs', run({'signin_dirs': {'primary': '/a', 'secondary': '/b'}}, 'status')[1])

    def test_a_count_is_a_whole_number_above_zero(self):
        for key in (
            'fresh_old_files',
            'fresh_old_bytes',
            'keep_file_lines',
            'plan_requirements_max',
            'chat_max_instruction_files',
            'chat_max_hooks',
            'chat_max_allow_rules',
        ):
            for bad in (-1, 2.5, 'many') if key == 'chat_max_hooks' else (0, 2.5, 'many'):
                with self.subTest(key=key, bad=bad):
                    code, said = run({key: bad})
                    self.assertEqual(code, 1)
                    self.assertIn(key, said)

    def test_the_settings_page_has_every_row(self):
        text = (Path(__file__).resolve().parent.parent / 'docs' / 'SETTINGS.md').read_text()
        for key in list(ROWS) + ['agent_deny']:
            self.assertIn('| `%s` |' % key, text)


if __name__ == '__main__':
    unittest.main()
