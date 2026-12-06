"""Phase 2: task manifests, the merge job, the risk table, parent close, landed
work and the PRD table, the deploy gate, hosted templates, doctor's protection report
, history checks and branch binding. Real git repositories with a local bare origin; an
in-memory GitHub whose merges land real squash commits."""

import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

import factory
from onboarding import setup
from test_plan import GOOD as WAVE_TEXT
from test_plan import PRD as PRD_TEXT
from test_plan import README as README_TEXT
from test_plan import REQUIREMENT as REQUIREMENT_TEXT

from fake import CFG
from helpers import ID
from repo_helpers import RULES, Project, commit_all, git_, manifest, write
from sfk import mergejob, tasks
from sfk.common import DEFAULTS, FactoryError, merge, rule_problems

KIT = Path(__file__).resolve().parent.parent

FEATURE = manifest('T1', ['src/**'], 'test -f src/feature.txt')


class Manifests(unittest.TestCase):
    """Task manifests."""

    def test_the_example_passes_and_a_missing_accept_fails(self):
        self.assertEqual(tasks.lint_dir(KIT / 'templates' / 'task' / 'EXAMPLE'), [])
        d = Path(tempfile.mkdtemp()) / 'T9'
        d.mkdir()
        (d / 'contract.md').write_text('# T9\n')
        m = json.loads((KIT / 'templates' / 'task' / 'EXAMPLE' / 'task.json').read_text())
        m['id'] = 'T9'
        del m['accept']
        (d / 'task.json').write_text(json.dumps(m))
        self.assertTrue(any('accept is missing' in p for p in tasks.lint_dir(d)))

    def test_schema_problems_are_named(self):
        good = json.loads((KIT / 'templates' / 'task' / 'EXAMPLE' / 'task.json').read_text())
        self.assertEqual(tasks.manifest_problems(good), [])
        cases = {
            'kind': ('kind', 'feature', 'kind must be one of'),
            'paths': ('paths', ['../etc/**'], 'stay inside it'),
            'extra': ('owner', 'me', "unknown field 'owner'"),
            'reserved': ('id', 'X.s', 'reserved'),
            'risk': ('risk', 'security', 'risk must be a list'),
        }
        for name, (k, v, want) in cases.items():
            m = dict(good, **{k: v})
            self.assertTrue(any(want in p for p in tasks.manifest_problems(m)), (name, tasks.manifest_problems(m)))
        self.assertIn('task.json must hold a JSON object', tasks.manifest_problems([]))

    def test_folder_must_match_id_and_contract_is_required(self):
        root = Path(tempfile.mkdtemp())
        d = root / 'docs' / 'tasks' / 'T2'
        d.mkdir(parents=True)
        (d / 'task.json').write_text(json.dumps(manifest('T1', ['a/**'], 'true')['docs/tasks/T1/task.json']))
        bad = tasks.lint_dir(d)
        self.assertTrue(any('does not match its folder' in p for p in bad))
        self.assertTrue(any('contract.md: missing' in p for p in bad))

    def test_cli_exit_codes(self):
        import factory

        p = Project(files=FEATURE)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(p.root)}), redirect_stdout(io.StringIO()):
            self.assertEqual(factory.main(['task-lint']), 0)
            (p.root / 'docs/tasks/T1/contract.md').write_text('')
            self.assertEqual(factory.main(['task-lint']), 1)

    def test_an_invalid_manifest_on_main_refuses(self):
        p = Project(files={'docs/tasks/T1/task.json': '{"id": "T1"}', 'docs/tasks/T1/contract.md': 'x'})
        lines, _ = p.run()
        self.assertEqual(lines, [])  # no PR yet
        with self.assertRaises(FactoryError) as e:
            tasks.manifests_at(p.root, 'origin/main')
        self.assertIn('accept is missing', str(e.exception))


