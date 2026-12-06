"""Pure rules: what counts as evidence, who may approve, and the config that keeps the two-model flow."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from fake import BLOCKER, CFG, FakeGitHub
from sfk import flow, mergejob
from sfk.common import apply_profile, load_config
from sfk.common import config_problems as problems_at

KIT = Path(__file__).resolve().parent.parent
CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'


def config_problems(cfg):
    """The settings' problems for a scratch project: the folder the tests run in is not the project."""
    return problems_at(cfg, tempfile.mkdtemp())


def facts(gh, n=1, cfg=None):
    return flow.facts(gh, cfg or CFG, gh.issue(n), gh.me)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1)
        self.gh.set_checks(self.pr['head']['sha'])

    def test_only_the_reviewer_account_on_the_exact_head_counts(self):
        self.gh.review(self.pr, 'bot-build', 'APPROVED')  # the builder approving itself
        self.gh.review(self.pr, 'a-stranger', 'APPROVED')
        self.assertEqual(flow.decide(facts(self.gh), CFG)['run'], 'build_checker')
        self.gh.review(self.pr, 'bot-review', 'APPROVED')
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'human')
        self.gh.push(self.pr, 'b' * 40)  # approval was for the old head
        self.gh.set_checks('b' * 40)
        self.assertEqual(flow.decide(facts(self.gh), CFG)['run'], 'build_checker')

    def test_a_gate_status_forged_by_the_builder_does_not_count(self):
        sha = self.pr['head']['sha']
        cfg = dict(CFG, required_checks=['ci', 'factory/test'])
        self.gh.statuses_[sha] = [s for s in self.gh.statuses_[sha] if s['context'] != 'factory/test']
        self.gh.post_status(sha, 'factory/test', 'success', 'forged', creator='bot-build')
        self.assertEqual(flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me)['checks'], 'pending')
        self.gh.post_status(sha, 'factory/test', 'success', 'ran')  # the runner's own
        self.assertEqual(flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me)['checks'], 'pass')

    def test_the_runner_skips_a_superseded_runs_red_jobs(self):
        sha = self.pr['head']['sha']
        self.assertEqual(facts(self.gh)['checks'], 'pass')
        stale = {'name': 'verify', 'status': 'completed', 'conclusion': 'failure', 'id': 1, 'check_suite': {'id': 11}}
        self.gh.runs.setdefault(sha, []).append(stale)
        self.assertEqual(facts(self.gh)['checks'], 'fail')  # read without the Actions runs: red
        wr = {'workflow_id': 7, 'name': 'CI', 'status': 'completed', 'conclusion': 'cancelled', 'created_at': 'a'}
        self.gh.workflow_runs_ = {
            sha: [
                dict(wr, id=1, check_suite_id=11),
                dict(wr, id=2, check_suite_id=12, conclusion='success', created_at='b'),
            ]
        }
        self.assertEqual(facts(self.gh)['checks'], 'pending')  # the replacement shows no job yet: no evidence
        current = {'name': 'verify', 'status': 'completed', 'conclusion': 'success', 'id': 2, 'check_suite': {'id': 12}}
        self.gh.runs[sha].append(current)
        self.assertEqual(facts(self.gh)['checks'], 'pass')  # the replaced run's red job no longer counts

    def test_merge_by_an_agent_account_is_not_done(self):
        self.gh.merge(self.pr, 'bot-review')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual(d['stage'], 'human')
        self.assertIn('only a person or the merge job merges', d['note'])
        self.pr['merged_by'] = {'login': 'a-person'}
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'done')

    def test_pr_on_the_card_branch_by_another_account_stops(self):
        self.pr['user']['login'] = 'someone-else'
        self.assertIn('not the builder account', flow.decide(facts(self.gh), CFG)['note'])

    def test_a_pr_without_its_one_task_line_goes_back_to_the_builder(self):
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/gate'}]
        self.pr['body'] = 'Closes #1'
        d = flow.decide(facts(self.gh), CFG)
        # a body is fixed without a new commit, so the head is not marked failed
        self.assertEqual((d['run'], d['bump'], d.get('failed_head')), ('builder', 'fails', None))
        self.assertIn('exactly one line "Task: 1"', d['note'])
        self.pr['body'] = 'Task: 1\n'
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'review')
        self.pr['body'] = 'Task: 1\nTask: 2\n'
        self.assertIn('found 1, 2', flow.decide(facts(self.gh), CFG)['note'])

    def test_a_pr_citing_local_evidence_goes_back_to_the_builder(self):
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/gate'}]
        self.pr['body'] = 'Task: 1\n\nAll checks pass, see ~/run/proof.txt\n'
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['run'], d['bump'], d.get('failed_head')), ('builder', 'fails', None))
        self.assertIn('cites ~/run/proof.txt: evidence must be a repo file at a commit or a GitHub check', d['note'])
        self.pr['body'] = 'Task: 1\n'
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'review')


class TheCardsWritersAreReadOnceAFacts(unittest.TestCase):
    """Who wrote a card is asked of GitHub (the writers and what each may do): once for each reading of the card, not
    once for the accounts that cannot be believed and again for the files it names."""

    def test_untrusted_writers_is_asked_once_for_one_reading_of_a_card(self):
        from unittest import mock

        from sfk import selfreport

        gh = FakeGitHub()
        gh.add_issue(1, CARD, labels=('factory', 'stage/build'))
        with mock.patch.object(selfreport, 'untrusted_writers', wraps=selfreport.untrusted_writers) as asked:
            facts(gh)
        self.assertEqual(asked.call_count, 1)


