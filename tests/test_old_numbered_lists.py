"""A project's own numbered lists in its old documents are not the factory's requirements: no percentage before a
plan exists, and the ids of different documents are never merged into one set (or with the kit's own R-1)."""

import copy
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


class OldNumberedLists(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg, self.gh = dict(copy.deepcopy(CFG), project='existing'), FakeGitHub()
        plan.use_id_pattern('')  # the ids of the kit, whatever an earlier test left set
        self.gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        commit(self.root, 'docs/STATUS.md', '# Status\n- R-1: the export (done)\n- R-2: the import\n', 1_700_000_001)
        commit(self.root, 'docs/OLD.md', '# Old\n- R-1: reports\n- R-3: printing\n', 1_700_000_002)

    def page_body(self):
        adopt.run(self.root, self.cfg, self.gh, out=lambda *_: None)
        commit(self.root, adopt.AS_IS, (self.root / adopt.AS_IS).read_text(), 1_700_000_010)
        return page.compute(self.root, self.cfg, self.gh, readings={'failing': [], 'ok': True})[0]

    def test_before_a_plan_exists_the_page_shows_no_percentage_of_requirements(self):
        body = self.page_body()
        self.assertNotIn('requirements with a landed task', body)

    def test_the_ids_of_two_documents_are_kept_apart_in_the_record(self):
        self.page_body()
        listed = json.loads((self.root / adopt.AS_IS).read_text())['requirements']
        self.assertEqual(
            sorted((r['doc'], r['id']) for r in listed),
            [('docs/OLD.md', 'R-1'), ('docs/OLD.md', 'R-3'), ('docs/STATUS.md', 'R-1'), ('docs/STATUS.md', 'R-2')],
        )

    def with_a_plan(self):
        commit(self.root, 'docs/program/PRD.md', prd_with('- R-1: schedule an export\n'), 1_700_000_003)
        commit(self.root, 'docs/plan/wave-1.json', wave([task('A', ['R-1'])], ['R-1']), 1_700_000_004)

    def test_with_no_id_pattern_the_old_lists_never_enter_the_percentage_even_when_a_plan_exists(self):
        self.with_a_plan()
        body = self.page_body()
        self.assertIn('0/1 requirements with a landed task', body)  # the plan's R-1 only

    def test_with_the_owners_id_pattern_each_old_list_item_counts_by_its_document_and_none_collides_with_the_plans(
        self,
    ):
        self.addCleanup(plan.use_id_pattern, '')
        plan.use_id_pattern(r'R-\d+')
        self.cfg['id_pattern'] = r'R-\d+'
        self.with_a_plan()
        body = self.page_body()
        self.assertIn(
            '1/5 requirements with a landed task', body
        )  # the plan's R-1 and four old items, one served before


if __name__ == '__main__':
    unittest.main()
