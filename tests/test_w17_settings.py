"""Every setting is judged once, by its kind and its allowed
values, and a wrong one is a problem said in one line, never a traceback and never a default."""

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
from onboarding import setup

from fake import CFG, FakeGitHub
from repo_helpers import Project
from sfk import common, mergejob
from sfk.common import ALLOWED, DEFAULTS

# the commands an owner runs that read the settings, and never need the network to refuse a bad one
COMMANDS = (
    ['plan', 'check'],
    ['queue'],
    ['status'],
    ['machine', '--once'],
    ['adopt'],
    ['health'],
    ['protect', '--apply'],
)


def wrong_kind(key, default):
    if key in ALLOWED or key.endswith('_cmd') or key == 'approval_sync':
        return 7
    if isinstance(default, bool):
        return 'yes'
    if isinstance(default, (int, float)):
        return 'two'
    if isinstance(default, str):
        return 5
    return 'x' if isinstance(default, (list, dict)) else 7


def wrong_value(key, default):
    if key in ALLOWED:
        return 'Nope' if not (key == 'lander') else 'Old'
    if isinstance(default, (int, float)) and not isinstance(default, bool) and default:
        return 0


class EverySettingIsJudgedOnce(unittest.TestCase):
    def cases(self):
        for key, default in sorted(DEFAULTS.items()):
            for v in (wrong_kind(key, default), wrong_value(key, default)):
                if v is not None:
                    yield key, v

    def project(self, key, value):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps({'repo': 'acme/widgets', key: value}))
        return root

    def test_the_check_names_each_wrong_setting(self):
        for key, value in self.cases():
            with self.subTest(key=key, value=value):
                bad = common.kind_problems(common.merge(DEFAULTS, {key: value}))
                self.assertTrue([p for p in bad if p.startswith(key + ' ')], (key, value, bad))
        self.assertEqual(common.kind_problems(DEFAULTS), [])  # the defaults are all fit

    def test_doctor_says_it_in_one_line(self):
        for key, value in self.cases():
            with self.subTest(key=key, value=value):
                said = []
                cfg = common.merge(DEFAULTS, dict(CFG, **{key: value}))
                with mock.patch('shutil.which', return_value=None):
                    setup.doctor(cfg, said.append)
                lines = [
                    x for x in said if x.startswith('PROBLEM Something in your settings cannot be used (%s ' % key)
                ]
                self.assertEqual(len(lines), 1, (key, said[:3]))

    def test_no_command_shows_a_traceback_for_a_bad_setting(self):
        for key, value in self.cases():
            root = self.project(key, value)
            for cmd in COMMANDS:
                with self.subTest(key=key, value=value, cmd=cmd):
                    err = io.StringIO()
                    with (
                        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
                        contextlib.redirect_stderr(err),
                        contextlib.redirect_stdout(io.StringIO()),
                    ):
                        code = factory.main(cmd)
                    self.assertEqual(code, 1)
                    self.assertIn(key, err.getvalue())
                    self.assertEqual(len(err.getvalue().splitlines()), 1, err.getvalue())  # one line, no traceback

    def test_a_machine_pass_refuses_a_bad_rule_on_main_as_a_refusal_not_a_crash(self):
        p = Project({})
        base = json.loads((p.root / '.factory/config.json').read_text())
        local = p.cfg()
        for key, value in self.cases():
            if key not in mergejob.RULE_KEYS:
                continue
            with self.subTest(key=key, value=value):
                p.main_commit('bad %s' % key, {'.factory/config.json': dict(base, **{key: value})})
                with self.assertRaises(common.FactoryError):
                    mergejob.rules_config(p.root, 'origin/main', local)

    def test_a_model_that_is_not_an_object_is_a_problem_line_not_a_crash_in_doctor(self):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        base = {'repo': 'acme/widgets', 'accounts': {'builder': 'x', 'reviewer': 'y', 'merger': 'z', 'runner': 'r'}}
        models = {'primary': 'x', 'secondary': {'command': ['claude'], 'family': 'c'}}
        (root / '.factory' / 'config.json').write_text(json.dumps(dict(base, owners=['o'], models=models)))
        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), contextlib.redirect_stdout(out):
            self.assertEqual(factory.main(['doctor']), 1)  # a traceback would end the test here
        self.assertIn('models.primary must be an object', out.getvalue())

    def test_a_misspelt_setting_name_is_a_problem_that_names_the_right_one(self):
        cfg = common.merge(DEFAULTS, {'machine_idle_minute': 5, 'wave_sizes': 3})
        bad = common.kind_problems(cfg)
        self.assertIn('wave_sizes is not a setting the kit knows (did you mean wave_size?)', bad)
        self.assertTrue([p for p in bad if p.startswith('machine_idle_minute is not a setting')], bad)
        root = self.project('wave_sizes', 3)
        err = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), contextlib.redirect_stderr(err):
            self.assertEqual(factory.main(['queue']), 1)
        self.assertIn('wave_sizes is not a setting', err.getvalue())

    def test_what_is_inside_a_list_or_an_object_is_judged_and_a_count_is_whole(self):
        for key, value in (
            ('risk_labels', ['risk/x', 5]),
            ('agent_budget', {'memory_mb': 'lots'}),
            ('sandbox', {'pids': 0}),
            ('wave_size', 2.5),
            ('trusted_cards', ['x']),
        ):
            with self.subTest(key=key):
                bad = common.kind_problems(common.merge(DEFAULTS, {key: value}))
                self.assertTrue([p for p in bad if p.startswith(key)], (key, bad))
        self.assertEqual(common.kind_problems(common.merge(DEFAULTS, {'trusted_cards': [3], 'wave_size': 7})), [])

    def test_a_misspelt_lander_never_lets_the_factory_land_and_never_unlocks_protect(self):
        for value in ('Old', 'fatory', 'OLD', ''):
            cfg = common.merge(DEFAULTS, {'lander': value})
            self.assertTrue([p for p in common.kind_problems(cfg) if p.startswith('lander ')], value)


_ = (FakeGitHub, ALLOWED)

if __name__ == '__main__':
    unittest.main()