@slow
class MergeJob(unittest.TestCase):
    """Steps 1-9 with rules from main."""

    def setUp(self):
        self.p = Project(files=FEATURE)

    def test_a_good_behaviour_pr_is_graded_and_merged_with_its_trailer(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, _ = self.p.run()
        self.assertIn('merged: Task: T1', lines[0])
        gh = self.p.gh
        self.assertEqual(gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'success')
        n, sha, title, msg = gh.merges[0]
        self.assertEqual(sha, pr['head']['sha'])  # the head-match guard names the graded head
        self.assertTrue(msg.endswith('Task: T1'))
        self.assertIn('T1', self.p.landed())

    def test_person_mode_grades_and_waits_for_a_person(self):
        self.p.main_commit(
            'person',
            {
                '.factory/config.json': dict(
                    json.loads((self.p.root / '.factory/config.json').read_text()), merge_mode='person'
                )
            },
        )
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, _ = self.p.run()
        self.assertIn('waiting for a person', lines[0])
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('merge_mode person', self.p.gh.status_of(pr['head']['sha'], mergejob.MERGE)['description'])

    def test_out_of_scope_file_is_refused(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'x', 'lib/other.py': 'y = 1\n'})
        lines, _ = self.p.run()
        self.assertIn('lib/other.py is outside the paths of task T1', lines[0])
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'failure')
        self.assertEqual(self.p.gh.merges, [])

    def test_behaviour_task_may_not_touch_acceptance_tasks_or_factory_paths(self):
        self.p.main_commit('wide', manifest('T2', ['**'], 'true'))
        for path in ('tests/acceptance/test_x.sh', 'docs/tasks/T2/task.json', '.factory/config.json', 'kit/x.py'):
            pr = self.p.pr('T2', {path: '{}'}, msg=path)
            lines, _ = self.p.run()
            self.assertIn('%s is not changeable by a behaviour task' % path, lines[-1], path)
            pr['state'] = 'closed'

    def test_rules_come_from_main_not_from_the_pr_or_this_checkout(self):
        # the PR widens its own manifest: refused (docs/tasks is not changeable) and the wider paths are not used
        wider = manifest('T1', ['**'], 'true')
        pr = self.p.pr('T1', dict(wider, **{'lib/x.py': 'x'}))
        lines, _ = self.p.run()
        self.assertIn('lib/x.py is outside the paths of task T1', lines[0])
        pr['state'] = 'closed'
        # a config on this machine that would skip review is ignored: the rules are main's
        local = json.loads((self.p.root / '.factory/config.json').read_text())
        local['risk_policy'] = {'security': 'none', 'none': 'none'}
        cfg = mergejob.rules_config(self.p.root, 'origin/main', merge(DEFAULTS, local))
        self.assertEqual(cfg['risk_policy']['security'], 'two')

    def test_failing_accept_is_reported_once_per_head(self):
        pr = self.p.pr('T1', {'src/other.txt': 'no feature\n'})
        lines, _ = self.p.run()
        self.assertIn('grade failed: accept of task T1 failed', lines[0])
        head = pr['head']['sha']
        self.assertEqual(self.p.gh.status_of(head, mergejob.GRADER)['state'], 'failure')
        c = self.p.gh.comments(pr['number'])
        self.assertEqual(len(c), 1)
        self.assertIn('$ test -f src/feature.txt', c[0]['body'])
        lines, _ = self.p.run()  # same head: no second grade, no second comment
        self.assertIn('waiting for a new head', lines[0])
        self.assertEqual(len(self.p.gh.comments(pr['number'])), 1)
        new = self.p.branch('task/T1', {'src/feature.txt': 'now\n'}, base='task/T1')
        self.p.gh.push(pr, new)
        lines, _ = self.p.run()
        self.assertIn('merged', lines[0])

    def test_a_failed_grade_holds_only_for_the_main_it_failed_on(self):
        self.p.pr('T1', {'src/other.txt': 'x\n'})
        self.assertIn('grade failed', self.p.run()[0][0])
        self.assertIn('waiting for a new head', self.p.run()[0][0])  # same head, same main: not graded again
        self.p.main_commit('feature lands', {'src/feature.txt': 'x\n'})  # main moves; the head is unchanged
        lines, _ = self.p.run()
        self.assertNotIn('waiting for a new head', lines[0])  # a new main: the same head is taken up again
        self.assertIn('behind main', lines[0])

    def test_a_grade_that_fails_once_and_passes_once_goes_on_marked_unstable_with_both_results(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        with mock.patch.object(mergejob, 'grade', side_effect=['test_cmd failed', '']) as graded:
            lines, _ = self.p.run()
        self.assertEqual(graded.call_count, 2)
        self.assertIn('merged: Task: T1', lines[0])
        head = pr['head']['sha']
        self.assertEqual(self.p.gh.status_of(head, mergejob.GRADER)['state'], 'success')  # no failure was counted
        unstable = self.p.gh.status_of(head, mergejob.UNSTABLE)
        self.assertIn('failed once', unstable['description'])
        self.assertIn('test_cmd failed', unstable['description'])
        self.assertIn('passed once', unstable['description'])

    def test_a_grade_that_fails_twice_is_run_no_third_time_and_names_the_first_failing_line(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

        def grade(work, main_sha, rules, manifests, landed, cfg, log):
            log.append('FAIL: test_x (tests.T)')
            return 'test_cmd failed'

        with mock.patch.object(mergejob, 'grade', side_effect=grade) as graded:
            lines, _ = self.p.run()
            self.assertEqual(graded.call_count, 2)  # the run and its one second look
            self.assertIn('grade failed', lines[0])
            self.p.run()
            self.assertEqual(graded.call_count, 2)  # the same head is not graded again
        text = self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['description']
        self.assertIn('FAIL: test_x (tests.T)', text)
        self.assertIn(mergejob.line_tag('FAIL: test_x (tests.T)'), text)

    def own_pass(self, sha, n, main):
        """A passing grade on `sha` from the job's own account, as if graded for PR `n` on `main`."""
        self.p.gh.statuses_.setdefault(sha, []).insert(
            0,
            {
                'context': mergejob.GRADER,
                'state': 'success',
                'description': '%s (risk: none)' % mergejob.passed(n, main),
                'creator': {'login': self.p.gh.me},
            },
        )

    def test_a_pass_for_pr_10_is_not_the_grade_of_pr_1(self):
        # K64-EXACT-PR-GRADE: "for #1" is a prefix of "for #10"; the identity is parsed and compared whole
        pr = self.p.pr('T1', {'src/other.txt': 'x'})  # fails its accept
        self.assertEqual(pr['number'], 1)
        self.own_pass(pr['head']['sha'], 10, git_(self.p.root, 'rev-parse', 'origin/main'))
        lines, _ = self.p.run()
        self.assertIn('grade failed: accept of task T1 failed', lines[0])  # graded itself: the pass was not reused
        self.assertEqual(self.p.gh.merges, [])
        self.assertTrue(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['description'].startswith('#1 main '))

    def test_a_pass_on_a_short_or_other_main_is_not_reused(self):
        pr = self.p.pr('T1', {'src/other.txt': 'x'})
        main = git_(self.p.root, 'rev-parse', 'origin/main')
        for other in (main[:12], main[:39], 'f' * 40):
            self.own_pass(pr['head']['sha'], pr['number'], other)
            with mock.patch.object(mergejob, 'grade', wraps=mergejob.grade) as graded:
                lines, _ = self.p.run()
            self.assertEqual(graded.call_count, 2, other)  # graded itself: the failed run and its one second look
            self.assertIn('grade failed', lines[0])
            self.assertEqual(self.p.gh.merges, [])

    def test_the_same_prs_pass_on_the_same_main_is_reused(self):
        self.p.main_commit(
            'person',
            {
                '.factory/config.json': dict(
                    json.loads((self.p.root / '.factory/config.json').read_text()), merge_mode='person'
                )
            },
        )
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        with mock.patch.object(mergejob, 'grade', wraps=mergejob.grade) as graded:
            self.assertIn('waiting for a person', self.p.run()[0][0])
            self.assertIn('waiting for a person', self.p.run()[0][0])
        self.assertEqual(graded.call_count, 1)  # the second pass reads its own exact grade and does not grade again

    def test_grade_identity_is_exact(self):
        main = 'a' * 40
        ok = {'state': 'success', 'description': mergejob.passed(1, main) + ' (risk: none)'}
        self.assertTrue(mergejob.grade_for(ok, ('success',), 1, main))
        for n, sha in ((10, main), (2, main), (1, 'b' * 40)):
            self.assertFalse(mergejob.grade_for(ok, ('success',), n, sha), (n, sha))
        self.assertFalse(mergejob.grade_for(dict(ok, description=mergejob.passed(10, main)), ('success',), 1, main))
        self.assertFalse(mergejob.grade_for(dict(ok, state='failure'), ('success',), 1, main))
        bad = {'state': 'failure', 'description': mergejob.bound(10, main, 'accept failed')}
        self.assertTrue(mergejob.grade_for(bad, ('failure', 'error'), 10, main))
        self.assertFalse(mergejob.grade_for(bad, ('failure', 'error'), 1, main))
        self.assertFalse(mergejob.grade_for(dict(bad, description='#1 main %s: x' % main[:12]), ('failure',), 1, main))

    def test_a_tag_named_origin_main_does_not_move_the_graded_main(self):
        old = git_(self.p.root, 'rev-parse', 'origin/main')
        self.p.main_commit('newer main', {'src/feature.txt': 'x\n'})
        git_(self.p.root, 'fetch', '-q', 'origin')
        pr = self.p.pr('T1', {'src/two.txt': 'y\n'})
        git_(self.p.root, 'tag', 'origin/main', old)  # `origin/main` alone would now name the tag, not the remote
        self.assertEqual(
            mergejob.fetch(self.p.root, 'main', pr), git_(self.p.root, 'rev-parse', 'refs/remotes/origin/main')
        )
        self.assertNotEqual(mergejob.fetch(self.p.root, 'main', pr), old)

    def test_a_status_posted_by_another_account_is_not_the_grade(self):
        pr = self.p.pr('T1', {'src/other.txt': 'x'})
        main = git_(self.p.root, 'rev-parse', 'origin/main')[:12]
        self.p.gh.statuses_.setdefault(pr['head']['sha'], []).insert(
            0,
            {
                'context': mergejob.GRADER,
                'state': 'success',
                'description': 'passed on main ' + main,
                'creator': {'login': 'bot-build'},
            },
        )
        self.own_pass(pr['head']['sha'], pr['number'], git_(self.p.root, 'rev-parse', 'origin/main'))
        self.p.gh.statuses_[pr['head']['sha']][0]['creator'] = {'login': 'bot-build'}  # exact identity, wrong account
        with mock.patch.object(mergejob, 'grade', wraps=mergejob.grade) as graded:
            lines, _ = self.p.run()
        self.assertEqual(graded.call_count, 2)  # cannot skip grading: the run and its one second look
        self.assertIn('grade failed', lines[0])
        self.assertEqual(self.p.gh.merges, [])  # cannot merge the failing task

    def test_landed_task_accept_reruns_on_every_merge(self):
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.main_commit('T2', manifest('T2', ['src/**'], 'true'))
        self.p.pr('T2', {'src/feature.txt': None, 'src/two.txt': 'y'})
        lines, _ = self.p.run()
        self.assertIn('accept of landed task T1 failed', lines[0])

    def test_a_landed_task_whose_manifest_is_gone_refuses(self):
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.main_commit('manifest removed', {'docs/tasks/T1/task.json': None})
        self.p.main_commit('T2', manifest('T2', ['src/**'], 'true'))
        self.p.pr('T2', {'src/two.txt': 'y'})
        self.assertIn('landed task T1 has no manifest on main', self.p.run()[0][0])

    def test_an_exact_restore_of_a_lost_manifest_is_graded_and_lands(self):
        old = manifest('T1', ['src/**'], 'test -f src/feature.txt')
        self.p.main_commit('T1 spec', old)
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.main_commit('manifest removed', {'docs/tasks/T1/task.json': None})
        self.p.main_commit('T2', manifest('T2', ['src/**'], 'true'))
        self.p.pr(
            'T2',
            {'src/two.txt': 'y', 'src/feature.txt': None, 'docs/tasks/T1/task.json': old['docs/tasks/T1/task.json']},
        )
        self.assertIn('accept of landed task T1 failed', self.p.run()[0][0])  # restored, so its accept runs again

    def test_a_changed_restore_of_a_lost_manifest_is_out_of_scope(self):
        old = manifest('T1', ['src/**'], 'test -f src/feature.txt')
        self.p.main_commit('T1 spec', old)
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.main_commit('manifest removed', {'docs/tasks/T1/task.json': None})
        self.p.main_commit('T2', manifest('T2', ['src/**'], 'true'))
        weaker = manifest('T1', ['src/**'], 'true')['docs/tasks/T1/task.json']
        self.p.pr('T2', {'src/two.txt': 'y', 'docs/tasks/T1/task.json': weaker})
        self.assertIn('out of scope: docs/tasks/T1/task.json', self.p.run()[0][0])

    def test_a_restore_follows_mains_own_history_not_a_merged_side_branch(self):
        from repo_helpers import commit_all, git_, write

        strict = manifest('T1', ['src/**'], 'test -f src/feature.txt')
        weak = manifest('T1', ['src/**'], 'true')
        self.p.main_commit('T1 spec', strict)
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.branch('side', weak, msg='weaken')
        git_(self.p.root, 'checkout', '-q', 'side')
        write(self.p.root, {'docs/tasks/T1/task.json': None})
        commit_all(self.p.root, 'delete')
        git_(self.p.root, 'checkout', '-q', 'main')
        git_(self.p.root, 'merge', '-q', '--no-ff', '--no-edit', 'side')
        git_(self.p.root, 'push', '-q', 'origin', 'main')
        self.p.main_commit('T2', manifest('T2', ['src/**'], 'true'))
        self.p.pr(
            'T2',
            {'src/two.txt': 'y', 'src/feature.txt': None, 'docs/tasks/T1/task.json': weak['docs/tasks/T1/task.json']},
        )
        self.assertIn('out of scope: docs/tasks/T1/task.json', self.p.run()[0][0])
        self.p.pr(
            'T2',
            {'src/two.txt': 'y', 'src/feature.txt': None, 'docs/tasks/T1/task.json': strict['docs/tasks/T1/task.json']},
        )
        self.assertIn('accept of landed task T1 failed', self.p.run()[0][-1])

    def test_a_change_that_deletes_a_landed_manifest_is_out_of_scope(self):
        self.p.main_commit('T1 spec', manifest('T1', ['src/**'], 'true'))
        self.p.main_commit('T1 landed\n\nTask: T1', {'src/feature.txt': 'x'})
        self.p.main_commit('T2', manifest('T2', ['src/**', 'docs/tasks/T1/**'], 'true'))
        self.p.pr('T2', {'src/two.txt': 'y', 'docs/tasks/T1/task.json': None})
        self.assertIn('out of scope: docs/tasks/T1/task.json is not changeable', self.p.run()[0][0])

    def test_a_branch_behind_main_is_updated_then_graded_and_merged(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})  # protection requires an up-to-date branch
        lines, _ = self.p.run()
        self.assertIn('is behind main', lines[0])
        self.assertEqual((self.p.gh.merges, len(self.p.gh.updates)), ([], 1))
        self.assertNotEqual(pr['head']['sha'], self.p.gh.updates[0][1])  # a new head, graded and reviewed again
        lines, _ = self.p.run()
        self.assertIn('merged: Task: T1', lines[0])

    def test_an_approval_carries_over_the_jobs_clean_update_from_main(self):
        self.p.main_commit('one review', {'.factory/config.json': dict(RULES, risk_policy={'none': 'reviewer'})})
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        self.assertIn('is behind main', self.p.run()[0][0])
        self.assertNotEqual(pr['head']['sha'], self.p.gh.updates[0][1])  # a new head: graded again, not re-reviewed
        self.assertIn('merged: Task: T1', self.p.run()[0][0])

    def up_to_date_off(self):
        prot = self.p.gh.protection('main')
        self.p.gh.protected = dict(prot, required_status_checks=dict(prot['required_status_checks'], strict=False))

    def test_k1_with_up_to_date_off_a_branch_behind_main_merges_its_approved_head_unchanged(self):
        self.p.main_commit('one review', {'.factory/config.json': dict(RULES, risk_policy={'none': 'reviewer'})})
        self.up_to_date_off()
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        lines, _ = self.p.run()
        self.assertIn('merged: Task: T1', lines[0])
        self.assertEqual(self.p.gh.updates, [])  # no push by the job, so the approval of this head still counts
        self.assertEqual(self.p.gh.merges[0][1], pr['head']['sha'])

    def test_k1_mutant_up_to_date_off_still_grades_on_mains_tip(self):
        # main moves to a state the PR's change breaks: the composed grade fails though the head alone passes
        self.p.main_commit('T1 spec', manifest('T1', ['src/**'], 'test ! -f src/clash.txt'))
        self.up_to_date_off()
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.main_commit('main adds a clash', {'src/clash.txt': 'x\n'})
        lines, _ = self.p.run()
        self.assertNotIn('merged', lines[0])
        self.assertEqual(self.p.gh.merges, [])

    def test_k1_main_moving_after_grading_grades_again_then_merges_the_unchanged_head(self):
        self.up_to_date_off()
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        real, calls = mergejob.fetch, []

        def fetch(*a, **kw):
            calls.append(1)
            if len(calls) == 2:  # main moves between grading and merging
                self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
            return real(*a, **kw)

        with mock.patch.object(mergejob, 'fetch', fetch):
            lines, out = self.p.run()
        self.assertIn('merged: Task: T1', lines[0])
        self.assertEqual(len([o for o in out if 'post factory/grader success' in o]), 2)  # graded on both mains
        self.assertEqual((self.p.gh.updates, self.p.gh.merges[0][1]), ([], pr['head']['sha']))

    def test_k1_a_behind_pr_with_a_conflict_is_refused_and_not_updated(self):
        self.up_to_date_off()
        self.p.main_commit('base', {'src/feature.txt': 'a\n'})
        self.p.pr('T1', {'src/feature.txt': 'pr\n'})
        self.p.main_commit('moved', {'src/feature.txt': 'main\n'})
        self.assertIn('git merge origin/main', self.p.run()[0][0])
        self.assertEqual((self.p.gh.updates, self.p.gh.merges), ([], []))

    def test_k1_mutant_a_merge_whose_tree_differs_from_the_graded_one_halts_the_job(self):
        from reporting import health

        self.up_to_date_off()
        self.p.main_commit('T2 spec', manifest('T2', ['src/**'], 'true'))
        real = self.p.gh.merge_pr

        def merge_and_more(*a):  # stands for GitHub writing a tree other than the composed one
            real(*a)
            return {'merged': True, 'sha': self.p.main_commit('extra', {'src/extra.txt': 'x\n'})}

        one = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        two = self.p.pr('T2', {'src/two.txt': 'two\n'})  # both open before the same pass
        self.assertLess(one['number'], two['number'])
        with mock.patch.object(self.p.gh, 'merge_pr', merge_and_more):
            lines, out = self.p.run()
        self.assertIn('merged, then HALTED', lines[0])
        self.assertIn('the job graded tree', lines[0])
        self.assertIn('the rest of this pass is not processed', lines[1])
        self.assertEqual(len(lines), 2)  # T2 was not processed in the pass that set the halt
        self.assertEqual([m[0] for m in self.p.gh.merges], [one['number']])
        self.assertFalse([o for o in out if '#%d' % two['number'] in o])
        self.assertIn('merge_job_halted', health.readings(self.p.root)['failing'])
        lines, _ = self.p.run()  # a later pass stays blocked
        self.assertEqual(lines, [lines[0]])
        self.assertIn('merge job HALTED, nothing merged', lines[0])
        self.assertEqual(len(self.p.gh.merges), 1)
        with mock.patch.object(factory, 'project_root', lambda: self.p.root), redirect_stdout(io.StringIO()) as o:
            self.assertEqual(factory.main(['merge-job', '--clear']), 0)
        self.assertIn('cleared: #', o.getvalue())
        self.assertNotIn('merge_job_halted', health.readings(self.p.root)['failing'])
        self.assertIn('merged: Task: T2', self.p.run()[0][-1])

    def test_k1_a_halt_set_while_a_pr_throws_still_stops_the_pass(self):
        self.p.main_commit('T2 spec', manifest('T2', ['src/**'], 'true'))
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.pr('T2', {'src/two.txt': 'two\n'})
        real = mergejob.process

        def boom(gh, cfg, root, pr, **kw):
            if pr['head']['ref'] == 'task/T1':
                mergejob.merge_halt_file(root).write_text('#1: set elsewhere\n')
                raise RuntimeError('unexpected')
            return real(gh, cfg, root, pr, **kw)

        with mock.patch.object(mergejob, 'process', boom):
            lines, _ = self.p.run()
        self.assertIn('error: RuntimeError', lines[0])
        self.assertIn('the rest of this pass is not processed', lines[1])
        self.assertEqual((len(lines), self.p.gh.merges), (2, []))

    def test_conflict_with_main_refuses_and_says_to_merge_main(self):
        self.p.main_commit('base', {'src/feature.txt': 'a\n'})
        self.p.pr('T1', {'src/feature.txt': 'pr\n'})
        self.p.main_commit('moved', {'src/feature.txt': 'main\n'})
        lines, _ = self.p.run()
        self.assertIn('git merge origin/main', lines[0])

    def test_graded_commands_get_no_token_and_a_timeout_fails(self):
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        conf.update(test_cmd='test -z "$FACTORY_MERGE_TOKEN" && test -z "$GH_TOKEN"')
        self.p.main_commit('cfg', {'.factory/config.json': conf})
        self.p.pr('T1', {'src/feature.txt': 'x'})
        with mock.patch.dict(os.environ, {'FACTORY_MERGE_TOKEN': 'm', 'GH_TOKEN': 'g'}):
            lines, _ = self.p.run()
        self.assertIn('merged', lines[0])
        conf.update(test_cmd='sleep 5', test_timeout_minutes=0.02)
        self.p.main_commit('cfg2', dict(manifest('T3', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        self.p.pr('T3', {'src/three.txt': 'x'})
        lines, _ = self.p.run()
        self.assertIn('test_cmd failed', lines[-1])
        self.assertIn('(timed out)', self.p.gh.comments(2)[-1]['body'])

    def test_grade_setup_runs_first_and_its_failure_fails_the_grade(self):
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        # the scratch worktree has no dependencies until the setup installs them
        conf.update(test_cmd='test -f deps/ok', grade_setup_cmd='mkdir -p deps && touch deps/ok')
        self.p.main_commit('cfg', {'.factory/config.json': conf})
        self.p.pr('T1', {'src/feature.txt': 'x'})
        self.assertIn('merged', self.p.run()[0][0])
        conf.update(grade_setup_cmd='exit 3')
        self.p.main_commit('cfg2', dict(manifest('T3', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        self.p.pr('T3', {'src/three.txt': 'x'})
        self.assertIn('grade_setup_cmd failed (exit 3)', self.p.run()[0][-1])

    def test_identify_needs_exactly_one_task_line(self):
        self.p.pr('T1', {'src/feature.txt': 'x'}, body='Task: T1\nTask: T2\n')
        lines, _ = self.p.run()
        self.assertIn('exactly one "Task: <id>" line (found 2)', lines[0])

    def test_a_body_citing_local_evidence_is_refused_until_fixed(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'x'}, body='Task: T1\n\nProof: /tmp/run/result.txt\n')
        lines, _ = self.p.run()
        self.assertIn('cites /tmp/run/result.txt: evidence must be a repo file at a commit or a GitHub check', lines[0])
        self.assertEqual(self.p.gh.merges, [])
        pr['body'] = (
            'Task: T1\n\nUnproven: nothing beyond the acceptance tests.\n'  # fixed without a new commit: graded at once
        )
        self.assertIn('merged: Task: T1', self.p.run()[0][0])

    def test_dry_run_writes_nothing(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'x'})
        lines, out = self.p.run(dry=True, gates=None)
        self.assertEqual(self.p.gh.statuses(pr['head']['sha']), [])
        self.assertEqual(self.p.gh.merges, [])
        self.assertTrue(any(x.startswith('would squash-merge') for x in out), out)

    def test_unprotected_main_is_not_merged_in_job_mode(self):
        self.p.gh.protected = False
        pr = self.p.pr('T1', {'src/feature.txt': 'x'})
        lines, _ = self.p.run()
        self.assertIn('not protected', lines[0])
        self.assertEqual(self.p.gh.merges, [])
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'success')

    def test_protection_that_lets_others_merge_is_not_enough(self):
        full = self.p.gh.protection('main')
        self.p.gh.protected = dict(full, restrictions={'users': [{'login': 'bot-merge'}, {'login': 'bot-build'}]})
        self.p.pr('T1', {'src/feature.txt': 'x'})
        lines, _ = self.p.run()
        self.assertIn('others may merge too: bot-build', lines[0])
        self.assertEqual(self.p.gh.merges, [])

    def test_local_grading_needs_an_isolated_job(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'x'})
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: ''}):
            real = dict(self.p.cfg(), mode='real')  # a practice project grades as the owner, a real one never does
            lines = mergejob.pass_once(self.p.gh, real, self.p.root, out=lambda *_: None)
            # a wrapper in a config file (on main, in a checkout) never counts: only the operator's environment
            cfg = dict(real, grade_wrapper=['env'], _wrapper=['env'])
            lines += mergejob.pass_once(self.p.gh, cfg, self.p.root, out=lambda *_: None)
        for ln in lines:
            self.assertIn('not graded: This project is marked as real work, but no container wrapper is set', ln)
        self.assertEqual(self.p.gh.statuses(pr['head']['sha']), [])
        env = {mergejob.WRAPPER_ENV: '["docker", "run", "-v", "{work}:/src", "img"]'}
        with mock.patch.object(mergejob, 'wrapper_refusal', lambda cfg: ''):  # how the argv is built; no docker here
            argv = mergejob.wrapped('make test', '/w', {'_wrapper': mergejob.wrapper_from_env(env)})
        self.assertEqual(argv, ['docker', 'run', '-v', '/w:/src', 'img', 'sh', '-c', 'make test'])
        for bad in ('docker run', '[]', '[""]', '[1]'):
            with self.assertRaises(FactoryError):
                mergejob.wrapper_from_env({mergejob.WRAPPER_ENV: bad})
        from sfk.common import config_problems

        self.assertTrue(any('FACTORY_GRADE_WRAPPER' in b for b in config_problems(dict(CFG, grade_wrapper=['env']))))

    def test_person_mode_reads_approvals_again_before_reporting_the_table_met(self):
        p = Project(files=manifest('T1', ['src/**'], 'true', risk=['security']))
        conf = json.loads((p.root / '.factory' / 'config.json').read_text())
        p.main_commit('person', {'.factory/config.json': json.dumps(merge(conf, {'merge_mode': 'person'}))})
        pr = p.pr('T1', {'src/a': '1'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.review(pr, 'bot-review2', 'APPROVED')
        real = mergejob.grade

        def grade_then_dismiss(*a, **k):
            p.gh.review(pr, 'bot-review2', 'DISMISSED')
            return real(*a, **k)

        with mock.patch.object(mergejob, 'grade', grade_then_dismiss):
            lines, _ = p.run()
        self.assertIn('waiting for approvals: security', lines[0])
        self.assertEqual(p.gh.status_of(pr['head']['sha'], mergejob.REVIEW)['state'], 'pending')
        self.assertTrue(p.gh.status_of(pr['head']['sha'], mergejob.REVIEW)['description'].startswith('need=two '))

    def test_an_approval_dismissed_during_grading_stops_the_merge(self):
        p = Project(files=manifest('T1', ['src/**'], 'true', risk=['security']))
        pr = p.pr('T1', {'src/a': '1'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.review(pr, 'bot-review2', 'APPROVED')
        real = mergejob.grade

        def grade_then_dismiss(*a, **k):
            p.gh.review(pr, 'bot-review2', 'DISMISSED')
            return real(*a, **k)

        with mock.patch.object(mergejob, 'grade', grade_then_dismiss):
            lines, _ = p.run()
        self.assertIn('waiting for approvals: security', lines[0])
        self.assertEqual(p.gh.merges, [])

    def test_rules_are_read_from_the_main_each_attempt_grades_against(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'x'})
        real = mergejob.fetch
        calls = []

        def fetch_and_tighten(root, main, pr_, strict=True):
            calls.append(1)
            if len(calls) == 2:  # main moves after grading and makes T1 owner-only
                self.p.main_commit(
                    'tighten',
                    {
                        '.factory/config.json': json.dumps(
                            merge(
                                json.loads((self.p.root / '.factory' / 'config.json').read_text()),
                                {'risk_policy': {'none': 'owner'}},
                            )
                        )
                    },
                )
            return real(root, main, pr_, strict)

        with mock.patch.object(mergejob, 'fetch', fetch_and_tighten):
            lines, _ = self.p.run()
        self.assertIn('waiting for approvals: none: an owner', lines[0])
        self.assertEqual(self.p.gh.merges, [])
        # the runner reads the requirement from a short code at the start of the description
        desc = self.p.gh.status_of(self.p.gh.prs[-1]['head']['sha'], mergejob.REVIEW)['description']
        self.assertTrue(desc.startswith('need=owner needs none: an owner'), desc)
        self.assertTrue(pr)

    def test_depends_must_be_landed(self):
        self.p.main_commit('T2', manifest('T2', ['lib/**'], 'true', depends=['T1']))
        self.p.pr('T2', {'lib/x': 'x'})
        lines, _ = self.p.run()
        self.assertIn('depends on T1, not landed yet', lines[0])


@slow
class SpecTasks(unittest.TestCase):
    """Step 6 of the merge job for spec tasks: each new acceptance test must fail; spec risk needs a reviewer."""

    def setUp(self):
        self.p = Project()
        self.spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh'))

    def test_a_malformed_spec_risk_refuses_that_pr_and_the_pass_goes_on(self):
        spec = dict(self.spec)
        spec['docs/tasks/T5/task.json'] = dict(spec['docs/tasks/T5/task.json'], risk=1)
        self.p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}))
        self.p.pr('T6', {'lib/x': 'x'})
        lines, _ = self.p.run()
        self.assertIn('risk must be a list of labels', lines[0])
        self.assertEqual(len(lines), 2)

    def test_one_prs_unexpected_error_does_not_stop_the_pass(self):
        from unittest import mock

        from sfk import mergejob

        self.p.pr('T6', {'lib/x': 'x'})
        self.p.pr('T7', {'lib/y': 'y'})
        real = mergejob.process

        def flaky(gh, cfg, root, pr, **kw):
            if pr['number'] == 1:
                raise TypeError('bad value')
            return real(gh, cfg, root, pr, **kw)

        with mock.patch.object(mergejob, 'process', flaky):
            lines, _ = self.p.run()
        self.assertEqual(lines[0], '#1 error: TypeError: bad value')
        self.assertEqual(len(lines), 2)

    def test_new_test_that_passes_is_refused(self):
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'exit 0\n'}))
        lines, _ = self.p.run()
        self.assertIn('passes before the code exists', lines[0])

    def test_new_test_that_cannot_run_is_refused(self):
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'no-such-command-anywhere\n'}))
        self.assertIn('could not run (exit 127): it must run and fail', self.p.run()[0][0])

    def test_new_test_whose_container_does_not_start_is_refused(self):
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'exit 125\n'}))
        self.assertIn('could not run (exit 125)', self.p.run()[0][0])

    def test_new_test_stopped_by_a_signal_is_refused(self):
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'kill -9 $$\n'}))
        self.assertIn('could not run (exit', self.p.run()[0][0])

    def test_failing_new_test_grades_then_waits_for_a_reviewer_then_lands(self):
        pr = self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}))
        lines, _ = self.p.run()
        self.assertIn('waiting for approvals: spec: one reviewer', lines[0])
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        lines, _ = self.p.run()
        self.assertIn('merged: Task: T5.s', lines[0])
        self.assertIn('T5.s', self.p.landed())
        # the behaviour task now has its rules on main and is graded by its accept
        self.p.pr('T5', {'src/t5': 'x'})
        lines, _ = self.p.run()
        self.assertIn('merged: Task: T5', lines[-1])

    def test_test_cmd_runs_without_acceptance_tests_so_a_spec_can_land(self):
        discover = 'for f in $(find tests -name "test_*.sh"); do sh "$f" || exit 1; done'
        self.p.main_commit('test_cmd', {'.factory/config.json': dict(RULES, test_cmd=discover)})
        pr = self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}))
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged: Task: T5.s', self.p.run()[0][0])
        # a regression test outside the acceptance folders still runs and still fails a PR
        self.p.pr('T5', {'src/t5': 'x', 'tests/unit/test_u.sh': 'exit 1\n'})
        self.p.main_commit(
            'unit tests may change',
            {
                'docs/tasks/T5/task.json': dict(
                    manifest('T5', ['src/**', 'tests/unit/**'], 'sh tests/acceptance/T5/test_a.sh')[
                        'docs/tasks/T5/task.json'
                    ]
                )
            },
        )
        self.assertIn('test_cmd failed', self.p.run()[0][-1])

    def test_a_fixed_pr_body_is_graded_without_a_new_commit(self):
        pr = self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}), body='x')
        self.assertIn('refused: the PR body needs exactly one', self.p.run()[0][0])
        self.assertIn('refused', self.p.run()[0][0])  # still wrong: refused again, nothing posted twice
        pr['body'] = 'Task: T5.s\n'
        self.assertIn('waiting for approvals', self.p.run()[0][0])

    def test_spec_task_must_land_tests_and_a_valid_manifest_inside_its_folder(self):
        self.p.pr('T5.s', self.spec)
        self.assertIn('adds no acceptance test', self.p.run()[0][0])
        bad = dict(self.spec, **{'docs/tasks/T5/contract.md': '', 'tests/acceptance/T5/test_a.sh': 'exit 1\n'})
        self.p.pr('T5.s', bad, msg='second')
        self.assertIn('fails task-lint', self.p.run()[0][-1])
        self.p.pr('T5.s', dict(self.spec, **{'src/code.py': 'x'}), msg='third')
        self.assertIn('src/code.py is outside the paths of task T5.s', self.p.run()[0][-1])

    def design_spec(self, design, **extra):
        contract = '# T5\n\nWhat it does.\n\n## Design\n\n' + design
        return dict(
            self.spec, **{'docs/tasks/T5/contract.md': contract, 'tests/acceptance/T5/test_a.sh': 'exit 1\n'}, **extra
        )

    def graded(self):
        """What one run of the merge job said on the PR: its result line and the comments it added."""
        seen = {n: len(self.p.gh.comments(n)) for n in range(1, 6)}
        lines, _ = self.p.run()
        added = [c['body'] for n, old in seen.items() for c in self.p.gh.comments(n)[old:]]
        return ' | '.join(lines + added)

    def switch(self, value):
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit('design %s' % value, {'.factory/config.json': dict(conf, spec_design=value)})

    ALL_NONE = '### Changes\n- none\n### Adds\n- none\n### Follows\n- none\n### Data\n- none\n### Tests\n- none\n'

    def test_a_design_part_is_judged_by_form_and_length_when_the_spec_lands(self):
        self.switch('on')
        self.p.pr('T5.s', self.design_spec('### Changes\nsrc/a.py, and src/b.py too\n'))
        said = self.graded()
        self.assertIn('fails task-lint', said)
        self.assertIn('design list "Changes": one name per line', said)
        self.p.pr('T5.s', self.design_spec('### Changes\n' + ''.join('- src/f%d.py\n' % i for i in range(11))), msg='b')
        self.assertIn('holds 11 names, at most 10', self.graded())
        self.p.pr('T5.s', self.design_spec('### Changes\n- src/a.py::f\n### Follows\n- none\n'), msg='c')
        self.assertNotIn('task-lint', self.graded())  # a new project's task changes nothing that exists: no part needed

    def test_prose_in_the_design_part_outside_the_lists_is_refused(self):
        self.switch('on')
        prose = 'The builder should also rewrite the session layer and the billing flow while it is there. ' * 60
        for n, design in enumerate(
            (prose + '\n### Changes\n- src/a.py\n', '### Changes\n- src/a.py\n#### Why\n' + prose + '\n'), 1
        ):
            self.p.pr('T5.s', self.design_spec(design), msg='prose %d' % n)
            said = self.graded()
            self.assertIn('fails task-lint', said, n)
            self.assertIn('the design part holds only the lists', said, n)

    def test_a_task_that_changes_files_on_main_must_have_the_design_part_unless_the_switch_is_off(self):
        self.p.main_commit('code', {'src/existing.py': 'x = 1\n'})
        self.switch('on')
        plain = dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'exit 1\n'})
        self.p.pr('T5.s', plain)
        self.assertIn('the contract has no design part', self.graded() + self.p.gh.comments(1)[-1]['body'])
        self.p.pr('T5.s', self.design_spec(self.ALL_NONE), msg='b')
        self.assertNotIn('task-lint', self.graded())
        self.switch('off')
        self.p.pr('T5.s', plain, msg='c')
        self.assertNotIn('task-lint', self.graded())


