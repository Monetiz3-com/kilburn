"""The model for each job is a setting: which side runs it and which model, with no code change."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from sfk import adapters, agents
from sfk.common import DEFAULTS, FactoryError, config_problems, merge


def cfg(**jobs):
    c = copy.deepcopy(CFG)
    c['accounts'].update(builder='bot-build', reviewer='bot-review', merger='bot-merge')
    c['repo'] = 'acme/widgets'
    c['jobs'] = merge(c['jobs'], jobs)
    return c


class Choice(unittest.TestCase):
    def test_the_default_table_gives_every_role_the_side_it_always_had_and_the_tools_own_model(self):
        c = cfg()
        for role, (side, _) in agents.ROLES.items():
            entry = agents.model_for(c, role)
            self.assertEqual(entry['command'], c['models'][side]['command'], role)
            self.assertFalse(entry.get('model'), role)

    def test_a_plain_task_starts_the_plain_builders_model_and_a_risky_one_the_risky_builders(self):
        c = cfg(builder={'model': 'sonnet'}, risky_builder={'model': 'opus'})
        self.assertEqual(agents.model_for(c, 'builder', risky=False)['model'], 'sonnet')
        self.assertEqual(agents.model_for(c, 'builder', risky=True)['model'], 'opus')

    def test_each_job_has_its_own_model(self):
        c = cfg(
            spec_writer={'model': 'opus'},
            checker={'model': 'opus'},
            planner={'model': 'o3'},
            reviewer={'model': 'gpt-5'},
        )
        got = {r: agents.model_for(c, r).get('model') for r in agents.ROLES}
        self.assertEqual(got['spec_writer'], 'opus')
        self.assertEqual((got['spec_checker'], got['build_checker']), ('opus', 'opus'))
        self.assertEqual(got['recut'], 'o3')
        self.assertEqual((got['reviewer'], got['reviewer2'], got['spec_reviewer']), ('gpt-5', 'gpt-5', 'gpt-5'))

    def test_a_job_can_name_the_other_side(self):
        c = cfg(builder={'side': 'primary'})
        self.assertEqual(agents.model_for(c, 'builder')['command'], c['models']['primary']['command'])

    def test_changing_the_table_changes_the_command_with_no_code_change(self):
        claude = {'family': 'claude', 'command': ['claude', '-p', '--output-format', 'json']}
        codex = {'family': 'gpt', 'command': ['codex', 'exec', '-']}
        a = adapters.for_model(dict(claude, model='sonnet')).cmd
        b = adapters.for_model(dict(claude, model='opus')).cmd
        self.assertEqual(a, ['claude', '--model', 'sonnet', '-p', '--output-format', 'json'])
        self.assertEqual(b, ['claude', '--model', 'opus', '-p', '--output-format', 'json'])
        self.assertEqual(adapters.for_model(dict(codex, model='gpt-5')).cmd, ['codex', 'exec', '-m', 'gpt-5', '-'])
        self.assertEqual(adapters.for_model(claude).cmd, claude['command'])  # no model named: the tool's own

    def test_another_command_runtime_needs_to_say_how_a_model_is_chosen(self):
        other = {'runtime': 'command', 'command': ['mytool', '--run'], 'prompt': 'stdin'}
        with self.assertRaises(FactoryError) as e:
            adapters.for_model(dict(other, model='x'))
        self.assertIn('model_flag', str(e.exception))
        ok = adapters.for_model(dict(other, model='x', model_flag=['--use', '{model}']))
        self.assertEqual(ok.cmd, ['mytool', '--use', 'x', '--run'])

    def test_the_other_family_runs_the_same_job_with_its_own_tools_model(self):
        c = cfg(builder={'model': 'sonnet'})
        other = agents.other_family_cfg(c, 'builder')
        self.assertFalse(agents.model_for(other, 'builder').get('model'))


class OneSide(unittest.TestCase):
    """A job moved to the other side is on that side for the launch, the end of the ladder and the side-wide wait."""

    def setUp(self):
        self.c = cfg(builder={'side': 'primary'})

    def test_every_reader_of_a_roles_side_agrees(self):
        from sfk import runner
        from sfk.common import side_of

        self.assertEqual(side_of(self.c, 'builder'), 'primary')
        self.assertEqual(agents.model_for(self.c, 'builder')['command'], self.c['models']['primary']['command'])
        self.assertEqual(runner.run_side(self.c, {'run': 'builder'}), 'primary')
        self.assertEqual(side_of(self.c, 'spec_writer'), 'secondary')  # the others stay where they were

    def test_the_ladders_end_runs_the_other_family_of_the_moved_side(self):
        from sfk import runner

        other = agents.other_family_cfg(self.c, 'builder')
        self.assertEqual(agents.model_for(other, 'builder')['command'], self.c['models']['secondary']['command'])
        self.assertEqual(runner.run_side(self.c, {'run': 'builder', 'other': 'build'}), 'secondary')

    def test_a_side_wide_hold_on_the_moved_side_holds_the_builder_in_the_runner(self):
        from test_runner import CARD, RunnerTest, World, no_gate

        from sfk import runner

        seen = {}

        class Case(RunnerTest):
            def runTest(self):
                self.cfg['jobs']['builder']['side'] = 'primary'
                self.gh.add_issue(1, CARD)
                self.gh.land_spec(1)
                held = {'side': 'primary', 'why': 'usage limit', 'until': '2999-01-01T00:00:00Z'}  # the moved side
                self.gh.comment(1, runner.state_body({'side_wait': held}))
                world = World(self.gh)
                out = runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=no_gate)
                seen.update(ran=world.ran, out=out)

        case = Case()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.runTest()
        self.assertEqual(seen['ran'], [])
        self.assertTrue(any('usage limit' in x for x in seen['out']), seen['out'])


class Launch(unittest.TestCase):
    def setUp(self):
        self.c = cfg(builder={'model': 'sonnet'}, risky_builder={'model': 'opus'})
        self.root = Path(tempfile.mkdtemp())

    def launched(self, task):
        seen = {}

        def for_model(m):
            seen['model'] = dict(m)
            raise FactoryError('stop here')

        with mock.patch.object(agents.adapters, 'for_model', for_model):
            with self.assertRaises(FactoryError):
                agents.launch(self.c, 'builder', 'text', self.root, self.root / 'logs', task=task)
        return seen['model']

    def test_launch_gives_the_adapter_the_risky_builders_model_for_a_risky_task(self):
        self.assertEqual(self.launched({'paths': ['src/**'], 'kind': 'behaviour'})['model'], 'sonnet')
        self.assertEqual(self.launched({'paths': ['src/**'], 'kind': 'behaviour', 'risky': True})['model'], 'opus')


class Refusals(unittest.TestCase):
    def problems(self, **jobs):
        c = cfg()
        c['jobs'] = dict(c['jobs'], **jobs)
        return config_problems(c)

    def test_a_job_that_names_an_unknown_side_is_refused(self):
        out = self.problems(builder={'side': 'tertiary'})
        self.assertTrue(any('jobs.builder' in p and 'tertiary' in p for p in out), out)

    def test_an_unknown_job_and_a_model_that_is_not_text_are_refused(self):
        self.assertTrue(any('jobs.cook' in p for p in self.problems(cook={'side': 'primary'})))
        self.assertTrue(any('jobs.builder.model' in p for p in self.problems(builder={'model': 5})))

    def test_the_default_table_is_accepted(self):
        self.assertFalse([p for p in self.problems() if 'jobs' in p])


class Doctor(unittest.TestCase):
    def test_it_shows_one_line_per_job_and_a_missing_tool_is_a_note_because_it_is_reported_once_elsewhere(self):
        c = cfg(builder={'model': 'sonnet'})
        c['models']['primary']['command'] = ['definitely-not-installed-tool']
        c['models']['secondary']['command'] = ['sh', '-c', 'true']
        lines = []
        bad = setup.job_lines(c, lines.append)
        jobs = [x for x in lines if 'job' in x.split()[:4]]
        self.assertEqual(len(jobs), 6)
        self.assertTrue(any('job builder: secondary' in x and 'model sonnet' in x for x in lines), lines)
        self.assertEqual(bad, 0)  # the missing primary tool is one problem, said by the model check
        self.assertFalse([x for x in lines if x.startswith('PROBLEM')], lines)
        self.assertTrue(any('job reviewer' in x and 'waits for its model tool' in x for x in lines), lines)

    def test_the_default_table_has_the_six_jobs(self):
        self.assertEqual(
            sorted(DEFAULTS['jobs']), ['builder', 'checker', 'planner', 'reviewer', 'risky_builder', 'spec_writer']
        )


if __name__ == '__main__':
    unittest.main()
