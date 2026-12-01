"""AD39: at adoption the project's own requirements (by its own ids) are listed in the plan folder, each marked served
before adoption or open, and the page's progress counts them. Nothing here runs in a real account."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_page import PAGE, commit
from test_plan import task, wave
from test_plan_whole import prd_with

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page, plan


class ExistingRequirements(unittest.TestCase):
    def project(self):
        tmp, root = repo_with_origin()
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE, 'id_pattern': r'PRJ-\d+'}), 1_700_000_000)
        commit(
            root,
            'docs/STATUS.md',
            '# Status\n- PRJ-1: the export (done)\n- PRJ-2: the import\n- PRJ-3: [x] reports\n',
            1_700_000_001,
        )
        commit(root, plan.PRD, prd_with('- PRJ-20: schedule an export\n'), 1_700_000_002)
        commit(root, 'docs/plan/wave-1.json', wave([task('A', ['PRJ-20'])], ['PRJ-20']), 1_700_000_003)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing', id_pattern=r'PRJ-\d+')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        self.addCleanup(plan.use_id_pattern, '')
        plan.use_id_pattern(cfg['id_pattern'])
        return root, gh, cfg

    def test_adopt_lists_the_projects_own_requirements_marked_served_or_open(self):
        root, gh, cfg = self.project()
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=lambda *_: None)
        listed = json.loads((root / adopt.AS_IS).read_text())['requirements']
        self.assertEqual([(r['id'], r['served']) for r in listed], [('PRJ-1', True), ('PRJ-2', False), ('PRJ-3', True)])

    def test_progress_counts_them_so_a_project_with_older_requirements_is_not_one_of_one(self):
        root, gh, cfg = self.project()
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=lambda *_: None)
            commit(
                root, adopt.AS_IS, (root / adopt.AS_IS).read_text(), 1_700_000_010
            )  # it reaches main like any plan file
            body, data = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        self.assertIn(
            '2/4 requirements with a landed task', body
        )  # two served before adoption, of PRJ-1, PRJ-2, PRJ-3 and PRJ-20


class OnlyAStatusPositionCounts(unittest.TestCase):
    def test_a_status_word_inside_the_sentence_does_not_make_a_requirement_served(self):
        tmp, root = repo_with_origin()
        commit(root, '.factory/config.json', json.dumps({'page_issue': PAGE, 'id_pattern': r'PRJ-\d+'}), 1_700_000_000)
        commit(
            root,
            'docs/STATUS.md',
            '# Status\n- PRJ-1: users can mark a task as done\n- PRJ-2: complete checkout flow\n'
            '- PRJ-3: the importer is implemented in a later phase\n- PRJ-4: shipped orders list\n'
            '- PRJ-5: the export (done)\n- PRJ-6: [x] reports\n| PRJ-7 | the sync | shipped |\n',
            1_700_000_001,
        )
        commit(
            root, plan.PRD, prd_with('- PRJ-20: schedule an export\n'), 1_700_000_002
        )  # the plan: a percentage only then
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing', id_pattern=r'PRJ-\d+')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        self.addCleanup(plan.use_id_pattern, '')
        plan.use_id_pattern(cfg['id_pattern'])
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=lambda *_: None)
            commit(root, adopt.AS_IS, (root / adopt.AS_IS).read_text(), 1_700_000_010)
            listed = {r['id']: r['served'] for r in json.loads((root / adopt.AS_IS).read_text())['requirements']}
            body, _ = page.compute(root, cfg, gh, readings={'failing': [], 'ok': True})
        self.assertEqual([k for k, v in listed.items() if v], ['PRJ-5', 'PRJ-6', 'PRJ-7'])
        self.assertIn("3/8 requirements with a landed task (or, before adoption, the documents' own word)", body)


if __name__ == '__main__':
    unittest.main()