@slow
class AcceptanceMustRun(unittest.TestCase):
    """A new acceptance test must fail BY RUNNING: it ran to a verdict and the verdict was "failed"."""

    def setUp(self):
        self.p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        self.spec = manifest('T5', ['src/**'], 'python3 -m unittest tests/acceptance/T5/test_a.py')

    def refused(self, text):
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.py': text}))
        return self.p.run()[0][0]

    def test_a_syntax_error_is_refused(self):
        out = self.refused('def broken(:\n')
        self.assertIn('did not run', out)
        self.assertIn('SyntaxError', out)

    def test_a_failing_import_is_refused(self):
        out = self.refused('import no_such_module_anywhere\n')
        # A name the task's paths could create is the task's code, written yet or not
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('no_such_module_anywhere', out)

    def test_a_runner_the_interpreter_has_not_got_is_a_run_that_did_not_happen(self):
        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m no_such_runner_zz {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.py': 'import unittest\n'}))
        out = p.run()[0][0]
        self.assertIn('did not run, so it proves nothing', out)
        self.assertIn('No module named', out)

    def test_a_file_that_collects_no_tests_is_refused(self):
        self.assertIn('did not run', self.refused('X = 1\n'))

    def test_an_error_before_any_assertion_is_refused(self):
        body = 'import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        undefined_name()\n'
        self.assertIn('did not run', self.refused(body))

    def test_a_module_level_crash_that_prints_no_error_line_is_refused(self):
        body = 'undefined_name()\nimport unittest\n'
        self.assertIn('did not run to a verdict', self.refused(body))

    def test_a_module_level_exit_with_no_output_is_refused(self):
        self.assertIn('did not run to a verdict', self.refused('import sys\nsys.exit(1)\n'))

    def test_assertion_text_that_mentions_a_norun_phrase_is_accepted(self):
        body = (
            'import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n'
            '        self.assertEqual("Ran 0 tests", "Ran 1 tests")\n'
        )
        self.assertIn('waiting for approvals', self.refused(body))

    def test_the_new_rule_key_is_validated(self):
        bad = rule_problems(merge(DEFAULTS, {'acceptance_ran_patterns': ['(']}))
        self.assertTrue(any('acceptance_ran_patterns has an invalid' in x for x in bad))
        self.assertEqual(rule_problems(merge(DEFAULTS, {'acceptance_ran_patterns': []})), [])

    def test_an_ordinary_failing_assertion_is_accepted(self):
        body = 'import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertEqual(1, 2)\n'
        self.assertIn('waiting for approvals', self.refused(body))

    def test_a_passing_test_is_still_refused_as_before(self):
        body = 'import unittest\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n'
        self.assertIn('passes before the code exists', self.refused(body))

    def test_the_judging_keys_come_from_main_not_the_pr(self):
        from sfk import mergejob

        self.assertIn('acceptance_fail_codes', mergejob.RULE_KEYS)
        self.assertIn('acceptance_norun_patterns', mergejob.RULE_KEYS)
        self.assertIn('acceptance_ran_patterns', mergejob.RULE_KEYS)


@slow
class Risk(unittest.TestCase):
    """The risk table."""

    def cfg(self, **kw):
        return merge(merge(DEFAULTS, {'accounts': {'reviewer': 'r1', 'reviewer2': 'r2'}, 'owners': ['own']}), kw)

    def rules(self, risk=(), kind='behaviour'):
        return {'id': 'T', 'kind': kind, 'risk': list(risk)}

    def test_unknown_label_counts_as_security(self):
        cfg = self.cfg()
        self.assertEqual(mergejob.risk_labels(self.rules(['risk/weird']), [], cfg), {'security'})
        self.assertEqual(
            mergejob.missing_approvals({'security'}, {'r1'}, cfg),
            ['security: two reviewer accounts, or a reviewer and an owner'],
        )
        self.assertEqual(mergejob.missing_approvals({'security'}, {'r1', 'own'}, cfg), [])
        both = mergejob.Approvals({'r1', 'r2'})
        both.checks, both.reviews = frozenset({'r1'}), frozenset({'r2'})
        both.families = {'check': {'r1': 'a'}, 'review': {'r2': 'b'}}
        self.assertEqual(mergejob.missing_approvals({'security'}, both, cfg), [])
        unmarked = mergejob.Approvals({'r1', 'r2'})  # approvals with no marker count as nothing
        self.assertEqual(len(mergejob.missing_approvals({'security'}, unmarked, cfg)), 1)

    def test_risk_paths_and_spec_add_labels_and_nothing_removes_them(self):
        cfg = self.cfg()
        got = mergejob.risk_labels(self.rules(['ui'], 'interface'), ['db/migrations/001.sql', 'src/a.py'], cfg)
        self.assertEqual(got, {'ui', 'database', 'spec'})
        self.assertEqual(mergejob.risk_labels(self.rules(), ['src/a.py'], cfg), {'none'})
        self.assertEqual(mergejob.risk_labels(self.rules(), ['.github/workflows/x.yml'], cfg), {'security'})

    def test_one_account_in_two_lists_is_one_approval_and_agents_never_approve(self):
        cfg = merge(self.cfg(), {'owners': ['own', 'r1'], 'accounts': {'builder': 'bld', 'merger': 'mrg'}})
        two = ['security: two reviewer accounts, or a reviewer and an owner']
        self.assertEqual(mergejob.missing_approvals({'security'}, {'r1'}, cfg), two)
        self.assertEqual(mergejob.missing_approvals({'security'}, {'r1', 'bld'}, merge(cfg, {'owners': ['bld']})), two)
        self.assertEqual(
            mergejob.missing_approvals({'spend'}, {'mrg'}, merge(cfg, {'owners': ['mrg']})), ['spend: an owner']
        )
        self.assertEqual(mergejob.missing_approvals({'security'}, {'r1', 'own'}, cfg), [])

    def test_owner_labels_need_an_owner(self):
        cfg = self.cfg()
        self.assertEqual(mergejob.missing_approvals({'spend'}, {'r1', 'r2'}, cfg), ['spend: an owner'])
        self.assertEqual(mergejob.missing_approvals({'spend', 'none'}, {'own'}, cfg), [])

    def test_older_head_approval_and_unconfigured_accounts_do_not_count(self):
        reviews = [
            {'user': {'login': 'r1'}, 'state': 'APPROVED', 'commit_id': 'old'},
            {'user': {'login': 'r2'}, 'state': 'APPROVED', 'commit_id': 'new'},
            {'user': {'login': 'R2'}, 'state': 'COMMENTED', 'commit_id': 'new'},
            {'user': {'login': 'stranger'}, 'state': 'APPROVED', 'commit_id': 'new'},
            {'user': {'login': 'author'}, 'state': 'APPROVED', 'commit_id': 'new'},
        ]
        got = mergejob.approvers(reviews, 'new', author='author')
        self.assertEqual(got, {'r2', 'stranger'})
        self.assertEqual(mergejob.missing_approvals({'spec'}, {'stranger'}, self.cfg()), ['spec: one reviewer'])
        later = reviews + [{'user': {'login': 'r2'}, 'state': 'CHANGES_REQUESTED', 'commit_id': 'old'}]
        self.assertNotIn('r2', mergejob.approvers(later, 'new'))

    def test_older_head_approval_is_ignored_end_to_end(self):
        p = Project(files=manifest('T1', ['src/**'], 'true', risk=['security']))
        pr = p.pr('T1', {'src/a': '1'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.review(pr, 'bot-review2', 'APPROVED')
        new = p.branch('task/T1', {'src/a': '2'}, base='task/T1')
        p.gh.push(pr, new)
        lines, _ = p.run()
        self.assertIn('waiting for approvals: security', lines[0])
        p.gh.review(pr, 'bot-review', 'APPROVED')
        p.gh.review(pr, 'the-owner', 'APPROVED')
        self.assertIn('merged', p.run()[0][0])

    def test_glob_rules(self):
        self.assertTrue(mergejob.matches('a/b/c.py', ['a/**']))
        self.assertTrue(mergejob.matches('x/migrations/1.sql', ['**/migrations/**']))
        self.assertTrue(mergejob.matches('migrations/1.sql', ['**/migrations/**']))
        self.assertFalse(mergejob.matches('a.py', ['a/**']))
        self.assertFalse(mergejob.matches('src/a/b.py', ['src/*.py']))
        self.assertTrue(mergejob.matches('docs/x', ['docs/']))


@slow
class ParentClose(unittest.TestCase):
    """Parent close."""

    def project(self, parent_accept):
        files = manifest('P', ['src/**'], parent_accept)
        files.update(manifest('P.1', ['src/one/**'], 'test -f src/one/x', parent='P'))
        files.update(manifest('P.2', ['src/two/**'], 'test -f src/two/x', parent='P'))
        p = Project(files=files)
        p.pr('P.1', {'src/one/x': '1'})
        self.assertIn('merged: Task: P.1', p.run()[0][0])
        return p

    def test_last_child_lands_the_parent_when_its_accept_passes(self):
        p = self.project('test -f src/one/x -a -f src/two/x')
        p.pr('P.2', {'src/two/x': '2'})
        lines, _ = p.run()
        self.assertIn('Task: P, Task: P.2', lines[-1])
        self.assertTrue(p.gh.merges[-1][3].endswith('Task: P\nTask: P.2'))
        self.assertIn('P', p.landed())
        self.assertEqual(p.gh.created, [])

    def test_failing_parent_accept_opens_a_fix_task(self):
        p = self.project('test -f src/three')
        p.pr('P.2', {'src/two/x': '2'})
        lines, _ = p.run()
        self.assertIn('merged: Task: P.2', lines[-1])
        self.assertNotIn('P', p.landed())
        self.assertEqual(len(p.gh.created), 1)
        n, title, body = p.gh.created[0]
        self.assertIn('parent task P', title)
        self.assertIn('## Acceptance', body)


class Landed(unittest.TestCase):
    """Landed work and the PRD table."""

    def test_trailers_on_main_are_the_landed_set_and_the_table_matches(self):
        p = Project(files=dict(FEATURE, **manifest('T2', ['lib/**'], 'true', risk=['ui'])))
        p.pr('T1', {'src/feature.txt': 'x'})
        p.run()
        p.main_commit('a commit that only mentions it\n\nsee Task: T2 later\n\nRefs: x')
        p.main_commit('quoted\n\nTask: T2\n\nnot a trailer')
        git_(p.root, 'fetch', '-q', 'origin')
        self.assertEqual(set(p.landed()), {'T1'})
        table = tasks.prd_table(p.root, 'origin/main')
        sha = p.landed()['T1'][:12]
        self.assertIn('| T1 | - | behaviour | - | landed | %s |' % sha, table)
        self.assertIn('| T2 | - | behaviour | ui | open | - |', table)
        doc = p.root / 'PRD.md'
        doc.write_text('# PRD\n\n<!-- prd-table -->\n%s<!-- /prd-table -->\n' % table)
        import factory

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(p.root)}), redirect_stdout(io.StringIO()):
            self.assertEqual(factory.main(['prd-table', '--check', str(doc)]), 0)
            doc.write_text(doc.read_text().replace('| landed |', '| open |'))
            self.assertEqual(factory.main(['prd-table', '--check', str(doc)]), 1)


class Deploy(unittest.TestCase):
    """The deploy gate."""

    def test_only_a_commit_on_protected_main_passes(self):
        p = Project()
        on_main = git_(p.root, 'rev-parse', 'HEAD')
        self.assertEqual(mergejob.deploy_check(p.gh, p.root, 'main', on_main), on_main)
        side = p.branch('wip/x', {'.factory/deploy-ok': 'yes', 'x': '1'})
        git_(p.root, 'notes', '--ref', 'factory', 'add', '-m', 'deploy: approved', side)
        git_(p.root, 'notes', 'add', '-m', 'deploy: approved', side)
        with self.assertRaises(FactoryError) as e:
            mergejob.deploy_check(p.gh, p.root, 'main', side)
        self.assertIn('deploy only from main', str(e.exception))
        p.gh.protected = False
        with self.assertRaises(FactoryError) as e:
            mergejob.deploy_check(p.gh, p.root, 'main', on_main)
        self.assertIn('protected main', str(e.exception))
        with self.assertRaises(FactoryError):
            mergejob.deploy_check(None, p.root, 'main', on_main)


@slow
class MachineGrades(unittest.TestCase):
    """The merge job refuses a merge while a runner gate is missing, and the machine pass marks a flaky grade."""

    def test_the_fake_refuses_a_merge_while_a_runner_gate_is_missing(self):
        p = Project(files=FEATURE)
        pr = p.pr('T1', {'src/feature.txt': 'x'})
        self.assertIn('its own rules do not let the change merge yet', p.run(gates=None)[0][0])
        self.assertEqual(p.gh.merges, [])
        p.gh.post_status(pr['head']['sha'], 'factory/test', 'failure', 'runner gate')
        self.assertIn('its own rules do not let the change merge yet', p.run()[0][0])

    def test_the_machine_pass_marks_a_flaky_grade_unstable_and_the_page_reads_what_it_posted(self):
        from sfk import page

        count = Path(tempfile.mkdtemp()) / 'count'
        # the 1st run is main's own test, the 2nd the change's grade (it fails), the 3rd its second look (it passes)
        flaky = 'echo x >> %s; test $(wc -l < %s) -ne 2' % (count, count)
        p = Project({'test_cmd': flaky, 'page_issue': 7}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: '["env"]'}):
            lines = mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertEqual(lines[0].split(':')[0], '#1 passed')
        head = pr['head']['sha']
        posted = p.gh.status_of(head, mergejob.UNSTABLE)['description']
        self.assertIn('failed once', posted)
        self.assertEqual(page.unstable(p.gh, p.cfg(), head), posted)  # the page reads what the machine posted
        self.assertEqual(p.gh.status_of(head, mergejob.GRADER)['state'], 'success')  # no failure was counted


