"""A head the checks failed on and that they now pass is not a failed head: the newest result of the same checks
decides, and nothing is re-run on it. A head that failed for another reason (a reviewer asked for changes) stays so."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG, FakeGitHub
from sfk import flow, runner

CARD = '## Goal\ng\n\n## Acceptance\n- a\n\nPaths it may change: `src/x.py`\n'


class AHeadWhoseChecksPassedAfterFailing(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/build'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1)
        self.sha = self.pr['head']['sha']

    def decide(self, **state):
        self.gh.say(1, self.gh.login(), runner.state_body(dict(state, ledger=1)))
        return flow.decide(flow.facts(self.gh, CFG, self.gh.issue(1), self.gh.me, None), CFG)

    def fail_then(self, later):
        self.gh.set_checks(self.sha)
        self.gh.post_status(self.sha, 'factory/test', 'failure', 'tests failed')
        if later:
            self.gh.post_status(self.sha, 'factory/test', 'success', 'passed')  # the same check, run again

    def test_the_failed_head_is_the_builders_to_redo_while_the_checks_still_fail(self):
        self.fail_then(False)
        d = self.decide(failed_head=self.sha, failed_by='checks')
        self.assertEqual((d['stage'], d.get('run')), ('build', 'builder'))

    def test_the_same_head_goes_on_to_the_gate_once_its_checks_pass_and_the_builder_is_not_run(self):
        self.fail_then(True)
        d = self.decide(failed_head=self.sha, failed_by='checks')
        self.assertEqual((d['stage'], d.get('run')), ('gate', None))

    def test_a_head_a_reviewer_asked_changes_on_stays_failed_whatever_its_checks_say(self):
        self.fail_then(True)
        d = self.decide(failed_head=self.sha, failed_by='review')
        self.assertEqual((d['stage'], d.get('run')), ('build', 'builder'))

    def test_the_decision_that_marks_a_head_failed_says_why_it_did(self):
        gh = FakeGitHub()
        gh.add_issue(1, CARD, labels=('factory', 'stage/gate'))
        gh.land_spec(1)
        sha = gh.open_pr(1)['head']['sha']
        gh.set_checks(sha)
        gh.post_status(sha, 'factory/test', 'failure', 'tests failed')
        d = flow.decide(flow.facts(gh, CFG, gh.issue(1), gh.me, None), CFG)
        self.assertEqual((d['failed_head'], d['failed_by']), (sha, 'checks'))

    def test_the_rule_is_one_function_of_the_card_the_state_and_the_head(self):
        f = {'state': {'failed_head': 'h', 'failed_by': 'checks'}, 'checks': 'pass'}
        self.assertFalse(flow.failed_head(f, 'h'))
        self.assertTrue(flow.failed_head(dict(f, checks='fail'), 'h'))
        self.assertTrue(flow.failed_head(dict(f, state={'failed_head': 'h', 'failed_by': 'review'}), 'h'))
        self.assertFalse(flow.failed_head(f, 'another'))


class ASpecHeadWhoseChecksPassedAfterFailing(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        self.sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        self.gh.post_status('c' * 40, 'factory/test', 'failure', 'tests failed')

    def decide(self, **state):
        self.gh.say(1, self.gh.login(), runner.state_body(dict(state, ledger=1)))
        return flow.decide(flow.facts(self.gh, CFG, self.gh.issue(1), self.gh.me, None), CFG)

    def test_the_spec_writer_is_run_again_only_while_the_checks_still_fail(self):
        self.assertEqual(self.decide(failed_head='c' * 40, failed_by='checks')['run'], 'spec_writer')

    def test_once_the_same_head_passes_the_next_step_goes_on_and_no_writer_is_run(self):
        self.gh.post_status('c' * 40, 'factory/test', 'success', 'passed')
        d = self.decide(failed_head='c' * 40, failed_by='checks')
        self.assertEqual((d['stage'], d.get('run')), ('human', None))  # on to the merge: no writer is run again
        self.assertIn('waiting for a person to merge', d['note'])

    def test_a_head_the_reviewer_asked_changes_on_goes_back_to_the_writer_whatever_the_checks_say(self):
        self.gh.post_status('c' * 40, 'factory/test', 'success', 'passed')
        self.assertEqual(self.decide(failed_head='c' * 40, failed_by='review')['run'], 'spec_writer')


if __name__ == '__main__':
    unittest.main()