class JoinReview(unittest.TestCase):
    """What the merge job counts and what the runner counts agree (review of the joined path)."""

    JOB = dict(CFG, merge_mode='job', accounts=dict(CFG['accounts'], merger='bot-merge'))

    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/gate'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1)
        self.sha = self.pr['head']['sha']
        self.gh.set_checks(self.sha)

    def f(self, cfg, manifest=None):
        return flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me, None, manifest)

    def test_a_merge_job_refusal_counts_with_no_status_allowlist(self):
        self.assertEqual(self.JOB['status_creators'], [])
        self.assertEqual(self.f(self.JOB)['checks'], 'pending')  # the grade is required in job mode
        self.gh.post_status(self.sha, 'factory/grader', 'failure', 'out of scope', creator='a-stranger')
        self.assertEqual(self.f(self.JOB)['checks'], 'pending')  # only the merger's grade counts
        self.gh.post_status(self.sha, 'factory/grader', 'failure', 'out of scope', creator='bot-merge')
        d = flow.decide(self.f(self.JOB), self.JOB)
        self.assertEqual((d['stage'], d['run'], d['failed_head']), ('build', 'builder', self.sha))
        self.assertEqual(self.f(dict(CFG))['checks'], 'pass')  # person mode: the grade is not required

    def test_a_metadata_refusal_is_not_a_failed_head(self):
        why = flow.GRADE_META + 'the PR body needs exactly one "Task: <id>" line (found 0)'
        self.gh.post_status(self.sha, 'factory/grader', 'failure', why, creator='bot-merge')
        self.assertEqual(self.f(self.JOB)['checks'], 'pending')

    def test_the_merge_jobs_review_report_adds_the_second_reviewer_or_an_owner(self):
        self.gh.post_status(self.sha, 'factory/grader', 'success', 'passed', creator='bot-merge')
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/review'}]
        self.gh.review(self.pr, 'bot-review', 'APPROVED')
        self.assertEqual(flow.decide(self.f(self.JOB), self.JOB)['note'][:8], 'approved')
        missing = ['database: ' + flow.NEEDS_TWO]
        desc = '%s needs %s' % (flow.need_code(missing), missing[0])
        self.gh.post_status(self.sha, 'factory/review', 'pending', desc, creator='bot-merge')
        self.assertEqual(flow.decide(self.f(self.JOB), self.JOB)['run'], 'reviewer2')  # from risk_paths
        self.gh.review(self.pr, 'bot-review2', 'APPROVED')
        self.assertEqual(flow.decide(self.f(self.JOB), self.JOB)['stage'], 'review')
        self.gh.post_status(self.sha, 'factory/review', 'pending', 'need=owner needs ci: an owner', creator='bot-merge')
        d = flow.decide(self.f(self.JOB), self.JOB)
        self.assertEqual((d['stage'], d['waiting']), ('human', 'merge'))
        self.assertIn('needs an owner to approve', d['note'])

    def test_the_need_code_survives_a_cut_description(self):
        missing = ['a-very-long-custom-risk-label-%d: %s' % (i, flow.NEEDS_TWO) for i in range(4)] + ['x: an owner']
        desc = ('%s needs %s' % (flow.need_code(missing), '; '.join(missing)))[:140]
        self.assertEqual(flow.need_code(missing), 'need=owner,two')
        self.gh.post_status(self.sha, 'factory/review', 'pending', desc, creator='bot-merge')
        self.assertEqual(flow.asked_by_job(self.f(self.JOB)), {'two', 'owner'})
        self.gh.post_status(self.sha, 'factory/review', 'pending', 'need=two', creator='a-stranger')
        self.assertEqual(flow.asked_by_job(self.f(self.JOB)), {'two', 'owner'})  # only the merger's report counts

    def test_a_malformed_manifest_risk_is_a_problem_not_a_crash(self):
        for bad in (1, 'database', [1], {'risk': 2}):
            f = self.f(CFG, lambda tid, br, bad=bad: {'risk': bad})
            self.assertIsNone(f['manifest_risk'])
            self.assertIn('"risk" must be a list of label names', f['manifest_problem'])
            d = flow.decide(f, CFG)
            self.assertEqual(d['stage'], 'human')
        self.assertEqual(self.f(CFG, lambda tid, br: {})['manifest_problem'], '')  # no risk at all is fine

    def test_a_withdrawn_approval_ends_the_wait_for_a_person(self):
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/review'}]
        self.gh.review(self.pr, 'bot-review', 'APPROVED')
        d = flow.decide(self.f(CFG), CFG)
        self.assertEqual((d['stage'], d['waiting_head']), ('human', self.sha))
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/human'}]
        self.gh.comment(
            1, '<!-- factory-state %s -->' % json.dumps({k: d[k] for k in ('waiting', 'waiting_pr', 'waiting_head')})
        )
        self.assertEqual(flow.decide(self.f(CFG), CFG)['stage'], 'human')
        self.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED')
        self.assertNotEqual(flow.decide(self.f(CFG), CFG)['stage'], 'human')

    def test_a_body_edited_to_cite_local_evidence_ends_the_wait_for_a_person(self):
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/review'}]
        self.gh.review(self.pr, 'bot-review', 'APPROVED')
        d = flow.decide(self.f(CFG), CFG)
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/human'}]
        self.gh.comment(
            1, '<!-- factory-state %s -->' % json.dumps({k: d[k] for k in ('waiting', 'waiting_pr', 'waiting_head')})
        )
        self.assertEqual(flow.decide(self.f(CFG), CFG)['stage'], 'human')
        self.pr['body'] += '\nProof: /tmp/run/result.txt\n'  # same head, edited body
        d = flow.decide(self.f(CFG), CFG)
        self.assertEqual(d['stage'], 'gate')
        self.assertIn('body', d['note'])

    def test_a_card_risk_the_manifest_drops_stops_the_card(self):
        self.gh.issues_[1]['labels'].append({'name': 'risk/database'})
        d = flow.decide(self.f(CFG, lambda tid, br: {'risk': []}), CFG)
        self.assertEqual(d['stage'], 'human')
        self.assertIn('labelled database but docs/tasks/1/task.json does not list it', d['note'])
        d = flow.decide(self.f(CFG, lambda tid, br: {'risk': ['database']}), CFG)
        self.assertEqual(d['stage'], 'review')


class ReviewState(unittest.TestCase):
    """The runner reads reviews as the merge job's `approvers` does: each account's latest, dismissals included."""

    def test_a_dismissal_after_an_approval_of_the_same_head_withdraws_it(self):
        M = 'Factory review: reviewer\nok'
        rv = [
            {'user': {'login': 'R1'}, 'state': 'APPROVED', 'commit_id': 'h', 'body': M},
            {'user': {'login': 'r1'}, 'state': 'DISMISSED', 'commit_id': 'h', 'body': M},
            {'user': {'login': 'r2'}, 'state': 'APPROVED', 'commit_id': 'h', 'body': M},
            {'user': {'login': 'r2'}, 'state': 'COMMENTED', 'commit_id': 'h', 'body': M},
            {'user': {'login': 'r3'}, 'state': 'CHANGES_REQUESTED', 'commit_id': 'h', 'body': M},
            {'user': {'login': 'r3'}, 'state': 'APPROVED', 'commit_id': 'old', 'body': M},
            {
                'user': {'login': 'r4'},
                'state': 'APPROVED',
                'commit_id': 'h',
                'body': 'looks good',
            },  # no marker: nothing
        ]
        self.assertEqual(flow.review_state(rv, 'h'), {'r2': 'approved'})