@slow
class Doctor(unittest.TestCase):
    """Doctor's protection report."""

    FULL = {
        'required_pull_request_reviews': {'dismiss_stale_reviews': True, 'require_last_push_approval': True},
        'required_status_checks': {
            'strict': True,
            'contexts': ['factory/scan', 'factory/test', 'factory/grader', 'factory/review'],
        },
        'enforce_admins': {'enabled': True},
        'allow_force_pushes': {'enabled': False},
        'allow_deletions': {'enabled': False},
        'restrictions': {'users': [{'login': 'bot-merge'}]},
    }

    def cfg(self, mode):
        return merge(CFG, {'merge_mode': mode, 'accounts': {'merger': 'bot-merge'}})

    def test_each_missing_setting_is_named(self):
        self.assertEqual(
            mergejob.protection_problems(None, self.cfg('person')), ['main is not protected (run protect --apply)']
        )
        self.assertEqual(mergejob.protection_problems(self.FULL, self.cfg('job')), [])
        weak = {
            'required_status_checks': {'strict': False, 'contexts': []},
            'allow_force_pushes': {'enabled': True},
            'allow_deletions': {'enabled': True},
        }
        got = mergejob.protection_problems(weak, self.cfg('job'))
        for want in (
            'pull requests with an approving review are not required',
            'required check factory/scan is not required',
            'required check factory/grader is not required',
            'force pushes are allowed',
            'deleting main is allowed',
            'merging is not restricted to the merge account',
            'administrators can bypass the protection (enforce_admins is off)',
        ):
            self.assertIn(want, got)
        loose = dict(self.FULL, restrictions={'users': [{'login': 'bot-merge'}], 'teams': [{'slug': 'devs'}]})
        self.assertEqual(mergejob.protection_problems(loose, self.cfg('job')), ['others may merge too: team devs'])
        person = mergejob.protection_problems(weak, self.cfg('person'))
        self.assertNotIn('required check factory/grader is not required', person)
        # K1: the job grades on main's tip itself, so only a person merging needs branches up to date
        self.assertIn('branches need not be up to date before merging', person)
        self.assertNotIn('branches need not be up to date before merging', got)
        self.assertFalse(mergejob.protection(self.cfg('job'))['required_status_checks']['strict'])
        self.assertTrue(mergejob.protection(self.cfg('person'))['required_status_checks']['strict'])

    def test_doctor_prints_the_mode(self):
        lines = []
        with mock.patch.object(setup.GitHub, 'protection', return_value=self.FULL):
            with mock.patch.object(setup.GitHub, 'login', return_value='bot-merge'):
                bad = setup.merge_checks(self.cfg('job'), lines.append)
        self.assertEqual(bad, [])
        self.assertIn('info    merge mode: job (the merge job merges)', lines)
        lines = []
        with mock.patch.object(setup.GitHub, 'protection', return_value=None):
            bad = setup.merge_checks(self.cfg('person'), lines.append)
        self.assertEqual(bad, ['main is not protected (run protect --apply)'])
        self.assertTrue(any('merge mode: person' in ln for ln in lines))


