"""A settings change that lowers a guard says so: each key that can lower one lands under the guard heading when the
owner is asked, a number that drops or a list that empties is said as "lowers", and every key of the settings table
is decided: in the guard list or in the explicit list of those that do not lower one."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w18_cutover as base
from projectasks import guardkeys

from sfk import common, page

CHANGES = {  # key: (a value that moves it from what main holds, what the page says of the move)
    'mode': ('practice', ''),  # from no mode to practice is a step up; real to practice is in KINDS
    'hook_mode': ('observe', 'lowers'),
    'project_checks': (['make test'], ''),  # a check added does not weaken
    'wave_size': (9, 'lowers'),  # a maximum of batched work: raising weakens
    'max_review_rounds': (9, 'lowers'),  # a maximum raised
    'agent_timeout_minutes': (600, 'lowers'),  # a time-out raised
    'project_required_checks': (['legacy-build'], ''),
    'agent_deny': (['make deploy'], ''),
    'deploy_files_ok': (['tests/helper.sh'], 'lowers'),  # a file the look no longer names: a list that grew
    'deploy_handling': ('merges go live by hand', 'may lower'),  # no direction known: any change is said
    'destructive_reach': ('no', 'may lower'),
    'gates_unproven_ok': (['lint'], 'lowers'),  # an allow list that grew
    'staging_cmd': ('sh stage.sh', 'may lower'),  # what the kit runs with the owner's credentials
    'main': ('trunk', 'may lower'),
    'new_home': (True, ''),  # turning it on adds the release notice: the stronger side
}
KINDS = (  # one real key of the settings table for each kind of key: key, old, new, the answer of `weakens`
    ('mode', 'real', 'practice', 'lowers'),  # an ordered mode
    ('mode', 'practice', 'real', ''),
    ('merge_mode', 'job', 'person', 'lowers'),
    ('lander', 'factory', 'old', 'lowers'),
    ('approval_source', 'records', 'review', 'lowers'),
    ('secret_scanner', 'gitleaks', 'builtin', 'lowers'),
    ('deploy_goes_live', 'yes', 'no', 'lowers'),
    ('hook_mode', 'enforce', 'observe', 'lowers'),
    ('agent_timeout_minutes', 60, 600, 'lowers'),  # a time-out raised
    ('agent_timeout_minutes', 60, 10, ''),
    ('test_timeout_minutes', 30, 60, 'lowers'),
    ('release_timeout_minutes', 30, 90, 'lowers'),
    ('max_review_rounds', 3, 9, 'lowers'),  # a maximum raised
    ('chat_max_hooks', 0, 4, 'lowers'),
    ('chat_max_allow_rules', 20, 200, 'lowers'),
    ('chat_max_instruction_files', 3, 30, 'lowers'),
    ('wave_size', 5, 50, 'lowers'),  # each is a maximum of unreviewed or batched work: raising weakens
    ('wave_size', 5, 3, ''),
    ('build_pause_reviews', 3, 30, 'lowers'),
    ('hold_deadline_hours', 72, 700, 'lowers'),  # a deadline: a longer wait hides a held task longer
    ('proof_notice_percent', 25, 5, 'lowers'),  # a share the guard needs: dropping weakens
    ('proof_notice_percent', 25, 50, ''),
    ('review_reserve', 1, 0, 'lowers'),
    ('day_limit_tokens', {'a': 10}, {'a': 99}, 'lowers'),  # a dict of limits
    ('day_limit_tokens', {'a': 10}, {'a': 5}, ''),
    ('agent_deny', ['a', 'b'], ['a'], 'lowers'),  # a deny list shortened
    ('agent_deny', ['a'], ['a', 'b'], ''),
    ('gates_unproven_ok', [], ['x'], 'lowers'),  # an allow list that grew
    ('gates_unproven_ok', ['x'], [], ''),
    ('judge_plugins', [], ['p'], 'lowers'),
    ('rerun_plugins', [], ['p'], 'lowers'),  # a plug-in the second run loads can rewrite what it says
    ('rerun_plugins', ['p'], [], ''),  # lists that widen what runs or what is passed along
    ('judge_settings', [], ['s'], 'lowers'),
    ('secret_cmd_env', [], ['TOKEN'], 'lowers'),
    ('gate_env', [], ['TOKEN'], 'lowers'),
    ('personal_repo', False, True, 'lowers'),  # a switch that weakens when on
    ('release_none', False, True, 'lowers'),
    ('old_queue_handover', False, True, 'lowers'),
    ('local_origin', False, True, 'lowers'),
    ('require_two_families', True, False, 'lowers'),  # a switch that guards when on
    ('require_two_families', False, True, ''),
    ('relay', True, False, 'lowers'),
    ('relay', False, True, ''),
    ('deploy_handling', '', 'x', 'may lower'),  # a name, a command, a path or an account: no direction is knowable
    ('main', 'main', 'trunk', 'may lower'),
    ('staging_cmd', '', 'sh x', 'may lower'),
    ('accounts', {'merger': 'a'}, {'merger': 'b'}, 'may lower'),
    ('classifier_timeout_seconds', 10, 99, 'may lower'),  # a number whose direction is not knowable (and says why)
    ('map', 'on', 'off', 'lowers'),  # rules the landing job reads from main: off removes a check
    ('map', 'off', 'on', ''),
    ('spec_design', 'on', 'off', 'lowers'),
    ('map_task_lines', 20000, 90000, 'lowers'),  # and their limits: raising weakens
    ('design_lines', 10, 90, 'lowers'),
    ('lessons_max_lines', 100, 900, 'lowers'),
    ('analysis_runs_per_day', 40, 400, 'lowers'),
    ('new_home', True, False, 'lowers'),  # on adds the "release is not connected" notice: off silences it
    ('new_home', False, True, ''),
    ('main', 'main', 'main', ''),
)


class TheTable(unittest.TestCase):
    def test_every_setting_is_either_a_guard_or_said_not_to_lower_one(self):
        both = [k for k in common.DEFAULTS if k in guardkeys.NOT_GUARDS and guardkeys.is_guard(k)]
        neither = [k for k in common.DEFAULTS if k not in guardkeys.NOT_GUARDS and not guardkeys.is_guard(k)]
        self.assertEqual(both, [], 'a key in both lists')
        self.assertEqual(neither, [], 'a new setting must be put in the guard pattern or in NOT_GUARDS')
        self.assertEqual([k for k in guardkeys.NOT_GUARDS if k not in common.DEFAULTS], [], 'a key the table lacks')

    def test_a_new_setting_that_nobody_classified_fails_the_binding(self):
        with mock.patch.dict(common.DEFAULTS, {'brand_new_switch': True}):
            neither = [k for k in common.DEFAULTS if k not in guardkeys.NOT_GUARDS and not guardkeys.is_guard(k)]
        self.assertEqual(neither, ['brand_new_switch'])

    def test_each_kind_of_key_says_which_way_weakens(self):
        for key, old, new, want in KINDS:
            with self.subTest(key=key, old=old, new=new):
                self.assertEqual(guardkeys.weakens(key, old, new), want)

    def test_every_guard_key_that_main_cannot_state_is_said_by_the_page_or_listed_here(self):
        weak = [k for k in common.DEFAULTS if guardkeys.is_guard(k) and k not in guardkeys.NOT_GUARDS]
        self.assertGreater(len(weak), 130)
        self.assertEqual([k for k in guardkeys.ORDER if k in guardkeys.NOT_GUARDS], [])

    def test_every_number_of_the_table_has_a_direction_or_a_reason_it_has_none(self):
        for key, value in common.DEFAULTS.items():
            if not (guardkeys.is_guard(key) and guardkeys.number(value)):
                continue
            with self.subTest(key=key):
                if key in guardkeys.UNKNOWN_NUMBERS:
                    self.assertTrue(guardkeys.UNKNOWN_NUMBERS[key])  # the reason
                    self.assertEqual(guardkeys.weakens(key, value, value + 1), 'may lower')
                else:
                    ways = {guardkeys.weakens(key, value, value + 1), guardkeys.weakens(key, value + 1, value)}
                    self.assertEqual(ways, {'lowers', ''}, 'the direction of %s is not set' % key)

    def test_every_rule_the_landing_job_reads_from_main_is_a_guard_and_none_is_called_harmless(self):
        from sfk import mergejob

        for key in mergejob.RULE_KEYS:
            with self.subTest(key=key):
                self.assertTrue(guardkeys.is_guard(key), key + ' is a rule by definition: it is a guard')
                self.assertNotIn(key, guardkeys.NOT_GUARDS)

    def test_every_key_that_stays_off_the_guard_side_says_why_and_the_two_loops_agree(self):
        for key, why in guardkeys.NOT_GUARDS.items():
            self.assertGreater(len(why), 15, key)
        self.assertEqual(
            {guardkeys.is_guard('machine_interval_seconds')}, {guardkeys.is_guard('runner_interval_seconds')}
        )
        moved = 'approve_url alert_issue label id_pattern spec_files planning_docs status_docs fragments parallel '
        for key in (moved + 'agents_least').split():
            self.assertTrue(
                guardkeys.is_guard(key), key
            )  # what is treated as the kit's own, where the owner is sent, load


class OnThePage(base.SettingsChange):
    """Through the settings pull request the owner is asked about."""

    setUp = base.SettingsChange.setUp
    open_change = base.SettingsChange.open_change
    item = base.SettingsChange.item
    for _name in [n for n in dir(base.SettingsChange) if n.startswith('test_')]:
        locals()[_name] = None  # the cut-over's own tests run in their own file

    def said(self, **changes):
        pr = self.open_change(**changes)
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        return next(i['sentence'] for i in data['waiting'] if i['item'] == self.item(pr))

    def test_each_key_lands_under_the_guard_heading_and_a_drop_or_an_empty_list_says_lowers(self):
        main = self.p.cfg()
        for key, (value, says) in CHANGES.items():
            if main.get(key) == value:
                continue
            with self.subTest(key=key):
                said = self.said(**{key: value})
                guard, _, rest = said.partition('Also changes')
                self.assertIn('Turns a guard off or widens what runs: ', guard)
                self.assertIn(key + ':', guard.split('Turns a guard off or widens what runs: ')[1])
                self.assertNotIn(key + ':', rest)
                for word in ('lowers', 'may lower'):
                    mine = guard.split(key + ':')[1].split(';')[0]
                    self.assertEqual(('(%s)' % word) in mine, word == says, (key, guard))

    def test_a_key_taken_out_of_the_guard_list_falls_to_also_changes(self):
        with mock.patch.object(guardkeys, 'GUARD_KEYS', guardkeys.re.compile('adoption')):
            said = self.said(wave_size=3)
        self.assertIn('Also changes: wave_size', said)
        self.assertNotIn('Turns a guard off', said)


if __name__ == '__main__':
    unittest.main()
