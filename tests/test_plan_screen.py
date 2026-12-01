"""The one screen an owner reads before approving a plan: computed from the plan pull request's own files at its exact
head, shown on the page (the issue body, page.json and index.html) for a plan card that waits for approval."""

import copy
import json
import os
import unittest
from unittest import mock

import test_plan_card
from reporting import pagerender

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import page, runner

PRD = """# Master PRD

## Requirements
<!-- factory-requirements:begin -->
- R-1: Users can export a report
- R-2: Users can share a report by link
- R-3 (retired): Old thing
<!-- factory-requirements:end -->

## Architecture
One small service.

## Outside services
None.

## Monthly cost
- hosting: about 20 dollars

## Needed from you
- a domain name: by 2030-02-01

## Later
- R-2: waits until sign-in exists

## Open questions
None.
"""
REQUIREMENT = (
    '# Requirement\n\nA report tool.\n\n## Decisions made\n- Assumption: reports stay under 10 MB (the owner)\n'
)
PAGE = 7


class Screen(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Page')
        write(self.root, {'.factory/config.json': {'page_issue': PAGE}})
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-q', '-m', 'rules')
        git_(self.root, 'push', '-q', 'origin', 'main')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def plan_pr(self, prd=PRD, requirement=REQUIREMENT, more=None):
        """What `factory plan open` leaves: the plan files on task/1.p, and a card and pull request for them."""
        git_(self.root, 'checkout', '-q', '-b', 'task/1.p')
        write(self.root, dict({'docs/program/PRD.md': prd, 'docs/plan/requirement.md': requirement}, **(more or {})))
        head = commit_all(self.root, 'plan')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:refs/heads/task/1.p')
        git_(self.root, 'checkout', '-q', 'main')
        self.gh.add_issue(1, test_plan_card.CARD, labels=[self.cfg['label'], 'plan'], title='Plan: PRD')
        pr = self.gh.open_pr(1, author='runner-person', body='Task: 1.p\n\nPart of #1\n', head=head)
        pr['head']['ref'] = 'task/1.p'
        self.gh.set_checks(head)
        return pr

    def reach_owner(self):
        pr = self.plan_pr()
        world = test_plan_card.Checker(self.gh)
        with mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None):
            for _ in range(3):
                runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')
        return pr

    def data(self):
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        return data

    def test_a_plan_waiting_for_approval_shows_one_screen_of_five_parts_from_its_own_files(self):
        pr = self.reach_owner()
        item = next(i for i in self.data()['waiting'] if i['version'] == pr['head']['sha'])
        screen = dict(item['screen'])
        self.assertEqual(
            list(screen),
            ['What you get', 'What you do not get', 'Monthly cost', 'Assumed for you', 'Needed from you, and by when'],
        )
        self.assertEqual(screen['What you get'], ['R-1 Users can export a report'])  # R-2 waits: said once, below
        self.assertEqual(screen['What you do not get'], ['R-2: waits until sign-in exists'])
        self.assertEqual(screen['Monthly cost'], ['- hosting: about 20 dollars'])
        self.assertEqual(screen['Assumed for you'], ['Assumption: reports stay under 10 MB (the owner)'])
        self.assertEqual(screen['Needed from you, and by when'], ['- a domain name: by 2030-02-01'])

    def test_the_issue_page_the_json_and_the_html_all_carry_it(self):
        self.reach_owner()
        body, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertIn('## Plan #1, waiting for your approval', body)
        self.assertIn('R-1 Users can export a report', body)
        self.assertIn('R-2: waits until sign-in exists', body)
        html = pagerender.render_html(data, dict(self.cfg, approve_url='https://x.example/approve'))
        self.assertIn('What you do not get', html)
        self.assertIn('a domain name: by 2030-02-01', html)
        shown = json.loads(json.dumps(pagerender.published(data)))
        self.assertIn('R-1 Users can export a report', json.dumps(shown['waiting']))

    def test_what_the_plan_leaves_out_is_said_so_not_left_blank(self):
        prd = PRD.replace('## Monthly cost\n- hosting: about 20 dollars\n\n', '').replace(
            '## Needed from you\n- a domain name: by 2030-02-01\n\n', ''
        )
        self.plan_pr(prd=prd, requirement='# Requirement\n')
        world = test_plan_card.Checker(self.gh)
        for _ in range(3):
            runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        screen = dict(next(i for i in self.data()['waiting'] if i.get('screen'))['screen'])
        self.assertEqual(screen['Monthly cost'], ['no cost stated in the plan'])
        self.assertEqual(screen['Assumed for you'], ['nothing was assumed'])
        self.assertEqual(screen['Needed from you, and by when'], ['nothing is listed'])

    def test_a_plan_with_a_trace_tells_the_owner_what_is_traced_and_what_is_new(self):
        prd = PRD.replace(
            'R-1: Users can export a report', 'R-1: Users can export a report (spec: docs/functional/a.md)'
        )
        trace = {
            'R-1': {'touches': [{'path': 'app.py', 'quote': 'def export_report(rows):'}]},
            'R-2': {'nothing_exists': 'share, link'},
        }
        self.plan_pr(prd=prd, more={'docs/plan/trace.json': trace})
        world = test_plan_card.Checker(self.gh)
        for _ in range(3):
            runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        got = dict(next(i for i in self.data()['waiting'] if i.get('screen'))['screen'])['Traced to the code']
        self.assertIn('1 of 2 requirements are traced to code that exists, each with a line copied from it', got)
        self.assertIn('1 are new, and the plan says no code exists for them yet (R-2)', got)
        self.assertTrue(any(x.startswith('R-1: app.py: def export') for x in got), got)

    def test_a_partly_traced_requirement_is_shown_as_partly_and_not_counted_as_traced(self):
        prd = PRD.replace(
            'R-1: Users can export a report', 'R-1: Users can export a report (spec: docs/functional/a.md)'
        )
        trace = {
            'R-1': {'touches': [{'path': 'app.py', 'quote': 'def export_report(rows):'}], 'missing': 'the CSV header'},
            'R-2': {'nothing_exists': 'share, link'},
        }
        self.plan_pr(prd=prd, more={'docs/plan/trace.json': trace})
        world = test_plan_card.Checker(self.gh)
        for _ in range(3):
            runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        got = dict(next(i for i in self.data()['waiting'] if i.get('screen'))['screen'])['Traced to the code']
        self.assertIn('0 of 2 requirements are traced to code that exists, each with a line copied from it', got)
        self.assertTrue(any('R-1 is partly there: app.py exists and the CSV header is missing' in x for x in got), got)

    def test_a_section_is_cut_to_one_screen(self):
        many = ''.join('- R-%d: thing %d\n' % (i, i) for i in range(1, 12))
        self.plan_pr(
            prd=PRD.replace('- R-1: Users can export a report\n- R-2: Users can share a report by link\n', many)
        )
        world = test_plan_card.Checker(self.gh)
        for _ in range(3):
            runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=test_plan_card.no_gate)
        got = dict(next(i for i in self.data()['waiting'] if i.get('screen'))['screen'])['What you get']
        self.assertEqual(len(got), 7)
        self.assertEqual(got[-1], 'and 4 more')  # eleven, and R-2 waits (it is said under what you do not get)

    def test_a_card_that_is_not_a_plan_has_no_screen(self):
        self.gh.add_issue(3, test_plan_card.CARD, labels=['factory', 'stage/human'], title='Not a plan')
        self.assertFalse(any(i.get('screen') for i in self.data()['waiting']))


if __name__ == '__main__':
    unittest.main()