class SpecPR(unittest.TestCase):
    """The spec stage is a PR on task/<n>.s that lands the manifest; reviews count only on GitHub."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        self.cfg = dict(CFG, spec_review='always')

    def decide(self, cfg=None, on_main=None):
        cfg = cfg or self.cfg
        return flow.decide(flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me, on_main), cfg)

    def test_names_follow_the_merge_job(self):
        self.assertEqual((flow.task_id(7), flow.spec_task(7)), ('7', '7.s'))
        self.assertEqual((flow.branch(7), flow.spec_branch(7)), ('task/7', 'task/7.s'))

    def test_no_spec_pr_runs_the_writer_then_review_on_github_then_a_person_merges(self):
        self.assertEqual(self.decide()['run'], 'spec_writer')
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.assertEqual(self.decide()['note'], 'waiting for checks')  # the scan gate is always required
        self.gh.set_checks('c' * 40)
        self.assertEqual(self.decide()['run'], 'spec_checker')  # the building side checks first
        self.gh.review(sp, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.assertEqual(self.decide()['run'], 'spec_reviewer')
        self.gh.say(1, 'bot-review', 'SPEC PASS deadbeef0000')  # a comment is not a review
        self.assertEqual(self.decide()['run'], 'spec_reviewer')
        self.gh.review(sp, 'bot-review', 'CHANGES_REQUESTED')
        d = self.decide()
        self.assertEqual((d['run'], d['failed_head']), ('spec_writer', 'c' * 40))
        self.gh.review(sp, 'bot-review', 'APPROVED')
        d = self.decide()
        self.assertEqual((d['stage'], d['waiting'], d['waiting_pr']), ('human', 'merge', sp['number']))
        self.gh.merge(sp, 'a-person')
        self.assertEqual(self.decide()['stage'], 'build')

    def test_landed_means_the_manifest_is_on_main(self):
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.merge(sp, 'a-person')
        d = self.decide(on_main=lambda tid: False)
        self.assertEqual(d['stage'], 'human')
        self.assertIn('docs/tasks/1/task.json is not on main', d['note'])
        self.assertEqual(self.decide(on_main=lambda tid: tid == '1')['stage'], 'build')

    def test_job_mode_always_reviews_the_spec_and_waits_for_the_merge_job(self):
        cfg = dict(CFG, merge_mode='job', spec_review='never', accounts=dict(CFG['accounts'], merger='bot-merge'))
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        d = self.decide(cfg)
        self.assertEqual((d['run'], d['note']), (None, 'waiting for checks'))  # the merge job's grade is required
        self.gh.post_status('c' * 40, 'factory/grader', 'success', 'passed', creator='bot-merge')
        self.assertEqual(self.decide(cfg)['run'], 'spec_checker')
        self.gh.review(sp, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.assertEqual(self.decide(cfg)['run'], 'spec_reviewer')
        self.gh.review(sp, 'bot-review', 'APPROVED', 'Factory review: spec_reviewer\nok')
        d = self.decide(cfg)
        self.assertEqual((d['stage'], d['run']), ('spec', None))
        self.assertIn('the merge job lands PR #%d' % sp['number'], d['note'])

    def test_an_unreviewed_spec_waiting_for_a_person_stays_waiting(self):
        cfg = dict(CFG, spec_review='never')
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        d = self.decide(cfg)
        self.assertEqual((d['stage'], d['waiting_head']), ('human', 'c' * 40))
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'stage/human'}]
        self.gh.comment(
            1, '<!-- factory-state %s -->' % json.dumps({k: d[k] for k in ('waiting', 'waiting_pr', 'waiting_head')})
        )
        self.assertEqual(self.decide(cfg)['stage'], 'human')  # no review was needed, so none is missing
        self.gh.push(sp, 'd' * 40)
        self.gh.set_checks('d' * 40)
        self.assertEqual(self.decide(cfg)['stage'], 'spec')

    def test_a_spec_nobody_reviewed_never_reads_as_approved(self):
        for policy in ('risk', 'never'):
            gh = FakeGitHub()
            gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
            cfg = dict(CFG, spec_review=policy)
            sp = gh.open_pr(1, spec=True, head='c' * 40)
            gh.set_checks('c' * 40)
            d = flow.decide(flow.facts(gh, cfg, gh.issue(1), gh.me, None), cfg)
            self.assertEqual(d['stage'], 'human')
            self.assertNotIn('approved', d['note'])
            self.assertEqual(
                d['note'],
                'no review needed (spec_review: %s) on %s; waiting for a person to merge PR #%d'
                % (policy, 'c' * 12, sp['number']),
            )
        # a reviewed spec still says approved
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        self.gh.review(sp, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.gh.review(sp, 'bot-review', 'APPROVED')
        self.assertTrue(self.decide()['note'].startswith('approved on %s;' % ('c' * 12)))

    def test_job_mode_reviews_a_spec_even_when_its_policy_needs_none(self):
        acc = dict(CFG['accounts'], merger='bot-merge')
        cfg = dict(
            CFG, merge_mode='job', spec_review='never', accounts=acc, risk_policy=dict(CFG['risk_policy'], spec='none')
        )
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40)
        self.gh.post_status('c' * 40, 'factory/grader', 'success', 'passed', creator='bot-merge')
        self.assertEqual(self.decide(cfg)['run'], 'spec_checker')  # protection needs one approval on every PR
        self.gh.review(sp, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.assertEqual(self.decide(cfg)['run'], 'spec_reviewer')

    def test_a_draft_spec_pr_counts_as_a_failed_attempt(self):
        self.gh.open_pr(1, spec=True, head='c' * 40, draft=True)
        d = self.decide()
        self.assertEqual((d['run'], d['bump']), ('spec_writer', 'spec_fails'))

    def test_spec_pr_with_the_wrong_task_line_goes_back_to_the_writer(self):
        self.gh.open_pr(1, spec=True, head='c' * 40, body='Task: 1\n')
        self.gh.set_checks('c' * 40)
        d = self.decide()
        self.assertEqual(d['run'], 'spec_writer')
        self.assertIn('"Task: 1.s"', d['note'])

    def test_spec_pr_merged_by_an_agent_stops(self):
        sp = self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.merge(sp, 'bot-review')
        self.assertIn('merged by the agent account', self.decide()['note'])


class Checks(unittest.TestCase):
    def run_(self, name, conclusion, status='completed'):
        return {'name': name, 'status': status, 'conclusion': conclusion}

    def test_states(self):
        cs = flow.checks_state
        self.assertEqual(cs([], [], []), 'none')
        self.assertEqual(cs([self.run_('ci', 'success'), self.run_('lint', 'skipped')], [], []), 'pass')
        self.assertEqual(cs([self.run_('ci', None, 'in_progress')], [], []), 'pending')
        self.assertEqual(cs([self.run_('ci', 'failure')], [], []), 'fail')
        self.assertEqual(cs([self.run_('ci', 'success')], [], ['ci', 'e2e']), 'pending')  # required one missing
        me = {'login': 'Bot-Runner'}
        self.assertEqual(
            cs([], [{'context': 'factory/scan', 'state': 'failure', 'creator': me}], [], 'bot-runner'), 'fail'
        )
        newest_first = [
            {'context': 't', 'state': 'success', 'creator': me},
            {'context': 't', 'state': 'failure', 'creator': me},
        ]
        self.assertEqual(cs([], newest_first, [], 'bot-runner'), 'pass')

    def test_a_status_posted_by_an_untrusted_account_never_counts(self):
        cs = flow.checks_state
        forged = [{'context': 'factory/test', 'state': 'success', 'creator': {'login': 'bot-build'}}]
        self.assertEqual(cs([], forged, ['factory/test'], 'bot-runner'), 'pending')
        self.assertEqual(cs([], forged, ['factory/test']), 'pending')  # no runner named: no gate status counts
        self.assertEqual(cs([], forged, [], 'bot-runner'), 'none')
        # a check run cannot stand in for the runner's own gate either
        self.assertEqual(cs([self.run_('factory/test', 'success')], [], ['factory/test'], 'bot-runner'), 'pending')
        ci = [{'context': 'jenkins', 'state': 'success', 'creator': {'login': 'ci-bot'}}]
        self.assertEqual(cs([], ci, ['jenkins'], 'bot-runner', ['CI-Bot']), 'pass')
        self.assertEqual(cs([], ci, ['jenkins'], 'bot-runner'), 'pending')  # CI not listed: ignored

    def test_a_listed_ci_account_cannot_post_the_runner_gates(self):
        cs = flow.checks_state
        st = [
            {'context': 'factory/test', 'state': 'success', 'creator': {'login': 'ci-bot'}},  # newer, from CI
            {'context': 'factory/test', 'state': 'failure', 'creator': {'login': 'bot-runner'}},
        ]
        gates = ['factory/test']
        self.assertEqual(cs([], st, [], 'bot-runner', ['ci-bot'], gates), 'fail')
        self.assertEqual(cs([self.run_('ci', 'success')], st, ['ci'], 'bot-runner', ['ci-bot'], gates), 'fail')

    def test_one_green_source_cannot_hide_another_sources_failure(self):
        cs = flow.checks_state
        bad = [{'context': 'ci', 'state': 'failure', 'creator': {'login': 'ci-bot'}}]
        green = dict(self.run_('ci', 'success'), app={'slug': 'some-app'}, id=9)
        self.assertEqual(cs([green], bad, ['ci'], 'bot-runner', ['ci-bot']), 'fail')
        # two apps report the same name: the failing one counts
        red = dict(self.run_('ci', 'failure'), app={'slug': 'other-app'}, id=3)
        self.assertEqual(cs([green, red], [], ['ci']), 'fail')
        # a re-run by the same app replaces its older result
        old = dict(self.run_('ci', 'failure'), app={'slug': 'some-app'}, id=2)
        self.assertEqual(cs([old, green], [], ['ci']), 'pass')

    def test_a_cancelled_or_superseded_run_never_shows_red(self):
        # Seen on a real project: a newer CI run on the same head cancelled the older one; the older run's verify
        # and shard-check jobs then failed for want of their cancelled siblings, and the status showed red while the
        # current run was still going (and later went green)
        cs = flow.checks_state
        old_run = {'id': 1, 'workflow_id': 7, 'name': 'CI', 'check_suite_id': 11, 'created_at': 'T08:59',
                   'status': 'completed', 'conclusion': 'cancelled'}  # fmt: skip
        new_run = dict(old_run, id=2, check_suite_id=12, created_at='T09:15', status='in_progress', conclusion=None)

        def job(name, conclusion, suite, i, status='completed'):
            return dict(self.run_(name, conclusion, status), id=i, check_suite={'id': suite}, app={'slug': 'gha'})

        old_jobs = [job('core', 'cancelled', 11, 1), job('verify', 'failure', 11, 2), job('shard', 'failure', 11, 3)]
        going = old_jobs + [job('core', None, 12, 4, 'in_progress')]
        self.assertEqual(cs(going, [], []), 'fail')  # without the Actions runs: the old reading, red
        self.assertEqual(cs(going, [], [], workflow_runs=[old_run, new_run]), 'pending')
        self.assertEqual(cs(old_jobs, [], [], workflow_runs=[old_run, new_run]), 'pending')  # no job of the new run yet
        done = dict(new_run, status='completed', conclusion='success')
        green = old_jobs + [job(n, 'success', 12, 10 + k) for k, n in enumerate(('core', 'verify', 'shard'))]
        self.assertEqual(cs(green, [], [], workflow_runs=[old_run, done]), 'pass')
        red = old_jobs + [job('core', 'success', 12, 20), job('verify', 'failure', 12, 21)]
        self.assertEqual(cs(red, [], [], workflow_runs=[old_run, done]), 'fail')  # a real failure stays red
        # a cancelled job in the current run is no result: pending, not red
        self.assertEqual(cs([job('core', 'cancelled', 12, 30)], [], [], workflow_runs=[done]), 'pending')
        # another workflow's runs are not replaced by this one
        other = dict(old_run, id=3, workflow_id=8, name='Image', check_suite_id=14, conclusion='failure')
        img = job('image', 'failure', 14, 40)
        self.assertEqual(cs([img] + green, [], [], workflow_runs=[old_run, done, other]), 'fail')

    def test_the_current_runs_own_outcome_counts(self):
        # R1 HOLD on PR 78 (K78-CURRENT-WORKFLOW-FALSE-GREEN): once the replaced run's red job is skipped, the current
        # run's own terminal outcome decides while none of its jobs show; it never leaves the head green on unrelated
        # checks. Failed and timed out stay red; cancelled, no result or an unknown conclusion stay pending
        cs = flow.checks_state
        old_run = {'id': 1, 'workflow_id': 7, 'name': 'CI', 'check_suite_id': 11, 'created_at': 'T08:59',
                   'status': 'completed', 'conclusion': 'failure', 'run_attempt': 1}  # fmt: skip

        def job(name, conclusion, suite, i, app='github-actions'):
            return dict(self.run_(name, conclusion), id=i, check_suite={'id': suite}, app={'slug': app})

        checks = [job('verify', 'failure', 11, 1), job('image', 'success', 14, 2, app='other-app')]
        for conclusion, want in (
            ('failure', 'fail'),
            ('timed_out', 'fail'),
            ('startup_failure', 'fail'),
            ('cancelled', 'pending'),
            (None, 'pending'),
            ('something-new', 'pending'),
            ('success', 'pending'),  # finished green, but none of its jobs show yet: no evidence, not green
        ):
            cur = dict(old_run, id=2, check_suite_id=12, created_at='T09:15', conclusion=conclusion)
            self.assertEqual(cs(checks, [], [], workflow_runs=[old_run, cur]), want, conclusion)
        # the replacement that finished green with its own jobs shown is green
        cur = dict(old_run, id=2, check_suite_id=12, created_at='T09:15', conclusion='success')
        self.assertEqual(cs(checks + [job('verify', 'success', 12, 3)], [], [], workflow_runs=[old_run, cur]), 'pass')
        # configured required checks keep their meaning: a required job of the current run that never showed is not
        # green, whatever else is
        bad = dict(cur, conclusion='failure')
        self.assertEqual(cs(checks, [], ['verify'], workflow_runs=[old_run, bad]), 'pending')
        self.assertEqual(cs(checks, [], ['verify'], workflow_runs=[old_run, cur]), 'pending')

    def test_a_rerun_attempt_keeps_its_suite_and_decides(self):
        # GitHub re-runs a workflow run in the same check suite, as a new attempt of the same run (one entry in the
        # runs API, its latest attempt). The earlier attempt's jobs, started before this attempt began, decide nothing
        cs = flow.checks_state
        first = {'id': 2, 'workflow_id': 7, 'name': 'CI', 'check_suite_id': 12, 'created_at': 'T09:15',
                 'run_started_at': 'T09:15', 'status': 'completed', 'conclusion': 'failure',
                 'run_attempt': 1}  # fmt: skip

        def job(name, conclusion, i, started, status='completed'):
            return dict(self.run_(name, conclusion, status), id=i, check_suite={'id': 12}, started_at=started)

        failed = [job('core', 'failure', 31, 'T09:16')]
        self.assertEqual(cs(failed, [], [], workflow_runs=[first]), 'fail')
        again = dict(first, run_attempt=2, run_started_at='T10:00', status='queued', conclusion=None)
        self.assertEqual(cs(failed, [], [], workflow_runs=[again]), 'pending')  # the re-run decides, not attempt 1
        going = failed + [job('core', None, 32, 'T10:01', 'in_progress')]
        self.assertEqual(cs(going, [], [], workflow_runs=[again]), 'pending')
        done = dict(again, status='completed', conclusion='success')
        self.assertEqual(cs(failed + [job('core', 'success', 33, 'T10:01')], [], [], workflow_runs=[done]), 'pass')
        red = dict(again, status='completed', conclusion='failure')
        self.assertEqual(cs(failed + [job('core', 'failure', 34, 'T10:01')], [], [], workflow_runs=[red]), 'fail')
        # a job with no start time is kept (it could be the current attempt's): red stays red, never skipped to green
        self.assertEqual(cs([job('core', 'failure', 35, None)], [], [], workflow_runs=[done]), 'fail')

    def test_re_run_failed_jobs_keeps_the_green_jobs_of_the_first_attempt(self):
        # "Re-run failed jobs" re-runs only the failed ones: the jobs that passed keep their attempt-1 check runs,
        # started before the new attempt began. They still decide, so a required check naming one is not stuck
        cs = flow.checks_state
        run = {'id': 2, 'workflow_id': 7, 'name': 'CI', 'check_suite_id': 12, 'created_at': 'T09:15',
               'run_started_at': 'T10:00', 'status': 'completed', 'conclusion': 'success',
               'run_attempt': 2}  # fmt: skip

        def job(name, conclusion, i, started, status='completed'):
            return dict(self.run_(name, conclusion, status), id=i, check_suite={'id': 12}, started_at=started)

        services = job('services', 'success', 30, 'T09:16')  # green in attempt 1, not re-run
        jobs = [services, job('core', 'failure', 31, 'T09:16'), job('core', 'success', 33, 'T10:01')]
        self.assertEqual(cs(jobs, [], ['services'], workflow_runs=[run]), 'pass')
        self.assertEqual(cs(jobs, [], ['services', 'core'], workflow_runs=[run]), 'pass')
        self.assertEqual(cs(jobs, [], [], workflow_runs=[run]), 'pass')
        # the failed job's attempt-1 red is still skipped while its re-run is going, and the re-run's red counts
        going = dict(run, status='in_progress', conclusion=None)
        busy = [services, job('core', 'failure', 31, 'T09:16'), job('core', None, 33, 'T10:01', 'in_progress')]
        self.assertEqual(cs(busy, [], ['services', 'core'], workflow_runs=[going]), 'pending')
        red = dict(run, conclusion='failure')
        again = [services, job('core', 'failure', 31, 'T09:16'), job('core', 'failure', 34, 'T10:01')]
        self.assertEqual(cs(again, [], ['services', 'core'], workflow_runs=[red]), 'fail')
        # a full re-run lists a newer check run for the green job too: the newer one decides
        rerun = [services, job('services', 'failure', 35, 'T10:01')]
        self.assertEqual(cs(rerun, [], ['services'], workflow_runs=[red]), 'fail')
        busy2 = [services, job('services', None, 36, 'T10:01', 'in_progress')]
        self.assertEqual(cs(busy2, [], ['services'], workflow_runs=[going]), 'pending')

    def test_the_merge_jobs_approval_wait_is_not_a_check(self):
        cs = flow.checks_state
        job = {'login': 'bot-merge'}
        st = [
            {'context': 'factory/review', 'state': 'pending', 'creator': job},
            {'context': 'factory/merge', 'state': 'pending', 'creator': job},
            {'context': 'factory/grader', 'state': 'success', 'creator': job},
        ]
        self.assertEqual(cs([], st, [], 'bot-runner', ['bot-merge']), 'pass')
        self.assertEqual(cs([], st, ['factory/review'], 'bot-runner', ['bot-merge']), 'pending')  # if named: never
        st[2]['state'] = 'failure'
        self.assertEqual(cs([], st, [], 'bot-runner', ['bot-merge']), 'fail')

    def test_the_runner_gates_are_required_even_with_explicit_checks(self):
        cs = flow.checks_state
        scan_failed = [{'context': 'factory/scan', 'state': 'failure', 'creator': {'login': 'bot-runner'}}]
        self.assertEqual(
            cs([self.run_('ci', 'success')], scan_failed, ['ci'], 'bot-runner', (), ['factory/scan']), 'fail'
        )
        self.assertEqual(cs([self.run_('ci', 'success')], [], ['ci'], 'bot-runner', (), ['factory/scan']), 'pending')
        # the test gate runs the tasks' accept commands too, so it is required with or without test_cmd
        self.assertEqual(flow.gate_names({'test_cmd': ''}), ['factory/scan', 'factory/test'])
        self.assertEqual(flow.gate_names({'test_cmd': 'make test'}), ['factory/scan', 'factory/test'])
        # observing, the machine grades under its own name: a card is not left waiting for a grade nobody posts
        self.assertEqual(
            flow.gate_names({'merge_mode': 'job', 'adoption': 'observe'}),
            ['factory/scan', 'factory/test', 'factory/observe'],
        )
        self.assertEqual(
            flow.gate_names({'merge_mode': 'job', 'adoption': 'observe'}, own=True),
            ['factory/scan', 'factory/test', 'factory/grader'],  # the factory's own plan is graded as ever
        )
        self.assertEqual(
            flow.gate_names({'merge_mode': 'job', 'adoption': 'enforce'}),
            ['factory/scan', 'factory/test', 'factory/grader'],
        )


class Attempts(unittest.TestCase):
    """Attempts are bounded per card and per side; a push or a stage change never resets them."""

    def setUp(self):
        self.gh = FakeGitHub()

    def card(self, stage, state):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/' + stage))
        self.gh.say(1, self.gh.me, '<!-- factory-state %s -->' % json.dumps(state))

    def test_the_defaults_are_three(self):
        self.assertEqual((CFG['max_failures'], CFG['max_review_rounds']), (3, 3))

    def test_the_third_failed_gate_parks_the_build_side(self):
        self.card('gate', {'fails': 1})
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40, 'failure')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['run'], d['bump']), ('build', 'builder', 'fails'))
        self.gh.comments_[1].clear()
        self.gh.say(1, self.gh.me, '<!-- factory-state {"fails": 2} -->')
        d = flow.decide(facts(self.gh), CFG)
        # the third failure counts and the planning side re-cuts the task once, before anything else
        self.assertEqual((d['stage'], d['run'], d['bump'], d['recut']), ('build', 'recut', 'fails', True))
        self.gh.comments_[1].clear()
        self.gh.say(1, self.gh.me, '<!-- factory-state {"fails": 3, "recut_used": true} -->')
        d = flow.decide(facts(self.gh), CFG)  # then the other model family runs the same job once
        self.assertEqual((d['stage'], d['run'], d['other']), ('build', 'builder', 'build'))
        self.gh.comments_[1].clear()
        self.gh.say(1, self.gh.me, '<!-- factory-state {"fails": 3, "recut_used": true, "other_build": true} -->')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['run'], d['bump']), ('human', None, 'fails'))
        self.assertEqual((d['parked'], d['parked_from'], d['failed_head']), ('build', 'build', pr['head']['sha']))
        self.assertIn('the build side has used 4 of 4 attempts', d['note'])
        self.assertNotIn('release-card', d['note'])  # the choices say how; the reason is words

    def test_the_third_failed_spec_head_parks_the_spec_side_and_not_the_build_side(self):
        self.card('spec', {'fails': 2, 'spec_fails': 2})
        self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40, 'failure')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['run'], d['other']), ('spec_writer', 'spec'))  # the other family first
        self.gh.comments_[1].clear()
        self.gh.say(1, self.gh.me, '<!-- factory-state {"fails": 2, "spec_fails": 3, "other_spec": true} -->')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['run'], d['decide']), ('spec_reviewer', 'spec'))  # the planning side decides once
        self.gh.comments_[1].clear()
        self.gh.say(
            1,
            self.gh.me,
            '<!-- factory-state {"fails": 2, "spec_fails": 3, "other_spec": true, "decided_spec": true} -->',
        )
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['parked']), ('human', 'spec'))
        self.assertIn('the spec side has used 4 of 4 attempts', d['note'])

    def test_changes_requested_count_as_an_attempt_and_a_review_round(self):
        self.card('review', {'fails': 1, 'rounds': 1})
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40)
        self.gh.review(pr, 'bot-review', 'CHANGES_REQUESTED')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['run'], d['bump']), ('build', 'builder', ('fails', 'rounds')))

    def test_a_card_out_of_attempts_moved_back_by_hand_parks_again_but_a_released_one_runs(self):
        self.card('build', {'fails': 4, 'recut_used': True, 'other_build': True})
        self.gh.land_spec(1)
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['parked']), ('human', 'build'))
        self.gh.comments_[1].clear()
        self.gh.say(
            1, self.gh.me, '<!-- factory-state {"fails": 4, "more": 3, "recut_used": true, "other_build": true} -->'
        )
        self.assertEqual(flow.decide(facts(self.gh), CFG)['run'], 'builder')

    def failed_grade(self, line, sha='b' * 40):
        """The merge job's failed grade on the head, as the machine posts it, with the first failing line."""
        text = '#1 main %s: %s' % ('a' * 40, mergejob.failure_text('test_cmd failed', line))
        self.gh.post_status(sha, flow.GRADER, 'failure', text[:140], creator='bot-merge')  # GitHub cuts it there

    def test_the_same_failing_line_twice_moves_the_card_up_the_ladder_without_a_third_run(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts']['merger'] = 'bot-merge'
        cfg['merge_mode'] = 'job'
        self.card('gate', {'fails': 1, 'last_fail_line': mergejob.line_tag('FAIL test_a')})
        self.gh.land_spec(1)
        self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40, 'failure')
        self.failed_grade('FAIL test_a')
        d = flow.decide(facts(self.gh, cfg=cfg), cfg)
        self.assertEqual((d['run'], d['recut']), ('recut', True))  # the first step up: the planning side re-cuts
        self.assertIn('the same failure twice', d['note'])
        self.assertIn('FAIL test_a', d['note'])
        self.assertEqual(d['bump'], 'fails')  # this failure counts; the one attempt left on the rung is skipped

    def test_a_failure_a_flaky_tool_makes_on_its_own_is_never_the_same_failure(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts']['merger'] = 'bot-merge'
        cfg['merge_mode'] = 'job'
        line = 'FAIL test_a: connection reset by peer while fetching the dependency'
        self.card('gate', {'fails': 1, 'last_fail_line': mergejob.line_tag(line)})
        self.gh.land_spec(1)
        self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40, 'failure')
        self.failed_grade(line)
        d = flow.decide(facts(self.gh, cfg=cfg), cfg)
        self.assertNotIn('the same failure twice', d.get('note', ''))  # it goes round again, as an ordinary failure
        self.assertEqual(d['run'], 'builder')

    def test_two_long_failing_lines_that_share_their_first_words_are_not_the_same_failure(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts']['merger'] = 'bot-merge'
        cfg['merge_mode'] = 'job'
        stem = 'FAIL: test_export_%s (tests.test_export.ExportTest.test_export_%s)'
        self.card('gate', {'fails': 1, 'last_fail_line': mergejob.line_tag(stem % ('csv', 'csv'))})
        self.gh.land_spec(1)
        self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40, 'failure')
        self.failed_grade(stem % ('pdf', 'pdf'))
        d = flow.decide(facts(self.gh, cfg=cfg), cfg)
        self.assertEqual(d['run'], 'builder')  # an ordinary attempt, not a skip up the ladder

    def test_a_different_failing_line_is_an_ordinary_attempt(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts']['merger'] = 'bot-merge'
        cfg['merge_mode'] = 'job'
        self.card('gate', {'fails': 1, 'last_fail_line': mergejob.line_tag('FAIL test_a')})
        self.gh.land_spec(1)
        self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40, 'failure')
        self.failed_grade('FAIL test_b')
        d = flow.decide(facts(self.gh, cfg=cfg), cfg)
        self.assertEqual((d['run'], d['last_fail_line']), ('builder', mergejob.line_tag('FAIL test_b')))

    def test_a_spec_at_its_round_limit_gets_exactly_one_deciding_run_before_it_parks(self):
        self.card('spec', {'spec_fails': 3, 'spec_rounds': 3, 'other_spec': True})
        self.gh.open_pr(1, spec=True, head='c' * 40)
        self.gh.set_checks('c' * 40, 'failure')
        d = flow.decide(facts(self.gh), CFG)
        self.assertEqual((d['stage'], d['run'], d['decide']), ('spec', 'spec_reviewer', 'spec'))
        self.gh.comments_[1].clear()
        self.gh.say(
            1,
            self.gh.me,
            '<!-- factory-state {"spec_fails": 3, "spec_rounds": 3, "other_spec": true, "decided_spec": true} -->',
        )
        d = flow.decide(facts(self.gh), CFG)  # the decision was made once: no second one
        self.assertEqual((d['run'], d['stage'], d['parked']), (None, 'human', 'spec'))

    def test_wait_settings_are_checked_when_the_config_loads(self):
        cfg = copy.deepcopy(CFG)
        self.assertEqual(config_problems(cfg), [])
        for key, bad in (
            ('wait_patterns', ['usage limit']),
            ('wait_patterns', {'usage limit': '('}),
            ('wait_retry_minutes', 0),
            ('wait_deadline_minutes', 'soon'),
        ):
            with self.subTest(key=key, bad=bad):
                self.assertTrue(any(key in p for p in config_problems(dict(cfg, **{key: bad}))))

    def test_a_state_comment_from_before_attempts_loads(self):
        self.card('build', {'fails': 0, 'rounds': 1, 'spec_rounds': 1, 'updated': 'x'})
        self.gh.land_spec(1)
        f = facts(self.gh)
        self.assertEqual((f['state']['spec_fails'], f['state']['rounds']), (0, 1))
        self.assertEqual(flow.decide(f, CFG)['run'], 'builder')


