"""Three gaps the half-built walk found: the factory's own plan lands while main's protection waits for the cut-over; an
approved change is said to land after the cut-over even while observing; and the cut-over's last step opens the settings
pull request that finishes it. Nothing here runs in a real account."""

import json
import unittest

import test_cutover
import test_w14_adopt as ta
from adoption import cutover

from fake import FakeGitHub
from sfk import page


class Gaps(ta.AD11TheFactorysOwnFilesLandDuringAdoption):
    def test_the_factorys_own_plan_lands_though_main_protection_is_incomplete_while_the_old_process_lands(self):
        p, tm = self.adopting()
        p.gh.protected = False  # the old project's protection: `protect` waits for the cut-over
        pr = self.opened(p, p.pr('1.p', tm.PlanAndLessonsPRs.PLAN))
        p.gh.review(pr, 'bot-review', 'APPROVED', tm.PlanAndLessonsPRs.CHECK)
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 1.p', p.run()[0][0])

    def test_an_approved_change_is_said_to_land_after_the_cut_over_while_observing_too(self):
        p, _ = self.adopting()  # adoption: observe, lander: old
        pr = self.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        p.run()
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(
            any('approved change ready; lands after the cut-over' in x for x in data['first']), data['first']
        )
        self.assertEqual(p.gh.merges, [])

    def test_an_approval_that_comes_after_the_change_was_observed_is_still_said(self):
        p, _ = self.adopting()
        pr = self.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.run()  # observed first, before the owner has pressed anything
        p.gh.review(pr, 'the-owner', 'APPROVED', '')  # the owner approves the observed change
        p.run()
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertTrue(
            any('approved change ready; lands after the cut-over' in x for x in data['first']), data['first']
        )
        self.assertEqual(p.gh.merges, [])


class LastStep(test_cutover.Cutover):
    def test_the_last_step_opens_the_settings_pull_request_that_finishes_it(self):
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: self.full_protection()
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS) - 2)]})
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main']['.factory/config.json'] = json.dumps({'repo': 'acme/widgets', 'lander': 'old'})
        cutover.run(self.gh, self.cfg, self.root, out=self.lines.append, builder=builder)
        (opened,) = builder.created_prs
        saved = json.loads(builder.pushed[opened['head']]['.factory/config.json'])
        self.assertEqual((saved['lander'], saved['adoption']), ('factory', 'enforce'))

    def builder(self):
        builder = FakeGitHub(login='bot-build')
        builder.create_branch('main', 'x')
        builder.pushed['main']['.factory/config.json'] = json.dumps({'repo': 'acme/widgets'})
        return builder

    def test_the_page_names_the_settings_change_to_merge_as_the_next_step(self):
        self.on_main(lander='old', approval_source='records', approval_store='/var/factory/records')
        self.gh.protection = lambda branch: self.full_protection()
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS) - 2)]})
        pr = self.gh.open_pr(8, author='bot-build')
        pr['head']['ref'] = 'factory/setup'
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        (line,) = [x for x in data['first'] if x.startswith('The cut-over is at step 7 of')]
        self.assertIn('the owner: merge the settings change #108', line)

    def test_going_back_after_a_finished_cut_over_opens_the_reverse_settings_change_and_the_page_names_it(self):
        self.on_main(lander='factory', approval_source='records', approval_store='/var/factory/records')
        cutover.save(self.gh, self.cfg, self.root, {'done': [{'step': i + 1} for i in range(len(cutover.STEPS))]})
        builder = self.builder()
        cutover.back(self.gh, self.cfg, self.root, out=self.lines.append, builder=builder)
        (opened,) = builder.created_prs
        saved = json.loads(builder.pushed[opened['head']]['.factory/config.json'])
        self.assertEqual((saved['lander'], saved['adoption']), ('old', 'observe'))
        pr = self.gh.open_pr(8, author='bot-build')
        pr['head']['ref'] = 'factory/setup'
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('still lands: merge the settings change #108' in x for x in data['first']), data['first'])


CASES = (Gaps, LastStep)
for _case in CASES:
    _case.__slow__ = False


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for case in CASES:
        suite.addTests(case(n) for n in vars(case) if n.startswith('test_'))
    return suite


if __name__ == '__main__':
    unittest.main()
