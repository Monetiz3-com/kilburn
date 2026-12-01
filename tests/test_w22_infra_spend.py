"""The spend limit through the machine's pass and the page: the plan's cost plus the cost already known over the limit
is refused outright with the numbers in words, equal is allowed, and a cost that is not known (no command, a command
that fails, a number nobody can read) is said to be unknown and needs the owner: never zero."""

import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import page as infra_page
from infra import words
from infra_stand_in import read, says, start  # noqa: F401
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob


class Spent(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        start(
            {
                'infra.plan': types.SimpleNamespace(read=read, words=lambda p: 'The plan makes %d.' % len(p['made'])),
                'infra.lint': types.SimpleNamespace(problems=lambda tree, cfg: []),
            }
        )

    def project(self, spent=None, **more):
        rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'approval_store': str(Path(tempfile.mkdtemp()) / 'records'),
            'owners': ['olive'],
            'infra_plan_cmd': 'cat infra/plan.json > "$FACTORY_INFRA_PLAN"',
            'infra_show_cmd': 'cat "$FACTORY_INFRA_PLAN"',
            'infra_backend': 's3://state/prod',
        }
        self.p = Project(dict(rules, **more), files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', {'infra/plan.json': {'made': 1, 'changed': 0, 'removed': 0}}, branch='task/1')
        for name, text in (
            spent or {}
        ).items():  # the cost of plans applied before: one file in each kept folder (set after the branch: it cleans)
            (self.p.root / '.factory' / 'infra' / name).mkdir(parents=True)
            (self.p.root / '.factory' / 'infra' / name / 'spent').write_text(text)
        self.p.gh.post_status(self.pr['head']['sha'], 'factory/scan', 'success', 'x')
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        return self.p.gh.status_of(self.pr['head']['sha'], infra_page.CONTEXT), infra_page.items(
            self.p.gh, self.p.cfg(), self.p.root
        )

    def test_under_the_limit_is_offered_with_the_numbers(self):
        st, (item,) = self.project(infra_cost_cmd='echo 40', infra_spend_limit=100)
        self.assertEqual(st['state'], 'success')
        self.assertIn(words.COST % (40, 0, 40, 100), item['sentence'])
        self.assertNotIn(words.COST_UNKNOWN, item['sentence'])

    def test_exactly_at_the_limit_is_allowed(self):
        st, items = self.project(infra_cost_cmd='echo 40', infra_spend_limit=40)
        self.assertEqual((st['state'], len(items)), ('success', 1))

    def test_over_the_limit_is_refused_with_the_numbers_and_nothing_is_kept_or_offered(self):
        st, items = self.project(infra_cost_cmd='echo 40.5', infra_spend_limit=40)
        self.assertEqual((st['state'], items), ('failure', []))
        self.assertEqual(st['description'], words.OVER % (40.5, 0, 40.5, 40))
        self.assertFalse(list((self.p.root / '.factory' / 'infra').glob('*/plan.bin')))
        self.assertNotIn('factory-infra-plan', json.dumps(self.p.gh.comments(1)))

    def test_what_is_already_spent_counts_toward_the_limit(self):
        st, items = self.project(infra_cost_cmd='echo 40', infra_spend_limit=100, spent={'a' * 12: '70'})
        self.assertEqual((st['state'], items), ('failure', []))
        self.assertEqual(st['description'], words.OVER % (40, 70, 110, 100))

    def test_no_cost_command_is_unknown_and_needs_the_owner_not_zero(self):
        st, (item,) = self.project(infra_spend_limit=1)
        self.assertEqual(st['state'], 'success')
        self.assertIn(words.COST_UNKNOWN, item['sentence'])
        self.assertNotIn('within the limit', item['sentence'])

    def test_a_cost_nobody_can_read_is_unknown_never_zero(self):
        for printed in ('about 40 dollars', 'nan', '-5', 'inf', '', '$12', '1,5'):
            with self.subTest(printed=printed):
                st, (item,) = self.project(infra_cost_cmd="printf '%s' '" + printed + "'", infra_spend_limit=1)
                self.assertEqual(st['state'], 'success')
                self.assertIn(words.COST_UNKNOWN, item['sentence'])
                self.assertNotIn('within the limit', item['sentence'])

    def test_a_cost_command_that_fails_is_unknown(self):
        st, (item,) = self.project(infra_cost_cmd='echo 3; exit 1', infra_spend_limit=100)
        self.assertIn(words.COST_UNKNOWN, item['sentence'])

    def test_a_spent_record_that_is_unknown_makes_the_total_unknown(self):
        st, (item,) = self.project(infra_cost_cmd='echo 1', infra_spend_limit=100, spent={'b' * 12: 'unknown'})
        self.assertIn(words.COST_UNKNOWN, item['sentence'])

    def applied_on_main(self, kept=(), text='applied ' + 'c' * 12):
        """A version of main that changes the infrastructure and that GitHub's own status says was applied (with the
        words `text`); `kept` are the `spent` files this computer holds for what was applied."""
        from infra import apply

        self.project(infra_cost_cmd='echo 1', infra_spend_limit=1000)
        sha = self.p.main_commit('Infra (#9)', {'infra/plan.json': {'made': 2}})
        self.p.gh.post_status(sha, apply.CONTEXT, 'success', text)  # as the machine posts it
        folder = self.p.root / '.factory' / 'infra'
        for name, body in dict(kept).items():
            (folder / name).mkdir(parents=True)
            (folder / name / 'spent').write_text(body)
        return apply, self.p.gh, self.p.cfg(), self.p.root

    def test_a_lost_ledger_is_an_unknown_total_never_zero_and_needs_the_second_yes(self):
        apply, gh, cfg, root = self.applied_on_main()  # GitHub says one was applied; this computer holds no record
        self.assertTrue(apply.lost(gh, cfg, root))
        self.assertIsNone(apply.spent(gh, cfg, root))
        self.assertEqual(apply.unchecked(gh, cfg, root), [words.UNCHECKED])
        self.assertEqual(apply.unchecked(gh, dict(cfg, infra_spend_limit=0), root), [])  # no limit: nothing to check

    def test_a_ledger_that_holds_what_github_shows_is_a_known_total(self):
        apply, gh, cfg, root = self.applied_on_main(kept={'c' * 12 + 'f' * 52: '900'})  # named by the plan's hash
        self.assertEqual((apply.lost(gh, cfg, root), apply.spent(gh, cfg, root)), (False, 900))
        self.assertEqual(apply.unchecked(gh, cfg, root), [])

    def test_a_stray_cost_file_under_another_name_hides_no_lost_one(self):
        apply, gh, cfg, root = self.applied_on_main(kept={'d' * 12: '0'})  # a count would say one for one
        self.assertTrue(apply.lost(gh, cfg, root))
        self.assertIsNone(apply.spent(gh, cfg, root))

    def test_a_main_that_cannot_be_read_is_a_lost_record_not_none_applied(self):
        from sfk.common import git

        apply, gh, cfg, root = self.applied_on_main(kept={'c' * 12: '5'})
        git(root, 'update-ref', '-d', 'refs/remotes/origin/' + cfg['main'])  # the remote ref is gone
        apply.SEEN.clear()
        self.assertTrue(apply.lost(gh, cfg, root))
        self.assertIsNone(apply.spent(gh, cfg, root))

    def test_with_no_account_of_the_machine_named_no_status_is_believed_and_the_record_is_lost(self):
        apply, gh, cfg, root = self.applied_on_main(kept={'c' * 12: '5'})
        none = dict(cfg, accounts=dict(cfg['accounts'], merger=''))
        self.assertTrue(apply.lost(gh, none, root))
        self.assertEqual(apply.unchecked(gh, none, root), [words.UNCHECKED])

    def test_the_cost_in_the_status_rebuilds_the_total_after_the_folder_is_lost(self):
        apply, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 150.0')
        self.assertEqual((apply.lost(gh, cfg, root), apply.spent(gh, cfg, root)), (False, 150.0))
        self.assertEqual((apply.rebuilt(gh, cfg, root), apply.unchecked(gh, cfg, root)), (150.0, []))

    def newest_infra_version(self, root, cfg):
        from sfk.common import git

        path = cfg['infra_dir'].strip('/') + '/'
        out = git(root, 'log', '-1', '--format=%H', 'refs/remotes/origin/' + cfg['main'], '--', path)
        return out.stdout.strip()

    def test_a_cache_warmed_by_one_process_is_not_believed_after_another_applied_and_the_folder_was_lost(self):
        import shutil

        from infra import apply

        apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'a' * 12 + ' cost 5.0', kept={'a' * 12: '5.0'})
        self.assertEqual(apply_.spent(gh, cfg, root), 5.0)  # this process has read GitHub's record: 5.0
        sha = self.newest_infra_version(root, cfg)
        gh.post_status(sha, apply.CONTEXT, 'success', 'applied ' + 'b' * 12 + ' cost 700.0')  # another process applied
        shutil.rmtree(root / '.factory' / 'infra')  # and the folder is lost
        self.assertEqual(apply_.spent(gh, cfg, root), 700.0)  # a loss is judged from a fresh read, not from memory

    def test_the_reviewers_sequence_a_read_made_beside_the_same_files_before_another_apply_is_not_served_again(self):
        import shutil

        from infra import apply

        apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 5.0', kept={'c' * 12: '5.0'})
        self.assertEqual(apply_.spent(gh, cfg, root), 5.0)  # A warms with the files {c}
        gh.post_status(
            self.newest_infra_version(root, cfg), apply.CONTEXT, 'success', 'applied ' + 'e' * 12 + ' cost 700.0'
        )
        folder = root / '.factory' / 'infra' / ('e' * 12)
        folder.mkdir(parents=True)
        (folder / 'spent').write_text('700.0')  # B applies and writes its file: A now reads beside {c, e}
        self.assertEqual(apply_.spent(gh, cfg, root), 705.0)
        shutil.rmtree(folder)  # the folder is lost and only {c} is left: not the read made before B's apply
        self.assertEqual(apply_.spent(gh, cfg, root), 705.0)  # e's cost is rebuilt from GitHub's record

    def test_removal_if_the_cache_ignored_the_files_held_the_older_total_would_stand(self):
        import shutil

        from infra import apply

        apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'a' * 12 + ' cost 5.0', kept={'a' * 12: '5.0'})
        with mock.patch.object(apply_, 'held', lambda root: frozenset()):  # a read is believed whatever files are held
            apply_.spent(gh, cfg, root)
            gh.post_status(
                self.newest_infra_version(root, cfg), apply.CONTEXT, 'success', 'applied ' + 'b' * 12 + ' cost 700.0'
            )
            shutil.rmtree(root / '.factory' / 'infra')
            self.assertEqual(apply_.spent(gh, cfg, root), 5.0)  # the total the files check corrects

    def test_a_read_is_not_believed_after_a_minute_even_when_nothing_else_changed(self):
        from infra import apply

        apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 5.0', kept={'c' * 12: '5.0'})
        clock = [1000.0]
        with mock.patch.object(apply_.time, 'monotonic', lambda: clock[0]):
            self.assertEqual(apply_.record(gh, cfg, root), {'c' * 12: 5.0})
            gh.post_status(
                self.newest_infra_version(root, cfg), apply.CONTEXT, 'success', 'applied ' + 'c' * 12 + ' cost 9.0'
            )
            clock[0] += 30
            self.assertEqual(apply_.record(gh, cfg, root), {'c' * 12: 5.0})  # still inside the minute: remembered
            clock[0] += 31
            self.assertEqual(apply_.record(gh, cfg, root), {'c' * 12: 9.0})  # a minute old: read again

    def test_removal_without_the_bound_a_read_is_believed_for_ever(self):
        from infra import apply

        apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 5.0', kept={'c' * 12: '5.0'})
        clock = [1000.0]
        with (
            mock.patch.object(apply_.time, 'monotonic', lambda: clock[0]),
            mock.patch.object(apply_, 'KEEP_SECONDS', 10**9),
        ):
            apply_.record(gh, cfg, root)
            gh.post_status(
                self.newest_infra_version(root, cfg), apply.CONTEXT, 'success', 'applied ' + 'c' * 12 + ' cost 9.0'
            )
            clock[0] += 61
            self.assertEqual(apply_.record(gh, cfg, root), {'c' * 12: 5.0})  # the stale answer the bound prevents

    def test_two_statuses_for_one_plan_with_different_costs_count_the_larger_whichever_is_older(self):
        from infra import apply

        for first, second in (('100.0', '900.0'), ('900.0', '100.0')):
            apply_, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost ' + first)
            older = self.newest_infra_version(root, cfg)
            newer = self.p.main_commit('Infra again (#10)', {'infra/plan.json': {'made': 3}})
            gh.post_status(newer, apply.CONTEXT, 'success', 'applied ' + 'c' * 12 + ' cost ' + second)
            apply_.SEEN.clear()
            self.assertEqual(apply_.record(gh, cfg, root), {'c' * 12: 900.0}, (first, second, older))

    def test_a_file_that_says_zero_does_not_beat_a_status_that_says_nine_hundred(self):
        apply, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 900.0', kept={'c' * 12: '0'})
        self.assertEqual(apply.spent(gh, cfg, root), 900.0)

    def test_the_other_way_a_larger_file_stands_over_a_smaller_status(self):
        apply, gh, cfg, root = self.applied_on_main(text='applied ' + 'c' * 12 + ' cost 10.0', kept={'c' * 12: '40'})
        self.assertEqual(apply.spent(gh, cfg, root), 40)

    def test_github_is_asked_only_when_a_limit_is_set_and_once_for_each_version_of_main(self):
        from sfk import release

        apply, gh, cfg, root = self.applied_on_main()
        calls = []
        real = release.status_of
        with mock.patch.object(release, 'status_of', lambda *a: calls.append(1) or real(*a)):
            apply.SEEN.clear()
            apply.spent(gh, dict(cfg, infra_spend_limit=0), root)
            apply.unchecked(gh, dict(cfg, infra_spend_limit=0), root)
            self.assertEqual(calls, [])  # no limit: nothing is asked
            apply.spent(gh, cfg, root)
            apply.unchecked(gh, cfg, root)
            apply.lost(gh, cfg, root)
            self.assertEqual(len(calls), 1)  # one version changes the infrastructure: read once for all three

    def test_removal_without_the_check_a_lost_ledger_reads_as_zero_and_the_limit_resets(self):
        apply, gh, cfg, root = self.applied_on_main()
        with mock.patch.object(apply, 'lost', lambda *a: False), mock.patch.object(apply, 'missing', lambda *a: {}):
            self.assertEqual(apply.spent(gh, cfg, root), 0)  # what the plain sum of files did
            self.assertEqual(apply.unchecked(gh, cfg, root), [])

    def test_no_limit_is_said_on_the_page(self):
        st, (item,) = self.project(infra_cost_cmd='echo 99999')
        self.assertEqual(st['state'], 'success')
        self.assertIn(words.NO_LIMIT, item['sentence'])


if __name__ == '__main__':
    unittest.main()
