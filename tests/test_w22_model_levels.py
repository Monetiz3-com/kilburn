"""Model levels in the core's one choice of model (`agents.model_for`): a job's level resolves to a name only when the
probe found it working; no level changes nothing; an explicit model wins; the other family runs on its own default;
a failed attempt goes one level up, in the same tool only, never past the top."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from modelchoice import probe

from sfk import agents
from sfk.common import DEFAULTS, jobs_problems

LEVELS = {'claude': {'quick': 'q', 'standard': 's', 'strongest': 't'}, 'codex': {'quick': 'cq'}}


def cfg(tier=None, model='', **more):
    c = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    c['jobs'] = {k: dict(v) for k, v in DEFAULTS['jobs'].items()}
    c['jobs']['builder'].update(model=model, **({'tier': tier} if tier else {}))
    c.update(more)
    return c


class ModelLevelsTest(unittest.TestCase):
    def test_no_tier_same_command(self):
        plain = agents.model_for(cfg(), 'builder')
        self.assertEqual(agents.model_for(cfg(_levels=LEVELS), 'builder'), plain)
        self.assertNotIn('model', plain)

    def test_a_working_level_gives_its_name(self):
        self.assertEqual(agents.model_for(cfg('standard', _levels=LEVELS), 'builder')['model'], 's')

    def test_unprobed_level_falls_to_the_tools_default(self):
        self.assertNotIn('model', agents.model_for(cfg('standard', _levels={'claude': {}}), 'builder'))
        self.assertNotIn('model', agents.model_for(cfg('standard'), 'builder'))
        self.assertNotIn(
            'model', agents.model_for(cfg('strongest', _levels=LEVELS['codex'] and {'codex': {}}), 'builder')
        )

    def test_explicit_model_wins(self):
        self.assertEqual(agents.model_for(cfg('standard', model='mine', _levels=LEVELS), 'builder')['model'], 'mine')

    def test_other_family_run_is_not_leveled(self):
        c = agents.other_family_cfg(cfg('standard', _levels=LEVELS, _tried=1), 'builder')
        self.assertNotIn('model', agents.model_for(c, 'builder'))

    def test_step_up_after_a_failure_only(self):
        self.assertEqual(agents.model_for(cfg('quick', _levels=LEVELS, _tried=0), 'builder')['model'], 'q')
        self.assertEqual(agents.model_for(cfg('quick', _levels=LEVELS, _tried=1), 'builder')['model'], 's')

    def test_step_up_skips_a_level_that_does_not_work(self):
        only = {'claude': {'quick': 'q', 'strongest': 't'}}
        self.assertEqual(agents.model_for(cfg('quick', _levels=only, _tried=1), 'builder')['model'], 't')

    def test_step_up_stops_at_the_top(self):
        self.assertEqual(agents.model_for(cfg('strongest', _levels=LEVELS, _tried=2), 'builder')['model'], 't')

    def test_step_up_never_crosses_a_tool(self):
        only = {'claude': {'quick': 'q'}, 'codex': {'standard': 'cs', 'strongest': 'ct'}}
        self.assertEqual(agents.model_for(cfg('quick', _levels=only, _tried=3), 'builder')['model'], 'q')

    def test_the_level_a_run_was_given_is_told(self):
        self.assertEqual(agents.level_for(cfg('quick', _levels=LEVELS), 'builder'), 'quick')
        self.assertEqual(agents.level_for(cfg('quick', _levels=LEVELS, _tried=1), 'builder'), 'standard')
        self.assertEqual(agents.level_for(cfg(), 'builder'), '')
        self.assertEqual(agents.level_for(cfg('quick', model='mine', _levels=LEVELS), 'builder'), '')

    def test_level_of_run_asks_the_task_scope_as_launch_does(self):
        c = cfg('quick', _levels=LEVELS)
        with (
            mock.patch.object(agents, 'task_scope', return_value={'risky': True}),
            mock.patch.object(agents, 'project_of', return_value='p'),
        ):
            self.assertEqual(probe.level_of_run(c, 'builder', '/w'), '')  # the risky builder has no level set
            c['jobs']['risky_builder']['tier'] = 'standard'
            self.assertEqual(probe.level_of_run(c, 'builder', '/w'), 'standard')

    def test_the_rule_check_names_a_bad_level(self):
        self.assertEqual(jobs_problems(cfg('standard')), [])
        self.assertIn('jobs.builder.tier is quick, standard or strongest', jobs_problems(cfg('big')))

    def test_doctor_says_the_level_a_job_names(self):
        from onboarding import setup

        out = []
        setup.job_lines(cfg('standard'), out.append)
        self.assertTrue(any('job builder' in x and 'level standard' in x for x in out), out)
        self.assertFalse(any('job reviewer' in x and 'level' in x for x in out), out)


if __name__ == '__main__':
    unittest.main()