@slow
class History(unittest.TestCase):
    """History checks and branch binding."""

    def setUp(self):
        self.p = Project(files=FEATURE)

    def test_unrelated_history_is_refused(self):
        self.p.pr('T1', {'src/feature.txt': 'x'}, orphan=True)
        lines, _ = self.p.run()
        self.assertIn('unrelated history', lines[0])

    def test_a_base_that_is_not_on_main_is_refused(self):
        other = self.p.branch('elsewhere', {'z': '1'})
        pr = self.p.pr('T1', {'src/feature.txt': 'x'})
        pr['base']['sha'] = other
        lines, _ = self.p.run()
        self.assertIn('is not an ancestor of main', lines[0])

    def test_branch_is_bound_to_its_task(self):
        self.p.main_commit('B', manifest('B', ['src/**'], 'true'))
        self.p.pr(
            'A',
            {'src/feature.txt': 'x'},
            branch='task/B',
            body='Task: T1\n\nUnproven: nothing beyond the acceptance tests.\n',
        )
        lines, _ = self.p.run()
        self.assertIn('branch task/B is not bound to task T1', lines[0])
        self.assertEqual(self.p.gh.merges, [])


def merge_main_into(p, branch, resolve=None, edit=None, start=None, push=True):
    """Merge origin/main into `branch` (or into commit `start`) as a builder would, push it unless `push` is False,
    and return the new head. `resolve` (files) is written to settle a conflict; `edit` (files) is changed inside the
    merge commit by hand."""
    git_(p.root, 'fetch', '-q', 'origin')
    git_(p.root, 'checkout', '-q', '-B', branch, start or 'origin/' + branch)
    r = subprocess.run(
        ['git', '-C', str(p.root), 'merge', '-q', '--no-edit', 'origin/main'],
        capture_output=True,
        text=True,
        env=dict(os.environ, **ID),
    )
    if r.returncode != 0:
        assert resolve, 'unexpected conflict: %s' % r.stdout
        write(p.root, resolve)
        git_(p.root, 'add', '-A')
        git_(p.root, 'commit', '-q', '--no-edit')
    if edit:
        write(p.root, edit)
        git_(p.root, 'add', '-A')
        git_(p.root, 'commit', '-q', '--amend', '--no-edit')
    head = git_(p.root, 'rev-parse', 'HEAD')
    if push:
        git_(p.root, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + branch)
    git_(p.root, 'checkout', '-q', '-f', 'main')
    return head


@slow
class ApprovalCarry(unittest.TestCase):
    """P5: an approval carries over a clean merge of main that leaves the PR's diff as it was and is green; any other
    new head needs approval again."""

    SHARED = ''.join('line %d\n' % i for i in range(1, 11))

    def setUp(self):
        files = dict(FEATURE, **{'src/shared.txt': self.SHARED})
        self.p = Project(rules={'risk_policy': {'none': 'reviewer'}}, files=files)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/shared.txt': 'PR\n' + self.SHARED[7:]})
        self.approved = self.pr['head']['sha']
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED')

    def new_head(self, head):
        self.p.gh.push(self.pr, head)
        return self.p.run()[0][0]

    def test_a_clean_main_merge_with_a_green_grade_keeps_the_approval(self):
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        head = merge_main_into(self.p, 'task/T1')
        self.assertIn('merged: Task: T1', self.new_head(head))
        self.assertEqual(self.p.gh.merges[0][1], head)
        self.assertEqual(self.p.gh.status_of(head, mergejob.REVIEW)['state'], 'success')
        self.assertEqual(mergejob.carry.carried_from(self.p.root, self.p.gh, head, 'main'), {self.approved})

    def test_two_clean_main_merges_in_a_row_keep_the_approval(self):
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        merge_main_into(self.p, 'task/T1')
        self.p.main_commit('and again', {'src/more.txt': 'm\n'})
        self.assertIn('merged: Task: T1', self.new_head(merge_main_into(self.p, 'task/T1')))

    def test_a_carried_approval_waits_for_a_green_grade(self):
        self.p.main_commit('main now fails the task', dict(manifest('T1', ['src/**'], 'false'), **{'src/o': 'o\n'}))
        head = merge_main_into(self.p, 'task/T1')
        self.assertIn('grade failed', self.new_head(head))
        self.assertIsNone(self.p.gh.status_of(head, mergejob.REVIEW))
        self.assertEqual(self.p.gh.merges, [])

    def test_a_conflict_resolved_merge_needs_approval_again(self):
        self.p.main_commit('main edits the same line', {'src/shared.txt': 'MAIN\n' + self.SHARED[7:]})
        head = merge_main_into(self.p, 'task/T1', resolve={'src/shared.txt': 'PR\n' + self.SHARED[7:]})
        self.assertIn('waiting for approvals', self.new_head(head))
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED')
        self.assertIn('merged: Task: T1', self.p.run()[0][0])

    def test_an_extra_commit_needs_approval_again(self):
        head = self.p.branch('task/T1', {'src/feature.txt': 'more\n'}, base='task/T1')
        self.assertIn('waiting for approvals', self.new_head(head))

    def test_a_clean_merge_that_changes_the_prs_files_needs_approval_again(self):
        self.p.main_commit('main edits another line', {'src/shared.txt': self.SHARED.replace('line 9', 'MAIN 9')})
        head = merge_main_into(self.p, 'task/T1')  # no conflict, but the PR's diff of src/shared.txt changed
        self.assertEqual(mergejob.carry.carried_from(self.p.root, self.p.gh, head, 'main'), set())
        self.assertIn('waiting for approvals', self.new_head(head))

    def test_a_merge_edited_by_hand_needs_approval_again(self):
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        head = merge_main_into(self.p, 'task/T1', edit={'src/other.txt': 'changed in the merge\n'})
        self.assertIn('waiting for approvals', self.new_head(head))

    def test_changes_requested_on_the_merged_head_still_count(self):
        self.p.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED')
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        self.assertIn('waiting for approvals', self.new_head(merge_main_into(self.p, 'task/T1')))

    def test_a_review_github_dismissed_never_carries(self):
        from sfk import flow

        self.p.gh.reviews_[self.pr['number']][-1]['state'] = 'DISMISSED'  # GitHub's stale-review dismissal
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        head = merge_main_into(self.p, 'task/T1')
        self.assertIn('waiting for approvals', self.new_head(head))
        reviews = self.p.gh.reviews(self.pr['number'])
        self.assertEqual(mergejob.carry.reviewed_heads(reviews, head), set())
        self.assertEqual(flow.review_state(reviews, head, {self.approved}), {})
        self.assertEqual(mergejob.approvers(reviews, head, carried={self.approved}), set())

    def test_github_refusing_a_carried_merge_sends_the_head_back_for_approval(self):
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        head = merge_main_into(self.p, 'task/T1')
        self.p.gh.refuse = 'At least 1 approving review is required by reviewers with write access.'
        self.assertIn('refused by GitHub with approvals of an earlier head', self.new_head(head))
        self.assertTrue(self.p.gh.status_of(head, mergejob.MERGE)['description'].startswith('carry refused: '))
        self.assertTrue(self.p.gh.status_of(head, mergejob.REVIEW)['description'].startswith('need=one'))
        self.assertIn('waiting for approvals', self.p.run()[0][0])  # not tried again every pass
        self.assertIn('waiting for approvals', self.p.run()[0][0])
        self.assertEqual(self.p.gh.refused, 1)
        self.p.gh.refuse = ''
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED')  # a fresh approval of this head
        self.assertIn('merged: Task: T1', self.p.run()[0][0])

    def test_replacement_refs_cannot_pass_an_edited_merge_off_as_clean(self):
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        clean = merge_main_into(self.p, 'task/T1', push=False)
        evil = merge_main_into(self.p, 'task/T1', start=self.approved, edit={'src/evil.txt': 'not reviewed\n'})
        git_(self.p.root, 'replace', evil, clean)  # the shared store now shows the clean merge under the evil id
        self.assertIn('waiting for approvals', self.new_head(evil))
        self.assertEqual(mergejob.carry.carried_from(self.p.root, self.p.gh, evil, 'main'), set())
        self.assertEqual(self.p.gh.merges, [])

    def test_an_object_planted_under_a_trusted_id_is_refused(self):
        import zlib

        blob = git_(self.p.root, 'rev-parse', self.approved + ':src/feature.txt')
        self.assertIsNotNone(mergejob.carry.verified_object(self.p.root, blob, 'blob'))
        path = Path(self.p.root) / '.git' / 'objects' / blob[:2] / blob[2:]
        path.chmod(0o644)
        path.write_bytes(zlib.compress(b'blob 9\0planted!\n'))
        self.assertEqual(git_(self.p.root, 'cat-file', 'blob', blob), 'planted!')  # git reads it without a check
        self.assertIsNone(mergejob.carry.verified_object(self.p.root, blob, 'blob'))

    def runner_view(self, head):
        from sfk import runner

        git_(self.p.root, 'push', '-q', '-f', 'origin', '%s:refs/pull/%d/head' % (head, self.pr['number']))
        carried = runner.carry_reader(self.p.root, self.p.gh, merge(CFG, {'main': 'main'}))
        return carried({'number': self.pr['number'], 'head': head}, self.p.gh.reviews(self.pr['number']))

    def test_the_runner_reads_the_same_carry_only_on_green_checks(self):
        from fake import FakeGitHub
        from sfk import flow, runner

        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})
        head = merge_main_into(self.p, 'task/T1')
        self.assertEqual(self.runner_view(head), {self.approved})

        gh = FakeGitHub()
        gh.add_issue(1, '## Goal\ng\n\n## Acceptance\n- a\n', labels=('factory', 'stage/review'))
        gh.land_spec(1)
        pr = gh.open_pr(1)
        gh.push(pr, self.approved)
        gh.review(pr, 'bot-review', 'APPROVED')
        gh.push(pr, head)
        git_(self.p.root, 'push', '-q', '-f', 'origin', '%s:refs/pull/%d/head' % (head, pr['number']))
        cfg = merge(CFG, {'accounts': {'merger': 'bot-merge'}})
        carried = runner.carry_reader(self.p.root, self.p.gh, merge(cfg, {'main': 'main'}))
        f = flow.facts(gh, cfg, gh.issue(1), gh.me, carry=carried)
        self.assertEqual(f['check_reviews'], {})  # no checks on the new head yet: nothing carries
        gh.set_checks(head)
        f = flow.facts(gh, cfg, gh.issue(1), gh.me, carry=carried)
        self.assertEqual(f['check_reviews'], {'bot-review': 'approved'})
        self.assertEqual(flow.facts(gh, cfg, gh.issue(1), gh.me)['check_reviews'], {})  # without carry: exact head only
        gh.post_status(head, 'factory/merge', 'failure', 'carry refused: GitHub refused the merge', creator='bot-merge')
        f = flow.facts(gh, cfg, gh.issue(1), gh.me, carry=carried)
        self.assertEqual(f['reviews'], {})  # GitHub refused it on carried approvals: this head needs its own
        self.assertEqual(flow.decide(f, cfg)['run'], 'build_checker')

    def test_the_runner_ignores_a_main_ref_an_agent_moved(self):
        # an agent commits a change on top of main locally, points refs/remotes/origin/main at it and merges it in
        git_(self.p.root, 'checkout', '-q', '-B', 'side', 'origin/main')
        write(self.p.root, {'src/other.txt': 'never on main\n'})
        side = commit_all(self.p.root, 'not on main')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'update-ref', 'refs/remotes/origin/main', side)
        git_(self.p.root, 'checkout', '-q', '-B', 'task/T1', self.approved)
        git_(self.p.root, 'merge', '-q', '--no-edit', side)
        head = git_(self.p.root, 'rev-parse', 'HEAD')
        git_(self.p.root, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/task/T1')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'remote', 'set-url', 'origin', str(Path(self.p.root) / 'gone.git'))  # fetches now fail
        self.assertEqual(self.runner_view_no_push(head), set())
        git_(self.p.root, 'remote', 'set-url', 'origin', self.p.gh.origin())
        git_(self.p.root, 'update-ref', 'refs/remotes/origin/main', side)
        self.assertEqual(self.runner_view(head), set())  # GitHub's main does not hold it

    def runner_view_no_push(self, head):
        from sfk import runner

        carried = runner.carry_reader(self.p.root, self.p.gh, merge(CFG, {'main': 'main'}))
        return carried({'number': self.pr['number'], 'head': head}, self.p.gh.reviews(self.pr['number']))


class Flow(unittest.TestCase):
    def test_merge_by_the_merge_account_is_done_only_in_job_mode(self):
        from fake import FakeGitHub
        from sfk import flow

        gh = FakeGitHub()
        gh.add_issue(1, '## Goal\ng\n\n## Acceptance\n- a\n', labels=('factory', 'stage/human'))
        gh.land_spec(1)
        pr = gh.open_pr(1)
        gh.merge(pr, 'bot-merge')
        cfg = merge(CFG, {'accounts': {'merger': 'bot-merge'}})
        f = flow.facts(gh, cfg, gh.issue(1), gh.me)
        self.assertEqual(flow.decide(f, cfg)['stage'], 'human')
        self.assertEqual(flow.decide(f, dict(cfg, merge_mode='job'))['stage'], 'done')


HEAD = 'import unittest\n\n\n'


@slow
class AcceptanceMayNotImportTheBuild(unittest.TestCase):
    """T1: a new acceptance test may not import or read code under its task's paths, or the builder could pass
    it without the test checking anything."""

    def setUp(self):
        self.start()

    def start(self):
        self.p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        self.spec = manifest('T5', ['src/**'], 'python3 -m unittest tests/acceptance/T5/test_a.py')

    def judged(self, body, paths=('src/**',), code=None, **more):
        self.start()  # a fresh project each time: one grade per head
        self.p.main_commit('code', code or {'src/greet.py': 'def hello():\n    return "hi"\n'})
        self.spec = manifest('T5', paths, 'python3 -m unittest tests/acceptance/T5/test_a.py')
        self.p.pr('T5.s', dict(self.spec, **{'tests/acceptance/T5/test_a.py': HEAD + body}, **more))
        return self.p.run()[0][0]

    def test_each_way_of_loading_the_task_code_is_refused_with_its_line(self):
        loads = [
            ('import greet', 'import greet'),
            ('from greet import hello', 'from greet import hello'),
            ('from src import greet', 'from src import greet'),
            ('import src.greet as g', 'import src.greet as g'),
            ('import importlib; importlib.import_module("greet")', 'import importlib'),
            ('import runpy; runpy.run_path("src/greet.py")', 'import runpy'),
            ('exec(open("src/greet.py").read())', 'exec(open'),
            ('import pathlib; exec(pathlib.Path("./src/greet.py").read_text())', 'import pathlib'),
        ]
        for code, shown in loads:
            with self.subTest(code):
                out = self.judged(code + '\n')
                self.assertIn('imports or reads code under the paths of task T5', out)
                self.assertIn('line 4', out)
                self.assertIn(shown, out)

    def test_a_test_that_drives_the_product_from_outside_is_accepted(self):
        body = (
            'import subprocess, sys\n'
            'class T(unittest.TestCase):\n'
            '    def test_cli(self):\n'
            '        r = subprocess.run([sys.executable, "src/greet.py"], capture_output=True)\n'
            '        self.assertEqual(r.returncode, 7)\n'
        )
        self.assertIn('waiting for approvals', self.judged(body))

    def test_a_src_layout_package_is_refused_whether_or_not_src_is_in_the_paths(self):
        code = {'src/pkg/__init__.py': '', 'src/pkg/greet.py': 'def hello():\n    return "hi"\n'}
        body = (
            'import sys\n'
            'sys.path.insert(0, "src")\n'
            'from pkg.greet import hello\n'
            'class T(unittest.TestCase):\n'
            '    def test_x(self):\n'
            '        self.assertEqual(hello(), "bye")\n'
        )
        out = self.judged(body, paths=('src/pkg/**',), code=code)
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('line 6', out)

    def test_an_import_whose_name_is_put_together_at_run_time_is_refused_on_its_own(self):
        """59c: no constant in the call names task code, so only the rule for a built name can refuse it."""
        body = (
            'import importlib\n'
            'class T(unittest.TestCase):\n'
            '    def test_x(self):\n'
            '        name = "gre" + "et"\n'
            '        mod = importlib.import_module(name)\n'
            '        self.assertEqual(mod.hello(), "hi")\n'
        )
        out = self.judged(body, code={'src/other.py': 'X = 1\n'})
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('line 8', out)

    def test_an_explicit_path_to_code_the_build_has_not_written_yet_is_refused(self):
        body = (
            'import runpy\n'
            'class T(unittest.TestCase):\n'
            '    def test_x(self):\n'
            '        try:\n'
            '            g = runpy.run_path("src/greet.py")\n'
            '        except FileNotFoundError:\n'
            '            self.fail("not built")\n'
            '        self.assertEqual(g["hello"](), "hi")\n'
        )
        out = self.judged(body, code={'src/other.py': 'X = 1\n'})
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('line 8', out)

    def test_the_standard_library_is_accepted_when_the_paths_are_a_top_level_glob(self):
        body = (
            'import subprocess, sys\n'
            'class T(unittest.TestCase):\n'
            '    def test_cli(self):\n'
            '        r = subprocess.run([sys.executable, "app.py"], capture_output=True)\n'
            '        self.assertEqual(r.returncode, 7)\n'
        )
        for paths in (('*.py',), ('**',)):
            with self.subTest(paths=paths):
                out = self.judged(body, paths=paths, code={'app.py': 'print(1)\n'})
                self.assertIn('waiting for approvals', out)

    def test_standard_library_and_a_helper_outside_the_paths_are_accepted(self):
        body = (
            'import json, os.path\n'
            'from tests.acceptance.T5 import helper\n'
            'class T(unittest.TestCase):\n'
            '    def test_x(self):\n'
            '        self.assertTrue(os.path.exists("src/missing.py"))\n'
        )
        self.assertIn('waiting for approvals', self.judged(body, **{'tests/acceptance/T5/helper.py': 'X = 1\n'}))


@slow
class MachinePass(unittest.TestCase):
    """T5: `factory machine --once`: test main once per main version, grade each change on its exact head, land
    what is approved, refresh the page, and give every change a result."""

    PAGE = 7

    def setUp(self):
        self.count = Path(tempfile.mkdtemp()) / 'count'
        self.p = Project({'test_cmd': 'echo x >> %s' % self.count, 'page_issue': self.PAGE}, files=FEATURE)
        self.p.gh.add_issue(self.PAGE, 'old', labels=('factory-page',), title='Page')

    def machine(self, wrapper='["env"]', gates=True):
        out = []
        for pr in self.p.gh.open_prs() if gates else []:  # the runner's tick has put its gates on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: wrapper}):
            lines = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=out.append)
        return lines

    def runs_of_main_tests(self):
        return len(self.count.read_text().split()) if self.count.exists() else 0

    def writes(self):
        gh = self.p.gh
        return (
            sum(len(v) for v in gh.statuses_.values()),
            sum(len(v) for v in gh.comments_.values()),
            gh.issues_[self.PAGE]['body'],
            len(gh.merges),
        )

    def test_one_pass_grades_lands_and_refreshes_the_page(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine()
        self.assertEqual([x.split(':')[0] for x in lines], ['#1 passed'])
        self.assertIn('T1', self.p.landed())
        body = self.p.gh.issues_[self.PAGE]['body']
        self.assertIn('Written from the latest version of main', body)

    def test_a_red_main_fails_no_change_and_a_green_main_lands_it_later(self):
        self.p.main_commit('red', {'.factory/config.json': dict(RULES, test_cmd='test -f ok.txt', page_issue=7)})
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine()
        self.assertEqual(lines, ['#1 not run: main red'])
        status = self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)
        self.assertEqual((status['state'], status['description'][:17]), ('pending', 'not run: main red'))
        self.assertEqual(self.p.gh.merges, [])
        self.p.main_commit('fixed', {'ok.txt': 'ok\n'})
        for _ in range(3):  # the change is behind the new main: its branch is updated, then graded again
            lines = self.machine()
            if lines[0].startswith('#1 passed'):
                break
        self.assertEqual(lines[0].split(':')[0], '#1 passed')
        self.assertIn('T1', self.p.landed())

    def test_a_second_pass_with_nothing_new_writes_nothing_and_main_is_tested_once(self):
        pr = self.p.pr('T1', {'src/other.txt': 'x\n'})  # out of scope: it fails once
        self.assertEqual(self.machine()[0].split(':')[0], '#1 failed')
        before, tests = self.writes(), self.runs_of_main_tests()  # main's own test and the change's grade
        again = self.machine()
        self.assertEqual(again[0].split(':')[0], '#1 failed')
        self.assertEqual(self.writes(), before)
        self.assertEqual(self.runs_of_main_tests(), tests)  # nothing was tested again
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'failure')

    def test_every_change_gets_a_result_even_without_a_container_wrapper(self):
        self.p = Project(
            {'mode': 'real', 'test_cmd': 'echo x >> %s' % self.count, 'page_issue': self.PAGE}, files=FEATURE
        )  # a practice project is graded without one: real work needs it
        self.p.gh.add_issue(self.PAGE, 'old', labels=('factory-page',), title='Page')
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine(wrapper='')
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith('#1 not run: '), lines)
        self.assertEqual(self.p.gh.merges, [])

    def test_after_landing_the_pass_opens_the_cards_that_are_due(self):
        wave = {'tasks': [{'id': 'a', 'title': 'A', 'goal': 'g', 'acceptance': ['x'], 'paths': ['src/**']}]}
        self.p.main_commit('wave', {'docs/plan/w1.json': wave})
        self.machine()
        cards = [i for i in self.p.gh.issues_.values() if 'Wave task: w1/a' in i['body']]
        self.assertEqual(len(cards), 1)
        self.machine()
        self.assertEqual(len([i for i in self.p.gh.issues_.values() if 'Wave task: w1/a' in i['body']]), 1)

    def test_with_checks_on_the_machine_it_scans_and_tests_each_change_once_under_its_own_identity(self):
        self.p.main_commit(
            'machine',
            {
                '.factory/config.json': dict(
                    RULES, test_cmd='echo x >> %s' % self.count, page_issue=self.PAGE, checks_on='machine'
                )
            },
        )
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        self.p.gh.post_status(head, 'factory/test', 'success', 'forged by the reviewer')  # not the machine's account
        self.p.gh.statuses_[head][0]['creator'] = {'login': 'bot-review'}
        lines = self.machine(gates=False)
        self.assertEqual(lines[0].split(':')[0], '#1 passed', lines)
        for ctx in ('factory/scan', 'factory/test'):
            mine = [
                s for s in self.p.gh.statuses_[head] if s['context'] == ctx and s['creator']['login'] == 'bot-merge'
            ]
            self.assertEqual([s['state'] for s in mine], ['success'], ctx)
        self.assertEqual(self.runs_of_main_tests(), 2)  # main once, the change once: its tests ran a single time

    def test_a_missing_page_issue_does_not_hide_the_results(self):
        self.p.main_commit('no page', {'.factory/config.json': dict(RULES, test_cmd='true')})
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine()
        self.assertEqual(lines[0].split(':')[0], '#1 passed')
        self.assertTrue(lines[-1].startswith('page not written: '), lines)
        self.assertIn("the page's issue", lines[-1])
        self.assertIn('T1', self.p.landed())

    def test_a_machine_pass_that_lands_a_change_says_it_landed_on_main(self):
        self.p.main_commit('config', {'.factory/config.json': dict(RULES, test_cmd='true')})
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine()
        self.assertEqual(lines[0], '#1 passed: landed on main', lines)
        self.assertIn('T1', self.p.landed())

    def test_results_are_labelled_truthfully(self):
        r = mergejob.result_of
        self.assertEqual(r('#1 merged: Task: T1'), 'passed: landed on main')
        self.assertEqual(r('#1 ready; waiting for a person to merge'), 'passed: ready, waiting for a person to merge')
        self.assertTrue(r('#1 merged, then HALTED: main has another tree').startswith('passed: landed, then halted'))
        self.assertTrue(
            r('#1 merge refused by GitHub: Required status check is expected.').startswith(
                'not run: merge refused by GitHub'
            )
        )
        self.assertEqual(r('#1 graded; an approval went away: none: one reviewer'), 'passed: waiting for approvals')
        self.assertEqual(r('#1 graded; waiting for approvals: spec: one reviewer'), 'passed: waiting for approvals')
        self.assertEqual(r('#1 grade failed: accept of task T1 failed')[:6], 'failed')

    def red_main(self, ok):
        cmd = 'echo x >> %s; test -f %s' % (self.count, ok)
        self.p.main_commit('red', {'.factory/config.json': dict(RULES, test_cmd=cmd, page_issue=self.PAGE)})
        return self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def test_a_red_main_is_tested_once_more_and_if_it_passes_the_page_says_it_is_unstable(self):
        ok = self.count.parent / 'ok'
        self.red_main(ok)
        self.assertEqual(self.machine(), ['#1 not run: main red'])
        self.assertEqual(self.runs_of_main_tests(), 1)
        ok.write_text('ok')
        sha = git_(self.p.root, 'rev-parse', 'origin/main')
        self.assertEqual(self.machine()[0].split(':')[0], '#1 passed')  # tested again, passed: main counts as green
        self.assertIn(
            'main is unstable: failed once, passed once', self.p.gh.status_of(sha, mergejob.MAIN)['description']
        )
        self.assertIn('main is unstable: failed once, passed once at', self.p.gh.issues_[self.PAGE]['body'])

    def test_a_main_that_fails_twice_stays_red_until_it_moves_and_is_never_tested_a_third_time(self):
        ok = self.count.parent / 'ok'
        self.red_main(ok)
        for _ in range(4):
            self.assertEqual(self.machine(), ['#1 not run: main red'])
        self.assertEqual(self.runs_of_main_tests(), 2)  # the first try and one more, never a third
        self.p.main_commit('moved', {'other.txt': 'x'})
        self.machine()
        self.assertEqual(self.runs_of_main_tests(), 3)  # a new main version is tested afresh

    def test_a_stale_lock_does_not_block_but_a_live_one_does(self):
        lock = self.p.root / '.factory' / 'lander.lock'
        lock.parent.mkdir(exist_ok=True)
        lock.write_text('999999')  # a process that died
        self.assertEqual(self.machine(), [])
        from sfk import runner

        with runner.Lock(self.p.root, 'lander.lock'), self.assertRaises(FactoryError):  # a live holder
            self.machine()


