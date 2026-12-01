"""A pull request by a builder states what remains unproven, in one section, and the page shows it beside
the card. The build skill asks for it, and the check refuses a pull request without the section."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_page
from test_page import CARD, commit

from repo_helpers import Project, manifest
from sfk import agents, page


class TheMergeJobsCheck(unittest.TestCase):
    def pr(self, body):
        p = Project(files=manifest('T1', ['src/**'], 'true'))
        p.pr('T1', {'src/x.txt': 'x'}, body=body)
        return p.run()[0][0]

    def test_a_build_with_no_unproven_section_is_refused_and_told_how_to_write_it(self):
        out = self.pr('Change.\n\nTask: T1\n')
        self.assertIn('Unproven:', out)
        self.assertNotIn('merged', out)

    def test_an_empty_section_is_no_section(self):
        self.assertIn('Unproven:', self.pr('Change.\n\nTask: T1\n\nUnproven:\n'))

    def test_a_build_that_states_it_is_graded_as_before(self):
        out = self.pr('Change.\n\nTask: T1\n\nUnproven: the export of a very large file was not tried.\n')
        self.assertNotIn('Unproven:', out)

    def test_a_spec_a_plan_and_a_lessons_change_need_none(self):
        p = Project()
        p.pr('T5.s', {'docs/tasks/T5/contract.md': 'x\n'}, body='Task: T5.s\n')
        self.assertNotIn('Unproven:', p.run()[0][0])


class TheBuilderIsAsked(unittest.TestCase):
    def test_the_builders_prompt_asks_for_the_section_in_the_pull_request_body(self):
        from fake import CFG

        text = agents.prompt('builder', CFG, {'number': 3, 'title': 't', 'body': 'b'}, {})
        self.assertIn('Unproven:', text)

    def test_the_build_skill_asks_for_it(self):
        from pathlib import Path

        skill = (Path(agents.__file__).resolve().parent.parent.parent / 'skills' / 'flow' / 'build.md').read_text()
        self.assertIn('Unproven:', skill)


class ThePageShowsIt(unittest.TestCase):
    setUp, body = test_page.Page.setUp, test_page.Page.body
    post = test_page.Page.post

    def test_the_card_shows_what_its_pull_request_says_is_unproven(self):
        import json

        commit(
            self.root,
            'docs/tasks/1/task.json',
            json.dumps(
                {'id': '1', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true', 'risk': [], 'depends': []}
            ),
            1_700_000_101,
        )
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review'), title='Card 1')
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1, head='1' * 40)
        pr['body'] = 'Task: 1\n\nUnproven: a file of a million rows was not tried.\n'
        _, data = page.compute(self.root, self.cfg, self.gh, readings=test_page.CLEAN)
        self.assertEqual(data['cards'][0]['unproven'], 'a file of a million rows was not tried.')
        self.assertIn('Unproven: a file of a million rows was not tried.', self.body())


if __name__ == '__main__':
    unittest.main()
