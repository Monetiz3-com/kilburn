"""AD9/AD35: `factory protect` and `factory doctor` read who lands from main, not from the local file, and fail closed
where main has no settings yet. Through the command line's own entry. Nothing here runs in a real account."""

import copy
import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from test_page import commit

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk.common import FactoryError


class TheCommandLineReadsMain(unittest.TestCase):
    def run_command(self, command, on_main, local):
        import factory

        _, root = repo_with_origin()
        if on_main is not None:
            commit(
                root,
                '.factory/config.json',
                on_main if isinstance(on_main, str) else json.dumps(on_main),
                1_800_000_000,
            )
        cfg = dict(copy.deepcopy(CFG), **local)
        said = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(said), redirect_stderr(said):
            with (
                mock.patch.object(factory, 'load_config', return_value=cfg),
                mock.patch.object(factory, 'ready', lambda c: c),
                mock.patch.object(factory, 'runner_gh', lambda c: FakeGitHub()),
            ):
                try:
                    code = factory.main([command])
                except FactoryError as e:
                    code = str(e)
        return code, said.getvalue()

    def test_protect_refuses_when_main_says_the_old_process_lands_though_the_local_file_says_factory(self):
        code, said = self.run_command('protect', {'lander': 'old'}, {'lander': 'factory'})
        self.assertIn('lander is old', str(code) + said)

    def test_protect_refuses_when_main_has_no_settings_and_the_local_file_says_old(self):
        code, said = self.run_command('protect', None, {'lander': 'old'})
        self.assertIn('lander is old', str(code) + said)

    def test_doctor_does_not_ask_for_protection_while_main_says_the_old_process_lands(self):
        code, said = self.run_command('doctor', {'lander': 'old'}, {'lander': 'factory'})
        self.assertIn('left as they are while the old process lands work', said)

    def test_protect_stops_when_the_settings_on_main_are_cut_short_and_never_falls_back_to_the_local_file(self):
        from test_page import commit  # noqa: F401

        code, said = self.run_command('protect', '{"lander": "old", "repo"', {'lander': 'factory'})
        self.assertIn('cannot be read', str(code) + said)
        self.assertNotIn('required_status_checks', said)  # it never went on to the dry run

    def test_doctor_says_the_settings_on_main_cannot_be_read_and_does_not_ask_for_protection(self):
        code, said = self.run_command('doctor', '{"lander": "old", "repo"', {'lander': 'factory'})
        self.assertIn('settings on main cannot be read', said)
        self.assertNotIn('branch protection is not', said)


if __name__ == '__main__':
    unittest.main()