@slow
class HiddenChecks(unittest.TestCase):
    """T10: checks the builder never sees. The machine runs them after the open checks pass; GitHub gets only a
    failed check's name and its one public line."""

    SECRET = 'SECRET-OUTPUT-4711'

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.p = Project({'hidden_checks_dir': str(self.dir)}, files=FEATURE)

    def hidden(self, name, script, line='the report lists every row', task='T1'):
        folder = self.dir / task
        folder.mkdir(exist_ok=True)
        (folder / name).write_text(script)
        if line is not None:
            (folder / (name + '.line')).write_text(line + '\n')

    def grade(self):
        pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, out = self.p.run()
        return pr, lines, out

    def everything_on_github(self):
        gh = self.p.gh
        parts = [s['description'] for rows in gh.statuses_.values() for s in rows]
        parts += [c['body'] for rows in gh.comments_.values() for c in rows]
        return '\n'.join(parts + [i['body'] for i in gh.issues_.values()])

    def test_a_change_that_fails_a_hidden_check_is_failed_with_its_name_and_public_line_only(self):
        self.hidden('rows.sh', 'echo %s; echo "assert content" >&2; exit 1\n' % self.SECRET)
        self.hidden('ok.sh', 'exit 0\n', line='never shown')
        pr, lines, _ = self.grade()
        self.assertIn('grade failed: hidden check failed: rows (the report lists every row)', lines[0])
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'failure')
        text = self.everything_on_github()
        for hidden in (self.SECRET, 'assert content', 'never shown', str(self.dir), 'echo '):
            self.assertNotIn(hidden, text)

    def test_hidden_checks_that_pass_let_the_change_land(self):
        self.hidden('ok.sh', 'exit 0\n')
        self.assertIn('merged: Task: T1', self.grade()[1][0])

    def test_a_missing_or_unreadable_directory_is_not_run_and_the_change_cannot_pass(self):
        self.p = Project({'hidden_checks_dir': str(self.dir / 'gone')}, files=FEATURE)
        pr, lines, _ = self.grade()
        self.assertIn('not run: the hidden checks folder is missing or unreadable', lines[0])  # the machine's fault
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'pending')
        self.assertNotIn('merged', lines[0])
        self.assertNotIn(str(self.dir), self.everything_on_github())

    def test_a_hidden_folder_that_matches_no_task_is_reported_not_ignored(self):
        (self.dir / 'T99').mkdir()
        (self.dir / 'T1').mkdir()
        (self.dir / 'T99' / 'x.sh').write_text('exit 1\n')
        found = mergejob.hidden_orphans(self.p.cfg(), {'T1': {}}, {})
        self.assertEqual(found, ['T99'])
        self.assertEqual(mergejob.hidden_orphans(dict(self.p.cfg(), hidden_checks_dir=''), {}, {}), [])

    def test_the_machine_pass_reports_a_hidden_folder_that_matches_no_task(self):
        (self.dir / 'T99').mkdir()
        out = []
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: '["env"]'}):
            mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=out.append)
        self.assertIn('hidden checks: the folder T99 matches no task', out)

    def test_a_task_with_no_hidden_checks_grades_as_before(self):
        self.hidden('other.sh', 'exit 1\n', task='T9')
        self.assertIn('merged: Task: T1', self.grade()[1][0])

    def test_a_hidden_check_that_cannot_start_is_not_run(self):
        self.hidden('bad.sh', 'exit 0\n')
        self.p = Project(
            {'hidden_checks_dir': str(self.dir), 'hidden_check_cmd': 'no-such-runner {path}'}, files=FEATURE
        )
        self.assertIn('hidden check bad did not run', self.grade()[1][0])