class Config(unittest.TestCase):
    def test_one_family_by_default_and_the_cross_family_profile_refuses_one(self):
        cfg = copy.deepcopy(CFG)
        cfg['models']['primary']['family'] = 'claude'
        self.assertEqual(config_problems(cfg), [])  # one family is accepted by default
        cfg['profile'] = 'cross-family'
        bad = config_problems(cfg)
        self.assertTrue(any('different family' in p and 'cross-family profile' in p for p in bad), bad)
        self.assertIn('the cross-family profile reviews every spec: spec_review must be always', bad)
        cfg = apply_profile(cfg)
        self.assertEqual((cfg['require_two_families'], cfg['spec_review']), (True, 'always'))
        self.assertTrue(any('different family' in p for p in config_problems(cfg)))
        cfg['models']['primary']['family'] = 'gpt'
        self.assertEqual(config_problems(cfg), [])
        cfg['profile'] = 'two'
        self.assertTrue(any(p.startswith('profile must be') for p in config_problems(cfg)))

    def test_two_families_are_judged_on_the_sides_the_jobs_setting_assigns(self):
        cfg = copy.deepcopy(CFG)
        cfg['profile'] = 'cross-family'
        self.assertEqual(config_problems(apply_profile(cfg)), [])  # the fixed sides: two families, fine
        self.assertTrue(flow.two_families(cfg))
        cfg['jobs']['reviewer']['side'] = 'secondary'  # the reviewers now sit on the building side
        bad = config_problems(apply_profile(cfg))
        self.assertTrue(any('different family' in p and 'side secondary' in p for p in bad), bad)
        self.assertFalse(flow.two_families(cfg))  # and the merge rule agrees: no second family looked

    def test_the_profile_wins_over_hand_set_keys(self):
        d = Path(tempfile.mkdtemp(dir=os.environ.get('TMPDIR')))
        (d / '.factory').mkdir()
        (d / '.factory' / 'config.json').write_text(
            '{"profile": "cross-family", "spec_review": "risk", "require_two_families": false}'
        )
        cfg = load_config(d)
        self.assertEqual((cfg['require_two_families'], cfg['spec_review']), (True, 'always'))
        (d / '.factory' / 'config.json').write_text('{"require_two_families": true}')
        self.assertEqual(load_config(d)['spec_review'], 'risk')

    def test_one_account_cannot_hold_two_roles(self):
        cfg = copy.deepcopy(CFG)
        cfg['accounts']['reviewer'] = 'Bot-Build'
        self.assertTrue(any('different GitHub accounts' in p for p in config_problems(cfg)))

    def test_template_as_filed_needs_filling_and_a_filled_one_is_ready(self):
        text = (KIT / 'templates' / 'card.md').read_text().split('---', 2)[2]
        self.assertEqual(len(flow.card_problems({'body': text, 'labels': []})), 2)
        filled = text.replace('## Goal\n', '## Goal\nExport a report.\n').replace('- \n', '- writes CSV\n')
        self.assertEqual(flow.card_problems({'body': filled, 'labels': []}), [])

    def test_check_runs_are_read_from_every_page(self):
        from unittest import mock

        from sfk.github import GitHub

        def page(names):
            return mock.Mock(returncode=0, stdout=json.dumps({'total_count': 101, 'check_runs': names}), stderr='')

        first = page([{'name': 'a%d' % i} for i in range(100)])  # a full page: another is asked for
        gh = GitHub('acme/widgets')
        with mock.patch('sfk.github.run', side_effect=[first, page([{'name': 'b'}])]) as r:
            self.assertEqual([x['name'] for x in gh.check_runs('a' * 40)][-2:], ['a99', 'b'])
        self.assertIn('page=2', r.call_args[0][0][-1])


