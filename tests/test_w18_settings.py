"""A name that must exist is judged against what exists in the one
settings check, and a schedule or a pattern is read the way it is written. (That every setting the code reads has a
default is held once, in test_attacks_small.Settings, over the core and the adoption package.)"""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import factory
from freshstart import existing
from onboarding import setup

from fake import CFG
from sfk import common
from sfk.common import DEFAULTS

ROOT = Path(__file__).resolve().parent.parent


def run_main(argv, **settings):
    root = Path(tempfile.mkdtemp())
    (root / '.factory').mkdir()
    base = {'repo': 'acme/widgets', 'accounts': {'builder': 'b', 'reviewer': 'r', 'merger': 'm', 'runner': 'u'}}
    (root / '.factory' / 'config.json').write_text(json.dumps(dict(base, owners=['o'], **settings)))
    out = io.StringIO()
    with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), contextlib.redirect_stdout(out):
        with contextlib.redirect_stderr(out):
            rc = factory.main(argv)
    return rc, out.getvalue()


class TheSecretScannerSetting(unittest.TestCase):
    def test_the_secret_scanner_can_be_set_and_a_wrong_one_is_refused(self):
        rc, out = run_main(['doctor'], secret_scanner='builtin')
        self.assertNotIn('not a setting the kit knows', out)
        rc, out = run_main(['status'], secret_scanner='gitleak')
        self.assertEqual(rc, 1)
        self.assertIn('secret_scanner must be', out)


class ANameThatMustExistIsJudgedAgainstWhatExists(unittest.TestCase):
    def test_an_agents_login_is_never_an_owner_by_records_either(self):
        cfg = dict(CFG, approval_source='records', approval_store='/x', owners=[CFG['accounts']['builder']])
        self.assertTrue(any('agent account' in b for b in common.config_problems(cfg)))

    def test_a_container_tool_the_kit_does_not_know_is_a_problem_in_every_command(self):
        for name in ('Docker', 'lxc'):
            rc, out = run_main(['status'], sandbox={'runtime': name})
            self.assertEqual(rc, 1, name)
            self.assertIn('sandbox.runtime must be none, docker or podman', out)
        self.assertNotIn('sandbox.runtime must be', run_main(['doctor'], sandbox={'runtime': 'podman'})[1])


class APatternAndAScheduleAreReadAsWritten(unittest.TestCase):
    def test_an_id_pattern_with_a_group_of_its_own_is_refused_in_set_up_and_in_the_settings_check(self):
        self.assertIn('group', existing._id_pattern(r'PRJ-(\d+)'))
        self.assertIsNone(existing._id_pattern(r'PRJ-[0-9]+'))
        self.assertIsNone(existing._id_pattern(r'PRJ-(?:[0-9]+)'))
        self.assertTrue(
            any(
                'id_pattern' in b and 'group' in b
                for b in common.rule_problems(dict(DEFAULTS, id_pattern=r'PRJ-(\d+)'))
            )
        )
        self.assertEqual(
            [b for b in common.rule_problems(dict(DEFAULTS, id_pattern=r'PRJ-[0-9]+')) if 'id_pattern' in b], []
        )

    def test_a_schedule_written_with_day_names_is_priced_and_an_unreadable_one_says_so(self):
        self.assertEqual(setup.cron_runs_per_month('0 9 * * MON-FRI'), setup.cron_runs_per_month('0 9 * * 1-5'))
        self.assertGreater(setup.cron_runs_per_month('0 9 * * mon-fri'), 0)
        self.assertIsNone(setup.cron_runs_per_month('0 9 * * FOO'))
        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'a.yml').write_text("on:\n  schedule:\n    - cron: '0 9 * * MON-FRI'\n")
        (root / '.github' / 'workflows' / 'b.yml').write_text("on:\n  schedule:\n    - cron: '0 9 * * FOO'\n")
        said = []
        setup.timer_problems(root, said.append)
        self.assertEqual(len(said), 2)
        self.assertTrue(any('about 21 runs a month' in x for x in said), said)
        self.assertTrue(any('cannot be worked out' in x and 'about 0' not in x for x in said), said)


if __name__ == '__main__':
    unittest.main()