@slow
class ChangedRequirementCases(unittest.TestCase):
    """T14: an acceptance case that has landed is never edited; a new task retires it by naming it, and the retired
    case stops running (the landed task's accept that names it is no longer asked)."""

    def setUp(self):
        old = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_old.sh')
        self.p = Project(files=dict(old, **{'tests/acceptance/T1/test_old.sh': 'test -f src/big.txt\n'}))
        self.p.main_commit('landed', {'src/big.txt': 'x'})
        self.p.main_commit('Graded.\n\nTask: T1', {'x': 'y'})
        self.new = {'tests/acceptance/T3/test_new.sh': 'test -f src/three.txt\n'}

    def spec(self, retires, files):
        m = manifest('T3', ['src/three.txt'], 'sh tests/acceptance/T3/test_new.sh', parent='T1')
        m['docs/tasks/T3/task.json']['retires'] = retires
        self.p.pr('T3.s', dict(m, **self.new, **files))
        return self.p.run()[0][-1]

    def test_a_new_task_that_names_a_landed_case_under_retires_may_delete_it(self):
        gone = {'tests/acceptance/T1/test_old.sh': None}
        out = self.spec(['tests/acceptance/T1/test_old.sh'], gone)
        self.assertIn('waiting for approvals', out)  # and T1's accept, which ran that case, is not asked again

    def test_a_case_deleted_without_naming_it_is_refused(self):
        out = self.spec([], {'tests/acceptance/T1/test_old.sh': None})
        self.assertIn('not named under "retires"', out)

    def test_a_landed_case_is_never_edited_by_a_new_task(self):
        out = self.spec([], {'tests/acceptance/T1/test_old.sh': 'exit 1\n'})
        self.assertIn('never edited', out)


@slow
class RetiresAreChecked(unittest.TestCase):
    """T14 review: a retires entry is a landed acceptance test, checked where it lands, and a retired case silences
    only a landed accept that runs nothing else."""

    def landed(self, accept='sh tests/acceptance/T1/test_old.sh', extra=None):
        files = dict(
            manifest('T1', ['src/**'], accept),
            **{'tests/acceptance/T1/test_old.sh': 'test -f src/big.txt\n'},
            **(extra or {}),
        )
        self.p = Project(files=files)
        self.p.main_commit('landed', {'src/big.txt': 'x'})
        self.p.main_commit('Graded.\n\nTask: T1', {'x': 'y'})

    def spec(self, retires, files=None, parent='T1'):
        m = manifest('T3', ['src/three.txt'], 'sh tests/acceptance/T3/test_new.sh', parent=parent)
        m['docs/tasks/T3/task.json']['retires'] = retires
        new = {'tests/acceptance/T3/test_new.sh': 'test -f src/three.txt\n'}
        self.p.pr('T3.s', dict(m, **new, **(files or {})))
        return self.p.run()[0][-1]

    def test_a_retires_entry_that_is_not_a_landed_acceptance_test_is_refused(self):
        self.landed()
        self.assertIn('retires acceptance, which is not a landed acceptance test', self.spec(['acceptance']))
        out = self.spec(['tests/acceptance/T1/test_never.sh'])
        self.assertIn('retires tests/acceptance/T1/test_never.sh, which is not a landed acceptance test', out)

    def test_a_retires_entry_must_belong_to_the_task_or_its_parent(self):
        self.landed()
        out = self.spec(['tests/acceptance/T1/test_old.sh'], {'tests/acceptance/T1/test_old.sh': None}, parent='')
        self.assertIn('belongs to another task', out)  # T3 is not T1 and names no parent
        self.p = None
        self.landed()
        m = manifest('T3', ['src/three.txt'], 'sh tests/acceptance/T3/test_new.sh', parent='T1')
        m['docs/tasks/T3/task.json']['retires'] = ['tests/acceptance/T1/test_old.sh']
        new = {'tests/acceptance/T3/test_new.sh': 'test -f src/three.txt\n', 'tests/acceptance/T1/test_old.sh': None}
        self.p.pr('T3.s', dict(m, **new))
        self.assertIn('waiting for approvals', self.p.run()[0][-1])

    def test_a_word_of_a_path_never_silences_a_landed_accept_that_a_build_then_breaks(self):
        self.landed()
        bogus = manifest('T2', ['src/**'], 'true')
        bogus['docs/tasks/T2/task.json']['retires'] = ['acceptance']  # on main already, from before it was checked
        self.p.main_commit('spec of T2', dict(bogus, **{'tests/acceptance/T2/test_t2.sh': 'exit 1\n'}))
        self.p.pr('T2', {'src/big.txt': None})  # a build of another task that breaks what T1 proved
        self.assertIn('accept of landed task T1 failed', self.p.run()[0][0])

    def test_a_retired_case_does_not_silence_the_other_cases_of_the_same_accept(self):
        keep = {'tests/acceptance/T1/test_keep.sh': 'test -f src/big.txt\n'}
        self.landed('sh tests/acceptance/T1/test_old.sh tests/acceptance/T1/test_keep.sh', keep)
        out = self.spec(['tests/acceptance/T1/test_old.sh'], {'tests/acceptance/T1/test_old.sh': None})
        self.assertIn('accept of landed task T1 failed', out)  # that accept still names the case it needs

    def test_a_retired_case_stops_a_landed_accept_that_runs_only_it(self):
        self.landed()
        out = self.spec(['tests/acceptance/T1/test_old.sh'], {'tests/acceptance/T1/test_old.sh': None})
        self.assertIn('waiting for approvals', out)


@slow
class RecutTasks(unittest.TestCase):
    """T6: a re-cut `<n>.r` replaces the manifest of a task whose build has not landed, and may add acceptance tests;
    it retires a landed acceptance test only by naming it, and never edits one."""

    def setUp(self):
        old = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_old.sh')
        self.p = Project(files=dict(old, **{'tests/acceptance/T1/test_old.sh': 'test -f src/big.txt\n'}))
        self.new = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_small.sh')
        self.small = {'tests/acceptance/T1/test_small.sh': 'test -f src/small.txt\n'}

    def pr(self, files, tid='T1.r'):
        self.p.pr(tid, files)
        return self.p.run()[0][-1]

    def test_a_recut_that_narrows_the_task_is_graded_reviewed_and_lands_as_task_dot_r(self):
        narrower = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_small.sh')
        narrower['docs/tasks/T1/task.json']['retires'] = ['tests/acceptance/T1/test_old.sh']  # the wide test goes
        pr = self.p.pr('T1.r', dict(narrower, **self.small, **{'tests/acceptance/T1/test_old.sh': None}))
        self.assertIn('waiting for approvals: spec: one reviewer', self.p.run()[0][0])
        self.p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged: Task: T1.r', self.p.run()[0][0])
        self.assertIn('T1.r', self.p.landed())
        self.p.pr('T1', {'src/small.txt': 'x'})  # the build is then graded by the narrower accept
        self.assertIn('merged: Task: T1', self.p.run()[0][-1])

    def test_a_recut_is_refused_once_the_build_has_landed_and_the_id_lands_once(self):
        self.p.main_commit('landed', {'src/big.txt': 'x'})
        self.p.main_commit('Graded.\n\nTask: T1', {'x': 'y'})
        self.assertIn('already landed', self.pr(dict(self.new, **self.small)))

    def test_a_recut_may_not_change_the_code(self):
        self.assertIn('src/big.txt is outside the paths', self.pr(dict(self.new, **self.small, **{'src/big.txt': 'x'})))

    def test_a_landed_acceptance_test_is_never_edited(self):
        out = self.pr(dict(self.new, **self.small, **{'tests/acceptance/T1/test_old.sh': 'exit 1\n'}))
        self.assertIn('never edited', out)
        self.assertIn('tests/acceptance/T1/test_old.sh', out)

    def test_a_landed_acceptance_test_is_retired_only_by_naming_it(self):
        gone = {'tests/acceptance/T1/test_old.sh': None}
        self.assertIn('not named under "retires"', self.pr(dict(self.new, **self.small, **gone)))
        named = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_small.sh')
        named['docs/tasks/T1/task.json']['retires'] = ['tests/acceptance/T1/test_old.sh']
        self.assertIn('waiting for approvals', self.pr(dict(named, **self.small, **gone), tid='T1.r'))

    def test_a_recut_cannot_retire_another_tasks_acceptance_test(self):
        self.p.main_commit('other', {'tests/acceptance/T2/test_other.sh': 'test -f src/two\n'})
        gone = {'tests/acceptance/T2/test_other.sh': None}
        named = manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_small.sh')
        named['docs/tasks/T1/task.json']['retires'] = ['tests/acceptance/T2/test_other.sh']
        out = self.pr(dict(named, **self.small, **gone))
        self.assertIn('belongs to another task', out)

    def test_a_recut_may_only_narrow_its_paths_and_may_not_drop_risk_labels(self):
        wide = manifest('T1', ['**'], 'sh tests/acceptance/T1/test_small.sh')
        self.assertIn('widens', self.pr(dict(wide, **self.small)))
        inside = manifest('T1', ['src/a/**', 'src/b.txt'], 'sh tests/acceptance/T1/test_small.sh')
        self.assertIn('waiting for approvals', self.pr(dict(inside, **self.small)))

    def test_a_recut_may_not_drop_a_risk_label_of_the_old_manifest(self):
        self.p = Project(
            files=dict(
                manifest('T1', ['src/**'], 'true', risk=['security']), **{'tests/acceptance/T1/test_old.sh': 'exit 0\n'}
            )
        )
        out = self.pr(dict(manifest('T1', ['src/**'], 'sh tests/acceptance/T1/test_small.sh'), **self.small))
        self.assertIn('drops the risk label security', out)

    def test_the_new_acceptance_tests_of_a_recut_must_still_fail(self):
        out = self.pr(dict(self.new, **{'tests/acceptance/T1/test_small.sh': 'exit 0\n'}))
        self.assertIn('passes before the code exists', out)

    def test_retires_is_a_list_of_paths_in_the_manifest(self):
        good = dict(manifest('T1', ['src/**'], 'true')['docs/tasks/T1/task.json'], retires=['a.sh'])
        self.assertEqual(tasks.manifest_problems(good, None), [])
        bad = dict(good, retires='a.sh')
        self.assertTrue(any('retires' in p for p in tasks.manifest_problems(bad, None)))
        self.assertTrue(any('reserved' in p for p in tasks.manifest_problems(dict(good, id='T1.r'), None)))


