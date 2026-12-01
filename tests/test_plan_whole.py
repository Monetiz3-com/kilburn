"""G8: the plan covers the whole product: every requirement is served, or is later with a reason; each task says what
it must not change, how it is undone and its size; the plan names its architecture, services and README."""

import json
import os
import unittest
from unittest import mock

from test_page import PAGE, commit
from test_plan import PRD, plan_dir, task, wave

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page, plan


def prd_with(reqs, later='None.\n'):
    return (
        '# Master PRD\n\n## Requirements\n<!-- factory-requirements:begin -->\n%s<!-- factory-requirements:end -->\n\n'
        '## Architecture\nA command line tool that writes the export.\n\n'
        '## Outside services\nNone.\n\n## Later\n%s\n## Open questions\nNone.\n' % (reqs, later)
    )


R12 = '- R-1: a user can export a report as CSV\n- R-2: an export of 10,000 rows finishes in 5 seconds\n'
R123 = R12 + '- R-3: a user can schedule an export\n'
ONE = wave([task('A')], ['R-1'])


class Whole(unittest.TestCase):
    def problems(self, files, **kw):
        return plan.check(plan_dir(**files), **kw)

    def test_a_requirement_no_task_serves_is_refused_with_its_id(self):
        out = self.problems({plan.PRD: prd_with(R123)})
        self.assertTrue(any('R-3' in x and 'has no task' in x for x in out), out)

    def test_a_requirement_on_the_later_list_with_a_reason_is_not_refused(self):
        prd = prd_with(R123, '- R-3: waits for the scheduler of the next wave\n')
        self.assertEqual(self.problems({plan.PRD: prd}), [])

    def test_a_later_requirement_with_no_reason_is_refused(self):
        out = self.problems({plan.PRD: prd_with(R123, '- R-3:\n')})
        self.assertTrue(any('R-3' in x and 'no reason' in x for x in out), out)

    def test_a_later_line_naming_an_unknown_requirement_is_refused(self):
        out = self.problems({plan.PRD: prd_with(R12, '- R-9: why not\n')})
        self.assertTrue(any('R-9' in x and 'unknown' in x for x in out), out)

    def test_a_retired_requirement_needs_no_task(self):
        prd = prd_with(R12 + '- R-3 (retired): no longer wanted\n')
        self.assertEqual(self.problems({plan.PRD: prd}), [])

    def test_the_first_wave_of_a_new_project_holds_one_task(self):
        out = self.problems({}, project='new')
        self.assertTrue(any('first wave' in x and 'one task' in x for x in out), out)
        prd = prd_with(R12, '- R-2: after the first task\n')
        self.assertEqual(self.problems({plan.PRD: prd, 'docs/plan/wave-1.json': ONE}, project='new'), [])
        self.assertEqual(self.problems({}, project='existing'), [])

    def test_a_task_with_no_undo_or_no_must_not_or_no_size_is_refused(self):
        for field, word in (('undo', 'undone'), ('must_not', 'must not'), ('size', 'size')):
            t = task('A')
            del t[field]
            out = self.problems({'docs/plan/wave-1.json': wave([t, task('B', ['R-2'])])})
            self.assertTrue(any('task A' in x and word in x for x in out), (field, out))

    def test_a_task_above_the_size_limit_is_refused(self):
        out = self.problems({'docs/plan/wave-1.json': wave([task('A', size=900), task('B', ['R-2'])])})
        self.assertTrue(any('task A' in x and '900' in x and '400' in x for x in out), out)
        self.assertEqual(
            self.problems(
                {'docs/plan/wave-1.json': wave([task('A', size=900), task('B', ['R-2'])])}, max_task_lines=1000
            ),
            [],
        )

    def test_the_plan_names_its_architecture_services_and_readme(self):
        for heading in ('Architecture', 'Outside services'):
            prd = PRD.replace('## ' + heading, '## Something else')
            out = self.problems({plan.PRD: prd})
            self.assertTrue(any(heading.lower() in x.lower() and 'missing or empty' in x for x in out), (heading, out))
        out = self.problems({'README.md': '# Reports\n'})
        self.assertTrue(any('README.md' in x and 'nothing about the product' in x for x in out), out)
        out = self.problems(
            {'README.md': '# Reports\n\n<!-- factory-owner:begin -->\n## For the owner\n<!-- factory-owner:end -->\n'}
        )
        self.assertTrue(any('README.md' in x for x in out), out)

    def test_the_first_wave_is_the_first_one_the_queue_reads_and_every_wave_file_names_its_number(self):
        two = wave([task('A'), task('B', ['R-2'])])
        for label, text in (
            ('no key', two.replace('"wave": 1,', '')),
            ('a string', two.replace('"wave": 1', '"wave": "1"')),
        ):
            out = self.problems({'docs/plan/wave-1.json': text}, project='new')
            self.assertTrue(any('"wave"' in x and 'whole number' in x for x in out), (label, out))
        one = wave([task('A')], ['R-1'])
        files = {
            plan.PRD: prd_with(R12, '- R-2: after the first task\n'),
            'docs/plan/wave-10.json': one.replace('"wave": 1', '"wave": 10'),
            'docs/plan/wave-2.json': wave([task('B', ['R-2']), task('C', ['R-2'])]).replace('"wave": 1', '"wave": 2'),
        }
        root = plan_dir(**files)
        (root / 'docs/plan/wave-1.json').unlink()
        out = plan.check(root, project='new')
        # the queue reads wave-2 before wave-10: that is the first wave, and it holds two tasks
        self.assertTrue(any('wave-2.json' in x and 'first wave' in x for x in out), out)
        self.assertFalse(any('wave-10.json' in x and 'first wave' in x for x in out), out)

    def test_a_wave_file_whose_name_and_wave_number_disagree_is_refused(self):
        out = self.problems(
            {'docs/plan/wave-1.json': wave([task('A'), task('B', ['R-2'])]).replace('"wave": 1', '"wave": 2')}
        )
        self.assertTrue(any('wave-1.json' in x and 'file name says 1' in x for x in out), out)

    def test_the_templates_name_the_new_sections(self):
        from pathlib import Path

        text = (Path(__file__).resolve().parent.parent / 'templates' / 'plan' / 'prd.md').read_text()
        for heading in ('## Architecture', '## Outside services', '## Later'):
            self.assertIn(heading, text)


