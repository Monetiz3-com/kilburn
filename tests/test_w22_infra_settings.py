"""The settings of the project's infrastructure: each wrong value is refused in words that say what to do, through the
one check every command runs before it starts (`factory.ready`), and a right one passes."""

import copy
import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory

from fake import CFG
from sfk.common import FactoryError

RIGHT = dict(
    checks_on='machine',
    infra_plan_cmd='tofu plan -out=plan.bin',
    infra_show_cmd='tofu show -json plan.bin',
    infra_apply_cmd='tofu apply plan.bin',
    infra_backend='s3://state-bucket/prod',
    staging_cmd='./deploy staging',
)


def refused(**over):
    cfg = copy.deepcopy(CFG)
    cfg.update(RIGHT, accounts=dict(CFG['accounts'], merger='machine-account'))
    cfg.update(over)
    with (
        mock.patch.object(factory, 'config_path') as path,
        mock.patch.dict(os.environ, {'FACTORY_ROOT': tempfile.mkdtemp()}),
    ):
        path.return_value.is_file.return_value = True
        try:
            factory.ready(cfg)
        except FactoryError as e:
            return str(e)
    return ''


class Infra(unittest.TestCase):
    def test_right_settings_pass_and_a_project_with_none_is_untouched(self):
        self.assertEqual(refused(), '')
        self.assertEqual(refused(infra_plan_cmd='', infra_apply_cmd='', infra_backend='', checks_on='runner'), '')

    def test_a_command_that_changes_an_account_is_refused_unless_the_checks_run_on_the_separate_machine(self):
        self.assertIn('separate checks machine', refused(checks_on='runner'))
        self.assertIn('separate checks machine', refused(checks_on='runner', infra_apply_cmd='', infra_drift_cmd='x'))

    def test_an_apply_without_a_plan_and_a_plan_with_no_named_state_are_refused_in_words(self):
        self.assertIn('needs infra_plan_cmd', refused(infra_plan_cmd=''))
        self.assertIn('infra_backend must name the one place', refused(infra_backend=''))

    def test_an_apply_with_no_staging_is_refused_in_words_for_the_release_would_never_run_it(self):
        self.assertIn('set staging_cmd too', refused(staging_cmd=''))
        self.assertEqual(refused(staging_cmd='', infra_apply_cmd=''), '')

    def test_the_settings_row_and_the_page_say_the_apply_is_once_at_staging(self):
        from pathlib import Path

        from infra import words

        row = next(
            x
            for x in (Path(__file__).parent.parent / 'docs' / 'SETTINGS.md').read_text().splitlines()
            if x.startswith('| `infra_apply_cmd`')
        )
        self.assertIn(words.ONCE.replace('production_cmd', '`production_cmd`'), row)
        self.assertIn(words.ONCE, words.APPROVES)
        self.assertNotIn('FACTORY_INFRA_TARGET', row + words.APPROVES)

    def test_a_plan_or_a_drift_check_without_the_tools_own_reading_of_it_is_refused_in_words(self):
        for over in (
            {'infra_show_cmd': ''},
            {'infra_show_cmd': '', 'infra_plan_cmd': '', 'infra_apply_cmd': '', 'infra_drift_cmd': 'x'},
        ):
            self.assertIn('infra_show_cmd must be the tool', refused(**over))

    def test_a_limit_or_an_interval_that_is_not_a_number_is_refused(self):
        for key, bad in (('infra_spend_limit', -5), ('infra_spend_limit', 'lots'), ('infra_drift_hours', 0)):
            self.assertIn('%s must be a number' % key, refused(**{key: bad}), '%s %r' % (key, bad))

    def test_a_command_that_is_not_text_is_refused(self):
        self.assertIn('infra_plan_cmd must be text or a list', refused(infra_plan_cmd=7))


if __name__ == '__main__':
    unittest.main()