@slow
class ChecksAndReviews(unittest.TestCase):
    """T7 in the merge job: the same rule as the runner, read from main."""

    CHECK, REVIEW = (
        'Factory check: build_checker family=claude\nthe tests pass',
        'Factory review: reviewer family=gpt\nlooks right',
    )

    def setUp(self):
        self.policy = {'risk_policy': DEFAULTS['risk_policy']}

    def project(self, **rules):
        return Project(dict(self.policy, **rules), files=FEATURE)

    def waiting(self, p, pr):
        return p.run()[0][0]

    def test_a_plain_build_lands_on_an_approved_check_alone(self):
        p = self.project()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        self.assertIn('waiting for approvals: none: one reviewer', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_a_check_voided_by_a_new_commit_does_not_count(self):
        p = self.project()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review_at(pr, 'bot-review', 'APPROVED', 'f' * 40)
        p.gh.reviews_[pr['number']][-1]['body'] = self.CHECK
        self.assertIn('waiting for approvals', p.run()[0][0])

    def test_a_risky_build_needs_its_check_and_a_primary_review_even_from_one_account(self):
        p = self.project(accounts=dict(RULES['accounts'], reviewer2=''))
        p.main_commit('manifest', manifest('T1', ['src/**'], 'test -f src/feature.txt', risk=['security']))
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('waiting for approvals: security: two reviewer accounts', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED', self.REVIEW)
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_one_account_and_one_model_family_cannot_satisfy_two_reviews(self):
        fam = {'models': {'primary': {'family': 'x', 'command': ['a']}, 'secondary': {'family': 'x', 'command': ['b']}}}
        p = self.project(accounts=dict(RULES['accounts'], reviewer2=''), **fam)
        p.main_commit('manifest', manifest('T1', ['src/**'], 'test -f src/feature.txt', risk=['security']))
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        p.gh.review(pr, 'bot-review', 'APPROVED', self.REVIEW.replace('gpt', 'claude'))
        self.assertIn('waiting for approvals: security: two reviewer accounts', p.run()[0][0])

    def test_a_spec_needs_the_primary_side_a_check_is_not_an_approval_of_it(self):
        p = self.project()
        spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh'))
        pr = p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: spec_checker\nok')
        self.assertIn('waiting for approvals: spec: one reviewer', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory review: spec_reviewer\nok')
        self.assertIn('merged: Task: T5.s', p.run()[0][0])


@slow
class OwnerApproval(unittest.TestCase):
    """T8: with owner_approval `every`, nothing lands until an owner approves its exact version."""

    CHECK = 'Factory check: build_checker\nthe tests pass'

    def project(self, **rules):
        base = {'risk_policy': DEFAULTS['risk_policy'], 'owner_approval': 'every', 'owners': ['the-owner']}
        return Project(dict(base, **rules), files=FEATURE)

    def test_a_plain_card_with_a_clean_check_and_no_owner_approval_does_not_land(self):
        p = self.project()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('waiting for approvals: approval: an owner', p.run()[0][0])
        self.assertEqual(p.gh.merges, [])

    def test_with_the_owners_approval_of_that_version_it_lands_and_a_new_commit_voids_it(self):
        p = self.project()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: T1', p.run()[0][0])
        p2 = self.project()
        pr = p2.pr('T1', {'src/feature.txt': 'done\n'})
        p2.gh.review_at(pr, 'the-owner', 'APPROVED', 'f' * 40)  # the owner approved an older version
        p2.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('waiting for approvals: approval: an owner', p2.run()[0][0])

    def test_the_dashboards_identity_in_approval_accounts_counts_as_an_owner(self):
        p = self.project(approval_accounts=['the-dashboard'])
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        p.gh.review(pr, 'the-dashboard', 'APPROVED', '')
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_an_agent_account_listed_as_an_owner_is_refused_with_the_reason(self):
        for key in ('owners', 'approval_accounts'):
            with self.subTest(key=key):
                p = self.project(**{key: ['bot-review']})
                with self.assertRaises(FactoryError) as e:
                    p.cfg()
                self.assertIn('bot-review', str(e.exception))
                self.assertIn('agent account', str(e.exception))
                self.assertIn("the owner approves on the page, not with an agent's account", str(e.exception))

    def test_a_card_labelled_risk_only_asks_the_owner_where_the_risk_table_does(self):
        p = self.project(owner_approval='risk')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('merged: Task: T1', p.run()[0][0])

    def test_a_spec_does_not_need_the_owner(self):
        p = self.project()
        spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh'))
        pr = p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_a.sh': 'test -f src/t5\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory review: spec_reviewer\nok')
        self.assertIn('merged: Task: T5.s', p.run()[0][0])


@slow
class AcceptedPlan(unittest.TestCase):
    """The owner accepts a plan as it stands (the record value `accept`, plan items only): the checker's questions are
    waived, the scripted `plan check` grade never is, and the pull request says what was waived."""

    ASKED = 'Factory check: plan_checker\n1. a gap in R-1\n2. an unclear acceptance line'

    def setUp(self):
        from sfk import approvals

        self.approvals = approvals
        self.store = Path(tempfile.mkdtemp()) / 'records'
        base = {
            'risk_policy': DEFAULTS['risk_policy'],
            'owner_approval': 'every',
            'owners': ['the-owner'],
            'approval_source': 'records',
            'approval_store': str(self.store),
            'approval_applied': str(Path(tempfile.mkdtemp()) / 'applied'),
            'project': 'existing',  # its plan's first wave holds two tasks: the new-project rule is not what it tests
        }
        self.p = Project(base, files=dict(FEATURE, **{'README.md': README_TEXT}))
        self.files = dict(PlanAndLessonsPRs.PLAN)

    def open(self, files=None):
        self.pr = self.p.pr('1.p', files or self.files)
        self.head = self.pr['head']['sha']
        self.p.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED', self.ASKED)

    def record(self, value='accept', item=None):
        rec = {
            'item': item or self.approvals.item('plan', self.pr['number']),
            'version': self.head,
            'value': value,
            'who': 'the-owner',
            'at': '2030-01-01T10:00:00Z',
            'via': 'test',
        }
        self.approvals.Store(self.store).put(rec)

    def test_an_accept_record_lands_a_plan_with_the_checkers_questions_open_and_says_so(self):
        self.open()
        self.assertIn('waiting for approvals', self.p.run()[0][0])  # the questions stand without it
        self.record()
        self.assertIn('merged: Task: 1.p', self.p.run()[0][0])
        said = ' '.join(c['body'] for c in self.p.gh.comments(self.pr['number']))
        self.assertIn('accepted by the owner with 2 checker questions open', said)

    def test_a_plan_that_fails_its_own_check_is_never_accepted_past_it(self):
        text = REQUIREMENT_TEXT.replace('None.', 'Should exports include deleted rows?')
        self.open(dict(self.files, **{'docs/plan/requirement.md': text}))
        self.record()
        self.assertIn('grade failed: plan check:', self.p.run()[0][0])

    def test_an_accept_record_for_an_older_head_does_not_count(self):
        self.open()
        self.record()  # for the head the checker questioned
        newer = self.p.branch('task/1.p', dict(self.files, **{'docs/plan/note.md': '# Note\n'}), msg='more')
        self.p.gh.push(self.pr, newer)
        self.p.gh.review(self.pr, 'bot-review', 'CHANGES_REQUESTED', self.ASKED)
        self.assertIn('waiting for approvals', self.p.run()[0][0])

    def test_accept_is_for_plan_items_only(self):
        from sfk import approvals

        self.open()
        rec = {
            'item': approvals.item('card', '1'),
            'version': self.head,
            'value': 'accept',
            'who': 'the-owner',
            'at': '2030-01-01T10:00:00Z',
            'via': 'test',
        }
        why = approvals.refusal(
            Path(approvals.name_of(rec)),
            rec,
            self.p.cfg(),
            {rec['item']: {'version': self.head, 'values': ['approve', 'accept']}},
        )
        self.assertIn('plan', why)

    def test_a_plain_approve_record_does_not_waive_the_checkers_questions(self):
        self.open()
        self.record('approve')
        self.assertIn('waiting for approvals: plan: one reviewer', self.p.run()[0][0])


@slow
class ApprovalRecords(unittest.TestCase):
    """The owner's approval from the approval records (`approval_source: records`), through the one reader."""

    CHECK = 'Factory check: build_checker\nthe tests pass'

    def setUp(self):
        from sfk import approvals

        self.approvals = approvals
        self.store = Path(tempfile.mkdtemp()) / 'records'
        self.applied = Path(tempfile.mkdtemp()) / 'applied'
        base = {
            'risk_policy': DEFAULTS['risk_policy'],
            'owner_approval': 'every',
            'owners': ['the-owner'],
            'approval_source': 'records',
            'approval_store': str(self.store),
            'approval_applied': str(self.applied),
        }
        self.p = Project(base, files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.head = self.pr['head']['sha']
        self.p.gh.review(self.pr, 'bot-review', 'APPROVED', self.CHECK)

    def record(self, version=None, who='the-owner', value='approve', at='2030-01-01T10:00:00Z'):
        return {
            'item': self.approvals.item('card', 'T1'),
            'version': version or self.head,
            'value': value,
            'who': who,
            'at': at,
            'via': 'test',
        }

    def test_a_github_review_by_an_owner_does_not_count_with_records(self):
        self.p.gh.review(self.pr, 'the-owner', 'APPROVED', '')
        self.assertIn('waiting for approvals: approval: an owner', self.p.run()[0][0])

    def test_a_record_for_exactly_this_version_lands_it_and_is_marked_applied_once(self):
        rec = self.record()
        self.approvals.Store(self.store).put(rec)
        self.assertIn('merged: Task: T1', self.p.run()[0][0])
        self.assertTrue(self.approvals.Applied(self.applied).has(rec))

    def test_an_owner_who_holds_and_then_approves_lands_it_without_waiting_for_the_hold_to_run_out(self):
        store = self.approvals.Store(self.store)
        store.put(self.record(value='hold', at='2030-01-01T10:00:00Z'))
        self.assertIn('waiting for approvals: approval: an owner', self.p.run()[0][0])
        store.put(self.record(value='approve', at='2030-01-01T12:00:00Z'))
        self.assertIn('merged: Task: T1', self.p.run()[0][0])

    def test_a_record_for_an_older_version_does_not_land_the_newer_one(self):
        self.approvals.Store(self.store).put(self.record(version='f' * 40))
        self.assertIn('waiting for approvals: approval: an owner', self.p.run()[0][0])

    def test_a_record_by_someone_who_is_not_an_owner_or_a_hold_does_not_land_it(self):
        self.approvals.Store(self.store).put(self.record(who='a-stranger'))
        self.approvals.Store(self.store).put(self.record(value='hold'))
        self.assertIn('waiting for approvals: approval: an owner', self.p.run()[0][0])

    def test_records_with_no_store_is_refused_when_the_config_loads_and_never_falls_back_to_reviews(self):
        p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
            },
            files=FEATURE,
        )
        with self.assertRaises(FactoryError) as e:
            p.cfg()
        self.assertIn('approval_store', str(e.exception))
        for bad in ('anywhere', ''):
            self.assertTrue(rule_problems(dict(DEFAULTS, approval_source=bad)), bad)

    def test_the_item_the_page_shows_is_the_item_the_merge_job_reads(self):
        from sfk import page

        p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.applied),
            },
            files=manifest('7', ['src/**'], 'test -f src/feature.txt'),
        )
        pr = p.pr('7', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        shown = page.waiting_items(
            [{'n': 7, 'title': 'Card 7', 'owner': True, 'version': head, 'values': ['approve', 'hold']}]
        )[0]
        rec = dict(self.record(version=head), item=shown['item'])
        self.assertEqual(shown['item'], self.approvals.item('card', '7'))
        self.approvals.Store(self.store).put(rec)
        self.assertIn('merged: Task: 7', p.run()[0][0])

    def test_items_are_built_by_one_function_with_the_four_kinds(self):
        a = self.approvals
        self.assertEqual(
            [a.item('card', 'T1'), a.item('plan', 12), a.item('lessons', 12), a.item('release', 'abc123', 0)],
            ['card/T1', 'plan/12', 'lessons/12', 'release/abc123/0'],
        )
        with self.assertRaises(FactoryError):
            a.item('mystery', '1')

    def test_with_reviews_as_the_source_nothing_changes(self):
        p = Project(
            {'risk_policy': DEFAULTS['risk_policy'], 'owner_approval': 'every', 'owners': ['the-owner']},
            files=dict(FEATURE, **{'README.md': README_TEXT}),
        )
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: T1', p.run()[0][0])


@slow
class PlanAndLessonsPRs(unittest.TestCase):
    """T12: a plan is a pull request of its own kind (`<n>.p`), a lessons change another (`<n>.l`); each changes
    only its own files, is graded by its own check and lands only with a clean check and the owner's approval."""

    CHECK = 'Factory check: plan_checker\nread it: clean'
    PLAN = {
        'docs/plan/requirement.md': REQUIREMENT_TEXT,
        'docs/program/PRD.md': PRD_TEXT,
        'docs/plan/wave-1.json': WAVE_TEXT,
    }

    def project(self):
        return Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'project': 'existing',  # its first wave holds two tasks: the new-project rule is not what it tests
            },
            files=dict(FEATURE, **{'README.md': README_TEXT}),
        )

    def test_a_finished_plan_lands_only_with_a_clean_check_and_the_owners_approval_of_that_version(self):
        p = self.project()
        pr = p.pr('1.p', self.PLAN)
        self.assertIn('waiting for approvals', p.run()[0][0])
        p.gh.review(pr, 'bot-review', 'APPROVED', self.CHECK)
        self.assertIn('waiting for approvals: approval: an owner', p.run()[0][0])  # the check alone is not enough
        p2 = self.project()
        pr2 = p2.pr('1.p', self.PLAN)
        p2.gh.review(pr2, 'the-owner', 'APPROVED', '')
        self.assertIn('waiting for approvals: plan: one reviewer', p2.run()[0][0])  # the owner alone is not enough
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 1.p', p.run()[0][0])

    def test_a_plan_pull_request_that_also_touches_code_is_refused(self):
        p = self.project()
        p.pr('1.p', dict(self.PLAN, **{'src/feature.txt': 'x'}))
        self.assertIn('src/feature.txt is outside the paths of task 1.p', p.run()[0][0])

    def test_a_plan_with_an_open_question_is_failed_by_the_grade_with_the_line(self):
        p = self.project()
        text = REQUIREMENT_TEXT.replace('None.', 'Should exports include deleted rows?')
        p.pr('1.p', dict(self.PLAN, **{'docs/plan/requirement.md': text}))
        out = p.run()[0][0]
        self.assertIn('grade failed: plan check:', out)
        self.assertIn('docs/plan/requirement.md:15:', out)

    def test_a_plan_may_add_one_pointer_line_at_the_top_of_an_old_status_document_and_nothing_else_there(self):
        from sfk import plan as plan_mod

        old = '# Status\n\nAll green.\n'
        p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'project': 'existing',
                'status_docs': ['docs/status.md'],
            },
            files=dict(FEATURE, **{'README.md': README_TEXT, 'docs/status.md': old}),
        )
        pointed = plan_mod.POINTER + '.\n\n' + old
        p.pr('1.p', dict(self.PLAN, **{'docs/status.md': pointed}))
        self.assertIn('waiting for approvals', p.run()[0][0])
        q = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'project': 'existing',
                'status_docs': ['docs/status.md'],
            },
            files=dict(FEATURE, **{'README.md': README_TEXT, 'docs/status.md': old}),
        )
        q.pr('1.p', dict(self.PLAN, **{'docs/status.md': pointed + 'And a quiet edit.\n'}))
        self.assertIn('docs/status.md is outside the plan paths', q.run()[0][0])

    def test_a_lessons_change_that_deletes_the_lessons_file_is_refused_in_words(self):
        p = Project(
            {'owner_approval': 'every', 'owners': ['the-owner']},
            files=dict(FEATURE, **{'README.md': README_TEXT}, **self.lessons([])),
        )
        p.pr('3.l', {'.factory/lessons.md': None})
        out = p.run()[0][0]
        self.assertIn('the lessons file is missing', out)
        self.assertNotIn('error', out.split(':')[0])

    def lessons(self, lines):
        body = '# Lessons\n\n## Spec\n\n## Build\n\n## Review\n' + ''.join(lines)
        return {'.factory/lessons.md': body}

    def test_a_lessons_change_may_change_only_the_lessons_file_and_its_cap_is_the_setting(self):
        p = self.project()
        p.pr('2.l', dict(self.lessons([]), **{'src/feature.txt': 'x'}))
        self.assertIn('src/feature.txt is outside the paths of task 2.l', p.run()[0][0])
        ok = Project(
            {'lessons_max_lines': 100, 'owner_approval': 'every', 'owners': ['the-owner']},
            files=dict(FEATURE, **{'README.md': README_TEXT}),
        )
        ok.pr('2.l', self.lessons(['\n'] * 93))  # 7 lines of template + 93 = 100
        self.assertNotIn('past the cap', ok.run()[0][0])
        over = Project(
            {'lessons_max_lines': 100, 'owner_approval': 'every', 'owners': ['the-owner']},
            files=dict(FEATURE, **{'README.md': README_TEXT}),
        )
        over.pr('2.l', self.lessons(['\n'] * 94))  # line 101
        out = over.run()[0][0]
        self.assertIn('line 101 is past the cap of 100 lines', out)

    def test_a_lesson_not_in_the_agreed_form_is_refused_and_a_good_one_needs_the_owner(self):
        p = self.project()
        pr = p.pr('2.l', self.lessons(['- be careful\n']))
        self.assertIn('is not in the agreed form', p.run()[0][0])
        good = (
            '- Next time I see a missing header, I will check the CSV first, because the export breaks without it. '
            '(seen: #1; fired: 0; real: 0)\n'
        )
        p2 = self.project()
        pr2 = p2.pr('2.l', self.lessons([good]))
        self.assertIn('waiting for approvals', p2.run()[0][0])
        p2.gh.review(pr2, 'bot-review', 'APPROVED', 'Factory check: plan_checker\nok')
        p2.gh.review(pr2, 'the-owner', 'APPROVED', '')
        self.assertIn('merged: Task: 2.l', p2.run()[0][0])
        self.assertIsNotNone(pr)


if __name__ == '__main__':
    unittest.main()