class Progress(unittest.TestCase):
    """The page counts requirements with a landed task over requirements that are not retired."""

    def test_with_one_of_three_requirements_landed_the_page_says_one_of_three(self):
        tmp, root = repo_with_origin()
        waves = wave([task('A', ['R-1']), task('B', ['R-2']), task('C', ['R-3'])], ['R-1', 'R-2', 'R-3'])
        prd = prd_with(R123)
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        commit(root, plan.PRD, prd, 1_700_000_001)
        commit(root, 'docs/plan/wave-1.json', waves, 1_700_000_002)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        gh.add_issue(1, '## Goal\nx\n\n## Acceptance\n- y\n\nWave task: wave-1/A\n', title='Export')
        from test_page import land

        commit(root, 'docs/tasks/1/task.json', '{}', 1_700_000_003)  # the task was planned
        land(root, '1')
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            body, data = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        self.assertIn('1/3 requirements with a landed task', body)


class PartlyServed(unittest.TestCase):
    def test_a_requirement_counts_only_when_every_task_serving_it_has_landed(self):
        tmp, root = repo_with_origin()
        waves = wave([task('A', ['R-1']), task('B', ['R-1']), task('C', ['R-2'])], ['R-1', 'R-2'])
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        commit(root, plan.PRD, prd_with(R12), 1_700_000_001)
        commit(root, 'docs/plan/wave-1.json', waves, 1_700_000_002)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        gh.add_issue(1, '## Goal\nx\n\n## Acceptance\n- y\n\nWave task: wave-1/A\n', title='A')
        from test_page import land

        commit(root, 'docs/tasks/1/task.json', '{}', 1_700_000_003)  # the task was planned
        land(root, '1')  # task A landed; task B (the other task that serves R-1) has no card yet
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            body, data = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        self.assertIn('0/2 requirements with a landed task', body)
        self.assertIn('1 partly', body)


if __name__ == '__main__':
    unittest.main()
