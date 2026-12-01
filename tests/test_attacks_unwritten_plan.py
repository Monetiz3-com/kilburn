"""W14 AD23: a plan that is still the template set-up wrote is an item for the owner, with the next step."""

import unittest
from pathlib import Path

import _paths  # noqa: F401

from reporting import queuewords

from repo_helpers import Project
from sfk import page

TEMPLATES = Path(__file__).resolve().parent.parent / 'templates' / 'plan'


def project(filled):
    files = {
        'docs/plan/requirement.md': (TEMPLATES / 'requirement.md').read_text(),
        'docs/plan/prd.md': (TEMPLATES / 'prd.md').read_text(),
        'docs/plan/wave-1.json': (TEMPLATES / 'wave-1.json').read_text(),
    }
    if filled:
        files = {'docs/plan/requirement.md': '# Requirement\n\nExport as CSV.\n\n## Open questions\n- None.\n'}
    p = Project({'page_issue': 90}, files=files)
    p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
    return p


class AnUnwrittenPlanIsTheOwnersItem(unittest.TestCase):
    def owner_section(self, p):
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        return body.split('## Waiting for the owner')[1].split('##')[0], body

    def test_the_template_is_an_item_waiting_for_the_owner_with_the_next_step(self):
        owner, body = self.owner_section(project(False))
        self.assertIn('The plan is not written yet', owner)
        self.assertIn('Tell the planning agent', owner)
        self.assertNotIn('cannot be used', body)  # not also a refusal

    def test_a_written_plan_is_not_flagged(self):
        owner, _ = self.owner_section(project(True))
        self.assertNotIn('not written yet', owner)

    def test_the_queue_does_not_also_call_it_a_refusal(self):
        p = project(False)
        self.assertEqual(queuewords.refusals(p.root, p.cfg()), [])


if __name__ == '__main__':
    unittest.main()
