"""Three gaps of the extra round: `factory task-lint` reads the same design rules as the merge job; an open question
under a heading Markdown draws another way (underlined, or indented a little) is still an open question; and a setting
that is Infinity (`1e999` reads as Infinity) is refused where every other wrong setting is."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from sfk import common, plan, tasks


def project(settings):
    root = Path(tempfile.mkdtemp())
    (root / '.factory').mkdir()
    (root / '.factory' / 'config.json').write_text(json.dumps(dict({'repo': 'acme/widgets'}, **settings)))
    folder = root / 'docs' / 'tasks' / '7'
    folder.mkdir(parents=True)
    manifest = {'id': '7', 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true', 'risk': []}
    (folder / 'task.json').write_text(json.dumps(manifest))
    names = ''.join('- src/f%d.py\n' % i for i in range(15))
    (folder / 'contract.md').write_text('# Task\n\n## Design\n\n### Changes\n' + names)
    return root, folder


def task_lint(root, folder):
    import factory

    said, old = io.StringIO(), os.getcwd()
    os.chdir(tempfile.mkdtemp())
    try:
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), contextlib.redirect_stdout(said):
            code = factory.main(['task-lint', str(folder)])
    finally:
        os.chdir(old)
    return code, said.getvalue()


class TaskLintReadsTheDesignRulesTheMergeJobReads(unittest.TestCase):
    def test_a_list_of_fifteen_names_passes_where_the_project_allows_twenty_and_fails_where_it_allows_ten(self):
        root, folder = project({'design_lines': 20})
        self.assertEqual(task_lint(root, folder)[0], 0)
        root, folder = project({})
        code, said = task_lint(root, folder)
        self.assertEqual(code, 1, said)
        self.assertIn('at most 10', said)

    def test_the_design_part_is_not_judged_where_the_project_turns_it_off(self):
        root, folder = project({'spec_design': 'off'})
        self.assertEqual(task_lint(root, folder)[0], 0)

    def test_both_read_the_one_rule(self):
        self.assertEqual(tasks.design_rules({}), (True, 10))
        self.assertEqual(tasks.design_rules({'spec_design': 'off', 'design_lines': 3}), (False, 3))


class AnOpenQuestionUnderAnyHeading(unittest.TestCase):
    def found(self, text):
        return [x.split(': ', 1)[1] for x in plan.open_questions('p.md', text)]

    def test_under_a_hash_heading_it_is_found_as_before(self):
        self.assertEqual(self.found('## Open questions\n\nWhich database?\n'), ['open question: Which database?'])

    def test_under_a_heading_indented_a_little_it_is_found(self):
        self.assertEqual(self.found('  ## Open questions\n\nWhich database?\n'), ['open question: Which database?'])

    def test_under_an_underlined_heading_it_is_found(self):
        for mark in ('=====', '-----'):
            with self.subTest(mark=mark):
                text = 'Open questions\n%s\n\nWhich database?\n' % mark
                self.assertEqual(self.found(text), ['open question: Which database?'])

    def test_none_is_still_no_question_and_the_next_heading_ends_the_section(self):
        self.assertEqual(self.found('Open questions\n---\n\nNone\n'), [])
        self.assertEqual(self.found('Open questions\n---\nNone\n\nNotes\n=====\nAny text\n'), [])


class ASettingThatIsInfinityIsRefused(unittest.TestCase):
    def problems(self, **over):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg['repo'] = 'acme/widgets'
        cfg.update(over)
        return common.config_problems(cfg)

    def test_one_e_nine_nine_nine_reads_as_infinity_and_is_named(self):
        value = json.loads('{"runner_interval_seconds": 1e999}')['runner_interval_seconds']
        self.assertEqual(value, float('inf'))
        self.assertIn(
            'runner_interval_seconds is Infinity or not a number',
            ' '.join(self.problems(runner_interval_seconds=value)),
        )

    def test_a_finite_number_passes_and_not_a_number_is_refused_too(self):
        self.assertNotIn('Infinity', ' '.join(self.problems(runner_interval_seconds=30.5)))
        self.assertIn('runner_interval_seconds', ' '.join(self.problems(runner_interval_seconds=float('nan'))))


if __name__ == '__main__':
    unittest.main()