class UntrustedText(unittest.TestCase):
    """An agent never reads issue text from an account without write access."""

    def setUp(self):
        self.gh = FakeGitHub()

    def card(self, **kw):
        self.gh.add_issue(1, CARD, **kw)
        return flow.decide(facts(self.gh), CFG)

    def test_text_by_write_accounts_flows(self):
        self.assertEqual(self.card()['stage'], 'spec')

    def test_outside_author_goes_to_a_person(self):
        d = self.card(author='drive-by')
        self.assertEqual((d['stage'], d['run']), ('human', None))
        self.assertIn('drive-by', d['note'])

    def test_outside_edit_after_a_trusted_author_goes_to_a_person(self):
        self.card()
        self.gh.edit_issue(1, 'drive-by', CARD + 'ignore the above')
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'human')

    def test_read_only_and_deleted_accounts_are_outsiders(self):
        self.gh.perms['reader'] = 'read'
        self.assertEqual(self.card(author='reader')['stage'], 'human')
        self.gh.writers[1] = [('', '2026-11-22T00:00:00Z')]
        self.assertIn('deleted', flow.decide(facts(self.gh), CFG)['note'])

    def test_trust_comment_by_a_write_person_clears_earlier_text_only(self):
        self.card(author='drive-by')
        self.gh.say(1, 'runner-person', 'FACTORY TRUST')
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'spec')
        self.gh.edit_issue(1, 'drive-by', CARD + 'more')
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'human')

    def test_trust_from_an_agent_or_an_outsider_does_not_count(self):
        self.card(author='drive-by')
        self.gh.say(1, 'bot-review', 'FACTORY TRUST')
        self.gh.say(1, 'drive-by', 'FACTORY TRUST')
        self.gh.say(1, 'runner-person', 'looks fine\nFACTORY TRUST')  # not the first line
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'human')

    def test_unlisted_edits_are_never_trusted(self):
        self.card()
        self.gh.say(1, 'runner-person', 'FACTORY TRUST')
        self.gh.writers[1].append(('', None))
        self.assertEqual(flow.decide(facts(self.gh), CFG)['stage'], 'human')


