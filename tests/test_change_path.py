"""T14: a changed requirement reopens exactly the work that served it. Through the runner's step (the card goes back
to the spec step with its approvals void, the others keep theirs), `factory change impact`, the plan check's
follow-up rule and the one-change-at-a-time rule, on a real repository."""

import copy
import json
import unittest
from unittest import mock

import test_plan as tp

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import agents, flow, plan, runner
from sfk.common import FactoryError

PRD3 = tp.PRD.replace(
    '- R-2: an export of 10,000 rows finishes in 5 seconds\n',
    '- R-2: an export of 10,000 rows finishes in 5 seconds\n- R-3: an export keeps the column order\n',
)
WAVE3 = tp.wave([tp.task('A', ['R-1']), tp.task('B', ['R-2']), tp.task('C', ['R-3'])], reqs=('R-1', 'R-2', 'R-3'))


def no_gate(gh, cfg, root, f):
    return False


class Repo(unittest.TestCase):
    """Three requirements, three wave tasks, and a main that holds them."""

    def repo(self, **extra):
        self.tmp, self.root = repo_with_origin()
        files = {
            'docs/plan/requirement.md': tp.REQUIREMENT,
            plan.PRD: PRD3,
            'docs/plan/wave-1.json': WAVE3,
            'README.md': tp.README,
        }
        files.update(extra)
        write(self.root, files)
        commit_all(self.root, 'plan')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.cfg = copy.deepcopy(CFG)
        self.cfg['main'] = 'main'

    def edit_prd(self, old, new):
        path = self.root / plan.PRD
        path.write_text(path.read_text().replace(old, new))

    def land(self, **files):
        write(self.root, files)
        commit_all(self.root, 'a change')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')


class Signatures(Repo):
    def sig(self, key):
        return plan.requirement_signature(self.root, 'origin/main', self.cfg, key)

    def test_a_card_signature_changes_only_when_a_requirement_it_serves_changes(self):
        self.repo()
        a, b, c = (self.sig('wave-1/' + k) for k in 'ABC')
        self.assertEqual(sorted(k for k in a if not k.startswith(('task:', '_'))), ['R-1'])
        self.land(**{plan.PRD: PRD3.replace('R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows')})
        self.assertEqual(self.sig('wave-1/A'), a)
        self.assertNotEqual(self.sig('wave-1/B'), b)
        self.assertEqual(self.sig('wave-1/C'), c)

    def test_a_requirement_that_is_retired_or_gone_reads_as_such(self):
        self.repo()
        self.land(**{plan.PRD: PRD3.replace('- R-3: an export keeps the column order', '- R-3 (retired): not needed')})
        self.assertEqual(self.sig('wave-1/C')['R-3'], 'retired')
        self.assertIsNone(self.sig('wave-1/Z'))


class Cards(Repo):
    """Three open cards, one per requirement, each with an approved spec pull request."""

    def setUp(self):
        self.repo()
        self.gh = FakeGitHub()
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: self.root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: self.root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.ran = []
        for n, key in enumerate(('A', 'B', 'C'), 1):
            body = (
                '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n\nWave task: wave-1/%s\n'
            )
            self.gh.add_issue(n, body % key, labels=[self.cfg['label'], 'stage/spec'])
            pr = self.gh.open_pr(n, spec=True, head='%040x' % (n * 16))
            self.gh.set_checks(pr['head']['sha'])
            self.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')

    def launch(self, cfg, role, text, cwd, log_dir):
        self.ran.append(role)
        return True, None

    def tick(self):
        return runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate)

    def state(self, n):
        return flow.read_state(self.gh.comments(n), self.cfg['accounts']['runner'])[1]

    def approved(self, n):
        sp = self.gh.prs_for_branch(flow.spec_branch(n))[-1]
        return [r['state'] for r in self.gh.reviews(sp['number'])]

    def test_changing_one_requirement_of_three_sends_back_only_the_card_that_serves_it(self):
        self.tick()  # the cards are seen under the requirements as they are
        self.assertEqual(sorted(k for k in self.state(2)['req_sig'] if not k.startswith(('task:', '_'))), ['R-2'])
        self.land(**{plan.PRD: PRD3.replace('R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows')})
        self.ran.clear()
        out = self.tick()
        self.assertEqual(self.ran, ['spec_writer'], out)  # the card of R-2 writes its spec again
        self.assertTrue(any('#2' in x and 'requirement R-2 changed' in x for x in out), out)
        self.assertEqual(self.approved(2), ['DISMISSED'])  # its approval is void
        self.assertEqual(self.approved(1), ['APPROVED'])  # the other two keep theirs
        self.assertEqual(self.approved(3), ['APPROVED'])
        self.assertNotIn('parked', self.state(2))
        self.assertEqual(
            self.state(2)['req_sig'], plan.requirement_signature(self.root, 'origin/main', self.cfg, 'wave-1/B')
        )

    def test_a_card_that_serves_untouched_requirements_keeps_its_stage_and_runs_nothing(self):
        self.tick()
        self.land(**{'README.md': tp.README + 'More words.\n'})
        self.ran.clear()
        out = self.tick()
        self.assertFalse([x for x in out if 'changed on main' in x], out)
        self.assertEqual([self.approved(n) for n in (1, 2, 3)], [['APPROVED']] * 3)

    def test_a_card_whose_spec_has_landed_is_re_cut_by_the_planning_side_and_its_build_approvals_are_void(self):
        manifest = {
            'docs/tasks/2/task.json': json.dumps(
                {'id': '2', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true'}
            )
        }
        self.land(**manifest)
        sp = self.gh.prs_for_branch(flow.spec_branch(2))[-1]
        self.gh.merge(sp, 'a-person')
        build = self.gh.open_pr(2, head='%040x' % 99)
        self.gh.set_checks(build['head']['sha'])
        self.gh.review(build, 'bot-review', 'APPROVED', 'Factory check: build_checker\nok')
        with mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: tid == '2'):
            self.tick()
            self.land(**{plan.PRD: PRD3.replace('R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows')})
            self.ran.clear()
            out = self.tick()
        self.assertEqual(self.ran, ['recut'], out)
        self.assertEqual([r['state'] for r in self.gh.reviews(build['number'])], ['DISMISSED'])
        self.assertFalse(self.state(2).get('recut_used'))  # the ladder's own one re-cut is still there