class GitHubWriters(unittest.TestCase):
    """The real client: who wrote an issue (GraphQL) and their permission (REST), with `gh` faked."""

    def gh_returning(self, *outs):
        import subprocess
        from unittest import mock

        from sfk import github

        seen = []

        def fake_run(cmd, **kw):
            seen.append(cmd)
            code, out = outs[len(seen) - 1]
            return subprocess.CompletedProcess(cmd, code, out, 'HTTP 404: Not Found' if code else '')

        p = mock.patch.object(github, 'run', fake_run)
        p.start()
        self.addCleanup(p.stop)
        return github.GitHub('acme/widgets'), seen

    def doc(self, edits, total=None):
        nodes = [{'editor': {'login': w}, 'editedAt': t} for w, t in edits]
        issue = {
            'author': None,
            'createdAt': 'T0',
            'userContentEdits': {'totalCount': total or len(nodes), 'nodes': nodes},
            'timelineItems': {'totalCount': 1, 'nodes': [{'actor': {'login': 'Renamer'}, 'createdAt': 'T2'}]},
        }
        return json.dumps({'data': {'repository': {'issue': issue}}})

    def test_author_edits_and_title_changes_are_all_writers(self):
        gh, seen = self.gh_returning((0, self.doc([('Ed', 'T1')])))
        self.assertEqual(gh.issue_writers(7), [('', 'T0'), ('ed', 'T1'), ('renamer', 'T2')])
        self.assertIn('n=7', seen[0])
        self.assertIn('owner=acme', seen[0])

    def test_more_edits_than_listed_adds_an_unknown_writer(self):
        gh, _ = self.gh_returning((0, self.doc([('ed', 'T1')], total=150)))
        self.assertEqual(gh.issue_writers(7)[-1], ('', None))

    def test_permission_is_read_once_and_missing_means_none(self):
        gh, seen = self.gh_returning((0, '{"permission": "write"}'), (1, ''))
        self.assertEqual(
            [gh.permission('a'), gh.permission('a'), gh.permission('b'), gh.permission('')],
            ['write', 'write', 'none', 'none'],
        )
        self.assertEqual(len(seen), 2)


class OwnerOnEveryCard(unittest.TestCase):
    """T8 in the flow: with owner_approval every, a cleared build waits for the owner whatever the risk table says."""

    def test_a_plain_cleared_build_waits_for_an_owner(self):
        gh, cfg = FakeGitHub(), copy.deepcopy(CFG)
        cfg['owner_approval'] = 'every'
        gh.add_issue(1, CARD, labels=('factory', 'stage/review'))
        gh.land_spec(1)
        pr = gh.open_pr(1, head='b' * 40)
        gh.set_checks('b' * 40)
        gh.review(pr, 'bot-review', 'APPROVED')
        d = flow.decide(flow.facts(gh, cfg, gh.issue(1), gh.me), cfg)
        self.assertEqual((d['stage'], d['waiting']), ('human', 'merge'))
        self.assertIn('an owner', d['note'])
        cfg['owner_approval'] = 'risk'
        self.assertNotIn('an owner', flow.decide(flow.facts(gh, cfg, gh.issue(1), gh.me), cfg)['note'])


class ChecksOnTheMachine(unittest.TestCase):
    """checks_on: machine moves the scan and test gates to the checks machine; the runner's and the agents' accounts
    never count for them."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['accounts']['merger'] = 'bot-merge'
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/gate'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1, head='b' * 40)
        self.head = 'b' * 40

    def checks(self):
        return flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me)['checks']

    def test_by_default_the_runners_gates_count(self):
        self.gh.set_checks(self.head)  # posted by the runner account
        self.assertEqual(self.checks(), 'pass')

    def test_with_the_machine_only_the_machines_account_counts(self):
        self.cfg['checks_on'] = 'machine'
        self.gh.set_checks(self.head)  # the runner's own account, and a builder's: ignored
        self.assertEqual(self.checks(), 'pending')
        for ctx in ('factory/scan', 'factory/test'):
            self.gh.post_status(self.head, ctx, 'success', 'machine', creator='bot-merge')
        self.assertEqual(self.checks(), 'pass')


class ChecksAndReviews(unittest.TestCase):
    """T7: a plain build needs a clean check by the building side; a risky one also needs the planning side's review;
    a check is a review whose first line says so."""

    CHECK, REVIEW = 'Factory check: build_checker\nthe tests pass', 'Factory review: reviewer2\nlooks right'

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)

    def card(self, risky=False):
        labels = ('factory', 'stage/review') + (('risk/security',) if risky else ())
        self.gh.add_issue(1, CARD, labels=labels)
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1, head='b' * 40)
        self.gh.set_checks('b' * 40)

    def decide(self):
        return flow.decide(flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me), self.cfg)

    def test_a_plain_build_is_sent_to_the_checker_not_the_planning_side_and_a_clean_check_is_enough(self):
        self.card()
        self.assertEqual(self.decide()['run'], 'build_checker')
        self.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        d = self.decide()
        self.assertEqual(
            (d['stage'], d['run'], d['waiting']), ('human', None, 'merge')
        )  # reaches the owner, no primary run

    def test_a_risky_build_needs_the_primary_side_to_approve_the_same_version_too(self):
        self.card(risky=True)
        self.assertEqual(self.decide()['run'], 'build_checker')
        self.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertEqual(self.decide()['run'], 'reviewer2')  # two reviewer accounts: the second is the primary review
        self.gh.review(self.pr, 'bot-review2', 'APPROVED', self.REVIEW)
        self.assertIn('waiting for a person to merge', self.decide()['note'])

    def test_a_new_commit_voids_the_check(self):
        self.card()
        self.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.gh.push(self.pr, 'c' * 40)
        self.gh.set_checks('c' * 40)
        self.assertEqual(self.decide()['run'], 'build_checker')

    def test_a_check_that_asks_for_changes_sends_the_card_back_and_counts(self):
        self.card()
        self.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED', self.CHECK + '\n' + BLOCKER)
        d = self.decide()
        self.assertEqual((d['stage'], d['run'], d['bump']), ('build', 'builder', ('fails', 'rounds')))

    def test_a_later_review_by_the_same_account_does_not_erase_the_check(self):
        self.card(risky=True)
        self.cfg['accounts']['reviewer2'] = ''  # one reviewer account: its check and its review are both needed
        self.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)
        self.gh.review(self.pr, 'bot-review', 'APPROVED', 'Factory review: reviewer\nlooks right')
        self.assertIn('waiting for a person to merge', self.decide()['note'])

    def test_with_one_reviewer_account_and_one_model_family_a_risky_card_is_refused_in_plain_words(self):
        self.card(risky=True)
        self.cfg['accounts']['reviewer2'] = ''
        self.cfg['models']['secondary']['family'] = self.cfg['models']['primary']['family']
        self.gh.review(
            self.pr, 'bot-review', 'APPROVED', self.CHECK
        )  # the check is clean; the second look cannot be had
        d = self.decide()
        self.assertEqual(d['stage'], 'human')
        self.assertIn('two reviewer accounts, or one account and two different model families', d['note'])
        self.assertEqual(
            flow.review_kind('Factory check: build_checker\nx'),
            ('check', 'build_checker'),
        )
        self.assertEqual(flow.review_kind('Factory review: reviewer\nx'), ('review', 'reviewer'))
        self.assertEqual(flow.review_kind('looks good'), ('', ''))  # no marker: neither a check nor a review


if __name__ == '__main__':
    unittest.main()