class FollowUp(Repo):
    """A landed task is never reopened: its changed requirement needs a task that is not landed."""

    def landed_a(self):
        manifest = {
            'docs/tasks/1/task.json': json.dumps(
                {'id': '1', 'kind': 'behaviour', 'paths': ['src/**'], 'accept': 'true', 'wave_task': 'wave-1/A'}
            )
        }
        self.land(**manifest)
        self.land(**{'x': 'y'})
        git_(self.root, 'commit', '-q', '--allow-empty', '-m', 'Graded.\n\nTask: 1')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')

    def problems(self, wave):
        self.edit_prd('R-1: a user can export a report as CSV', 'R-1: a user can export a report as CSV or JSON')
        write(self.root, {'docs/plan/wave-1.json': wave})
        return plan.check(self.root, 'origin/main')

    def test_a_change_to_a_requirement_a_landed_task_served_with_no_new_task_is_refused(self):
        self.repo()
        self.landed_a()
        out = self.problems(WAVE3)
        self.assertTrue(any('R-1 changed' in x and 'wave-1/A' in x and plan.PRD in x for x in out), out)

    def test_a_follow_up_task_that_names_the_requirement_satisfies_the_rule(self):
        self.repo()
        self.landed_a()
        more = tp.wave(
            [tp.task('A', ['R-1']), tp.task('B', ['R-2']), tp.task('C', ['R-3']), tp.task('D', ['R-1'])],
            reqs=('R-1', 'R-2', 'R-3'),
        )
        self.assertEqual([x for x in self.problems(more) if 'changed' in x], [])

    def test_a_change_to_a_requirement_no_landed_task_served_needs_no_follow_up(self):
        self.repo()
        self.assertEqual([x for x in self.problems(WAVE3) if 'changed' in x], [])


class Impact(Repo):
    def test_it_lists_for_each_changed_requirement_its_tasks_cards_and_approvals(self):
        self.repo()
        gh = FakeGitHub()
        gh.me = 'runner-person'
        body = '## Goal\nx\n\n## Acceptance\n- y\n\nWave task: wave-1/B\n'
        gh.add_issue(7, body, labels=[self.cfg['label'], 'stage/spec'])
        gh.issues_[7]['user'] = {'login': 'runner-person'}
        pr = gh.open_pr(7, spec=True)
        gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.edit_prd('R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows')
        seen = []
        lines = plan.impact(self.root, dict(self.cfg, project='new'), gh, out=seen.append)
        self.assertEqual(lines, seen)
        self.assertEqual(lines[0], 'R-2 changed')
        self.assertIn('wave-1/B (open card #7)', lines[1])
        self.assertIn('docs/tasks/7/', lines[1])
        self.assertIn('tests/acceptance/7/', lines[1])
        self.assertIn('bot-review', lines[1])
        self.assertEqual(len(lines), 2)  # R-1 and R-3 did not change: their tasks are not listed

    def test_with_nothing_changed_it_says_so(self):
        self.repo()
        self.assertIn('no requirement changed', plan.impact(self.root, self.cfg, None, out=lambda x: None)[0])


class OneAtATime(Repo):
    def test_a_second_change_of_requirements_waits_and_says_for_which_pull_request(self):
        self.repo()
        gh = FakeGitHub()
        self.edit_prd('R-1: a user can export a report as CSV', 'R-1: a user can export a report as CSV or JSON')
        with mock.patch('sfk.answers.unanswered', lambda *a: []):  # this test is not about the names
            plan.open_change(self.root, self.cfg, gh, 'plan', out=lambda x: None)
            self.edit_prd('R-2: an export of 10,000 rows', 'R-2: an export of 20,000 rows')
            with self.assertRaises(FactoryError) as e:
                plan.open_change(self.root, self.cfg, gh, 'plan', out=lambda x: None)
        self.assertIn(
            'plan pull request #2', str(e.exception)
        )  # one sequence: the card is issue 1, its pull request is 2
        self.assertEqual(len(gh.created_prs), 1)


if __name__ == '__main__':
    unittest.main()
