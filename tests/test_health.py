"""The LAND ON MAIN rule as health readings that fail at their limits."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from reporting import health

from fake import FakeGitHub
from helpers import repo_with_origin, sh
from sfk.common import FactoryError

NOW = '2026-11-22T12:00:00Z'
HOUR = 3600
T = 1795348800  # NOW as a unix time


def commit(root, name, hours_ago, branch=None, push=None):
    stamp = '@%d +0000' % (T - int(hours_ago * HOUR))
    env = dict(os.environ, GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_DATE=stamp)
    if branch:
        sh('git', '-C', str(root), 'checkout', '-q', '-B', branch)
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(name)
    sh('git', '-C', str(root), 'add', '-A')
    import subprocess

    subprocess.run(['git', '-C', str(root), 'commit', '-q', '-m', name], env=dict(env, **_id()), check=True)
    if push:
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'HEAD:refs/heads/' + push)


def _id():
    from helpers import ID

    return ID


class Health(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, {'FACTORY_NOW': NOW})
        p.start()
        self.addCleanup(p.stop)
        self.tmp, self.root = repo_with_origin()
        commit(self.root, 'app2.py', 5, push='main')

    def test_now_constant_matches(self):
        from sfk.common import now

        self.assertEqual(int(now().timestamp()), T)

    def test_clean_project_passes(self):
        r = health.readings(self.root, 'main', FakeGitHub())
        self.assertEqual(r['failing'], [], r)
        self.assertTrue(r['ok'])
        self.assertEqual(r['days_since_merge_to_main'], 0.2)

    def test_two_days_without_a_merge_fails(self):
        sh('git', '-C', str(self.root), 'reset', '-q', '--hard', 'HEAD~1')
        commit(self.root, 'app3.py', 49)
        sh('git', '-C', str(self.root), 'push', '-q', '-f', 'origin', 'HEAD:main')
        r = health.readings(self.root, 'main', FakeGitHub())
        self.assertIn('days_since_merge_to_main', r['failing'])

    def test_never_merge_stale_draft_and_pathless_prs_fail(self):
        gh = FakeGitHub()
        a = gh.open_pr(1)
        a.update(title='CI only: do not merge', base={'ref': 'main'}, updated_at=NOW)
        b = gh.open_pr(2, draft=True)
        b.update(title='work', base={'ref': 'main'}, updated_at='2026-11-20T11:00:00Z')
        c = gh.open_pr(3)
        c.update(title='stacked', base={'ref': 'feature'}, body='', updated_at=NOW)
        d = gh.open_pr(4)
        d.update(title='stacked ok', base={'ref': 'feature'}, body='Lands via #103 then main.', updated_at=NOW)
        e = gh.open_pr(5, draft=True)
        e.update(title='fresh draft', base={'ref': 'main'}, updated_at='2026-11-21T13:00:00Z')
        for pr in (a, b, c, d, e):
            pr.update(created_at=NOW, additions=10, deletions=5)
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['never_merge_prs'], [101])
        self.assertEqual(r['stale_drafts'], [102])
        self.assertEqual(r['prs_with_no_path_to_main'], [103])
        self.assertEqual(sorted(r['failing']), ['never_merge_prs', 'prs_with_no_path_to_main', 'stale_drafts'])

    def test_custody_ref_without_pr_fails_after_24h_unless_disposed(self):
        commit(self.root, 'w1.py', 30, branch='wip/old', push='wip/old')
        commit(self.root, 'w2.py', 3, branch='wip/new', push='wip/new')
        commit(self.root, 'w3.py', 30, branch='review/haspr', push='review/haspr')
        commit(self.root, 'w4.py', 30, branch='feature/x', push='feature/x')
        sh('git', '-C', str(self.root), 'checkout', '-q', 'main')
        gh = FakeGitHub()
        gh.open_pr(9)['head']['ref'] = 'review/haspr'
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['custody_refs_without_pr'], ['wip/old'])
        self.assertIn('custody_refs_without_pr', r['failing'])
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'dispositions.json').write_text(json.dumps({'refs': {'wip/old': 'spike, dropped'}}))
        commit(self.root, '.factory/keep', 1, push='main')
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['custody_refs_without_pr'], [])
        for i, bad in enumerate(({'refs': 'wip/old'}, {'refs': 7}, {'refs': ['wip/old']})):
            (self.root / '.factory' / 'dispositions.json').write_text(json.dumps(bad))
            commit(self.root, '.factory/keep%d' % i, 1, push='main')
            with self.subTest(refs=bad['refs']), self.assertRaises(FactoryError):
                health.readings(self.root, 'main', gh)

    def test_unpushed_work_fails_after_two_hours(self):
        commit(self.root, 'local1.py', 1)
        self.assertNotIn('unpushed_commits_over_2h', health.readings(self.root, 'main', FakeGitHub())['failing'])
        commit(self.root, 'local0.py', 3, branch='side')
        r = health.readings(self.root, 'main', FakeGitHub())
        self.assertEqual(len(r['unpushed_commits_over_2h']), 1)
        self.assertIn('unpushed_commits_over_2h', r['failing'])

    def test_pr_open_over_two_days_or_over_400_lines_fails(self):
        gh = FakeGitHub()
        rows = [
            (1, '2026-11-22T00:00:00Z', 300, 100),  # 12 h old, 400 lines: within both limits
            (2, '2026-11-20T11:00:00Z', 10, 0),  # 49 h old
            (3, NOW, 350, 51),  # 401 lines
            (4, None, None, None),  # no creation time or size: cannot be read, so it fails
        ]
        for n, created, add, rm in rows:
            gh.open_pr(n).update(
                title='t', base={'ref': 'main'}, updated_at=NOW, created_at=created, additions=add, deletions=rm
            )
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['open_prs_over_2_days'], [102, 104])
        self.assertEqual(r['prs_over_400_lines'], [103, 104])
        self.assertIn('open_prs_over_2_days', r['failing'])
        self.assertIn('prs_over_400_lines', r['failing'])

    def test_decision_is_due_within_a_day_and_records_a_default(self):
        gh = FakeGitHub()
        fresh = gh.add_issue(1, 'Which store?\n\nDefault: files', labels=('decision',))
        fresh['created_at'] = '2026-11-22T01:00:00Z'
        r = health.readings(self.root, 'main', gh)
        self.assertEqual((r['decisions_past_deadline'], r['decisions_without_default']), ([], []))
        self.assertTrue(r['ok'], r)
        late = gh.add_issue(2, 'Which queue?\n\nDefault: none yet', labels=('decision',))
        late['created_at'] = '2026-11-21T11:00:00Z'
        bare = gh.add_issue(3, 'Which cache?', labels=('decision',))
        bare['created_at'] = NOW
        gh.add_issue(4, 'not a decision')
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['decisions_past_deadline'], [2])
        self.assertEqual(r['decisions_without_default'], [3])
        self.assertIn('decisions_past_deadline', r['failing'])
        self.assertIn('decisions_without_default', r['failing'])

    def merged_pr(self, gh, n, ref, merged_at, base='main', repo='acme/widgets'):
        pr = gh.open_pr(n)
        pr.update(
            state='closed',
            merged_at=merged_at,
            head={'sha': 'b' * 40, 'ref': ref, 'repo': {'full_name': repo}},
            base={'ref': base, 'repo': {'full_name': 'acme/widgets'}},
        )
        return pr

    def test_a_merged_prs_branch_left_over_7_days_after_its_merge_fails_unless_disposed(self):
        for name in (
            'done/old',
            'done/squash',
            'done/late',
            'done/bad',
            'done/reused',
            'done/release',
            'done/fork',
            'done/empty',
            'done/closed',
            'done/again',
            'done/twice',
            'done/masked',
        ):
            commit(self.root, name.replace('/', '-') + '.py', 10 * 24, branch=name, push=name)
        sh('git', '-C', str(self.root), 'checkout', '-q', 'main')
        gh = FakeGitHub()
        self.merged_pr(gh, 1, 'done/old', '2026-11-14T11:00:00Z')  # merged 8 days ago: overdue
        self.merged_pr(gh, 2, 'done/squash', '2026-11-14T11:00:00Z')  # squash: the tip is not on main, still overdue
        self.merged_pr(gh, 3, 'done/late', '2026-11-22T11:00:00Z')  # a 10-day-old tip merged an hour ago: not due
        self.merged_pr(gh, 4, 'done/bad', 'last week')  # a merge time that cannot be read counts as overdue
        self.merged_pr(gh, 11, 'done/empty', '')  # an empty merge time is a merge that cannot be dated: overdue
        self.merged_pr(gh, 12, 'done/closed', None)  # closed without a merge: not this reading's business
        self.merged_pr(gh, 13, 'done/again', '2026-11-01T00:00:00Z')  # merged three weeks ago, then the name reused
        self.merged_pr(gh, 14, 'done/again', '2026-11-22T11:00:00Z')  # and merged again an hour ago: not due
        self.merged_pr(gh, 15, 'done/twice', '2026-11-01T00:00:00Z')  # two old merges, one of them unreadable:
        self.merged_pr(gh, 16, 'done/twice', 'soon')  # still overdue
        self.merged_pr(gh, 17, 'done/masked', 'unreadable')  # an unreadable merge is not hidden by
        self.merged_pr(gh, 18, 'done/masked', '2026-11-22T11:00:00Z')  # a readable one an hour ago
        self.merged_pr(gh, 5, 'done/gone', '2026-11-01T00:00:00Z')  # its branch is already deleted
        self.merged_pr(gh, 6, 'done/reused', '2026-11-01T00:00:00Z')
        here = {'full_name': 'acme/widgets'}
        gh.open_pr(7).update(
            head={'sha': 'c' * 40, 'ref': 'done/reused', 'repo': here}, base={'ref': 'main', 'repo': here}
        )
        self.merged_pr(gh, 8, 'done/release', '2026-11-01T00:00:00Z', base='release')  # never reached main
        self.merged_pr(gh, 9, 'done/fork', '2026-11-01T00:00:00Z', repo='someone/widgets')  # a fork's own branch
        fork = {'full_name': 'someone/widgets'}
        gh.open_pr(10).update(
            head={'sha': 'd' * 40, 'ref': 'done/old', 'repo': fork}, base={'ref': 'main', 'repo': here}
        )
        for pr in gh.prs:
            pr.setdefault('created_at', NOW)
            pr.update(additions=1, deletions=0)
        # a single-branch clone: fetch narrowed to main and no tracking refs for the other branches; the reading
        # still sees the remote's heads
        sh('git', '-C', str(self.root), 'config', 'remote.origin.fetch', '+refs/heads/main:refs/remotes/origin/main')
        for ref in sh(
            'git', '-C', str(self.root), 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin/done'
        ).split():
            sh('git', '-C', str(self.root), 'update-ref', '-d', ref)
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(
            r['merged_branches_not_pruned'],
            ['done/bad', 'done/empty', 'done/masked', 'done/old', 'done/squash', 'done/twice'],
        )
        self.assertIn('merged_branches_not_pruned', r['failing'])
        for ref in ('done/old', 'done/squash', 'done/bad', 'done/empty', 'done/twice', 'done/masked'):
            sh('git', '-C', str(self.root), 'push', '-q', 'origin', ':' + ref)
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['merged_branches_not_pruned'], [])
        self.assertNotIn('merged_branches_not_pruned', r['failing'])

    def test_every_closed_pr_row_must_carry_the_facts_the_merged_reading_needs(self):
        import json

        from sfk.common import FactoryError
        from sfk.github import GitHub

        here = {'full_name': 'acme/widgets'}

        def row(**change):
            r = {
                'number': 1,
                'merged_at': '2026-11-01T00:00:00Z',
                'head': {'ref': 'done/x', 'repo': dict(here)},
                'base': {'ref': 'main', 'repo': dict(here)},
            }
            for path, value in change.items():
                *parents, key = path.split('__')
                at = r
                for k in parents:
                    at = at[k]
                if value is KeyError:
                    del at[key]
                else:
                    at[key] = value
            return r

        bad = [
            row(number=KeyError),
            row(number='1'),
            row(number=True),
            row(merged_at=KeyError),
            row(head=None),
            row(head__ref=KeyError),
            row(head__ref=''),
            row(head__ref='  '),
            row(head__repo=KeyError),
            row(head__repo='acme/widgets'),
            row(head__repo={}),
            row(head__repo__full_name=''),
            row(base=KeyError),
            row(base__ref=KeyError),
            row(base__ref=7),
            row(base__repo=None),
            row(base__repo__full_name=KeyError),
        ]
        g = GitHub.__new__(GitHub)
        ok = mock.Mock(returncode=0, stdout='', stderr='')
        with mock.patch('sfk.github.run', return_value=ok), mock.patch.object(GitHub, 'env', return_value={}):
            with mock.patch.object(GitHub, 'r', side_effect=lambda tail: tail):
                for r in bad:
                    with self.subTest(row=r):
                        ok.stdout = json.dumps([row(), r])
                        with self.assertRaisesRegex(FactoryError, 'closed pull requests could not be read'):
                            g.merged_prs()
                good = [
                    row(),
                    row(number=2, merged_at=None),
                    row(number=3, merged_at=''),
                    row(number=4, head__repo=None),
                ]
                ok.stdout = json.dumps(good)
                self.assertEqual([p['number'] for p in g.merged_prs()], [1, 3, 4])  # 2 closed without a merge
                self.assertIsNone(health.own_branch(g.merged_prs()[-1]))  # a deleted fork's branch is not ours

    def test_unreadable_decisions_or_merged_prs_are_an_error(self):
        gh = FakeGitHub()
        with mock.patch.object(gh, 'issues', return_value=[{'number': 'x', 'body': 'Default: a'}]):
            with self.assertRaisesRegex(health.FactoryError, 'decision issue could not be read'):
                health.readings(self.root, 'main', gh)
        with mock.patch.object(gh, 'merged_prs', return_value=None):
            with self.assertRaisesRegex(health.FactoryError, 'merged pull requests could not be read'):
                health.readings(self.root, 'main', gh)
        from sfk.common import FactoryError
        from sfk.github import GitHub

        g = GitHub.__new__(GitHub)
        with mock.patch.object(GitHub, 'api', return_value=None), mock.patch.object(GitHub, 'r', return_value='x'):
            for call in (lambda: g.issues('decision'), g.merged_prs):
                with self.assertRaisesRegex(FactoryError, 'could not be read'):
                    call()
        for rows in ([None], [{}], [{'message': 'unreadable'}]):
            with mock.patch.object(GitHub, 'api', return_value=rows), mock.patch.object(GitHub, 'r', return_value='x'):
                with self.assertRaisesRegex(FactoryError, 'closed pull requests could not be read'):
                    g.merged_prs()

    def test_only_a_github_pr_api_url_marks_an_issue_row_as_a_pr(self):
        from sfk.common import FactoryError
        from sfk.github import GitHub

        g = GitHub.__new__(GitHub)
        raw = '[{"number": 7, "created_at": "%s", "body": "No fallback", "pull_request": MARKER}]' % NOW
        ok = mock.Mock(returncode=0, stdout=raw, stderr='')
        bad = [
            'null',
            '{}',
            '{"unexpected": true}',
            '{"url": ""}',
            '{"url": "   "}',
            '{"url": 12}',
            '{"url": "u"}',
            '{"url": "https://api.github.com/repos/acme/widgets/issues/7"}',
            '{"url": "http://api.github.com/repos/acme/widgets/pulls/7"}',
            '{"url": "https://api.github.com/repos/acme/widgets/pulls/"}',
            '{"url": "https://api.github.com/repos/acme/widgets/pulls/7/files"}',
            '{"url": "https://api.github.com/repos/acme/widgets/pulls/7\\n"}',
            '{"url": " https://api.github.com/repos/acme/widgets/pulls/7"}',
            '{"url": "https://api.github.com/repos/acme/wid gets/pulls/7"}',
            '{"url": "https://api.github.com#/repos/acme/widgets/pulls/7"}',
            '{"url": "https://api.github.com/repos/acme/widgets?ignored=/pulls/7"}',
            '{"url": "https://api.github.com/repos/acme?x/widgets/pulls/7"}',
            '"https://api.github.com/repos/acme/widgets/pulls/7"',
        ]
        with mock.patch('sfk.github.run', return_value=ok), mock.patch.object(GitHub, 'env', return_value={}):
            with mock.patch.object(GitHub, 'r', side_effect=lambda tail: tail):
                for marker in bad:
                    with self.subTest(marker=marker):
                        ok.stdout = raw.replace('MARKER', marker)
                        with self.assertRaisesRegex(FactoryError, 'malformed pull_request'):
                            g.issues('decision')
                ok.stdout = raw.replace('MARKER', '{"url": "https://api.github.com/repos/acme/widgets/pulls/7"}')
                self.assertEqual(g.issues('decision'), [])
                ok.stdout = raw.replace(', "pull_request": MARKER', '')
                self.assertEqual([i['number'] for i in g.issues('decision')], [7])

    def test_a_draft_with_a_malformed_update_time_counts_as_stale(self):
        gh = FakeGitHub()
        gh.open_pr(1, draft=True).update(title='t', base={'ref': 'main'}, updated_at='soon', created_at=NOW)
        gh.prs[0].update(additions=1, deletions=0)
        self.assertEqual(health.readings(self.root, 'main', gh)['stale_drafts'], [101])

    def test_unreadable_or_malformed_github_answers_fail_not_pass(self):
        gh = FakeGitHub()
        gh.open_pr(1).update(
            title='t', base={'ref': 'main'}, updated_at=NOW, created_at='yesterday', additions='', deletions=5
        )
        gh.open_pr(2).update(
            title='t', base={'ref': 'main'}, updated_at=NOW, created_at=NOW, additions=-500, deletions=600
        )
        r = health.readings(self.root, 'main', gh)
        self.assertEqual(r['open_prs_over_2_days'], [101])
        self.assertEqual(r['prs_over_400_lines'], [101, 102])
        with mock.patch.object(gh, 'pr', return_value=None):
            self.assertEqual(health.readings(self.root, 'main', gh)['prs_over_400_lines'], [101, 102])
        with mock.patch.object(gh, 'pr', side_effect=health.FactoryError('HTTP 503')):
            r = health.readings(self.root, 'main', gh)
            self.assertEqual(r['prs_over_400_lines'], [101, 102])
            self.assertIn('prs_over_400_lines', r['failing'])
        from sfk.github import GitHub

        with mock.patch.object(gh, 'pr', side_effect=lambda n: GitHub.__new__(GitHub).api('pulls/%d' % n)):
            bad = mock.Mock(returncode=0, stdout='{"additions":', stderr='')
            with mock.patch('sfk.github.run', return_value=bad), mock.patch.object(GitHub, 'env', return_value={}):
                self.assertEqual(health.readings(self.root, 'main', gh)['prs_over_400_lines'], [101, 102])
        with mock.patch.object(gh, 'open_prs', return_value=None):
            with self.assertRaisesRegex(health.FactoryError, 'open pull requests could not be read'):
                health.readings(self.root, 'main', gh)

    def test_a_cut_json_answer_or_a_pr_without_a_number_is_an_error_not_a_crash(self):
        from sfk.github import GitHub

        cut = mock.Mock(returncode=0, stdout='[{"number":', stderr='')
        with mock.patch('sfk.github.run', return_value=cut), mock.patch.object(GitHub, 'env', return_value={}):
            for call in (lambda g: g.api('issues'), lambda g: g.api('pulls', paginate=True)):
                with self.assertRaisesRegex(health.FactoryError, 'malformed JSON'):
                    call(GitHub.__new__(GitHub))
        gh = FakeGitHub()
        for row in ({'created_at': NOW, 'base': {'ref': 'main'}}, {'number': True, 'base': {'ref': 'main'}}):
            with mock.patch.object(gh, 'open_prs', return_value=[row]):
                with self.subTest(row=row), self.assertRaisesRegex(health.FactoryError, 'could not be read'):
                    health.readings(self.root, 'main', gh)

    def test_an_empty_answer_for_open_prs_is_an_error_not_zero(self):
        from sfk.common import FactoryError
        from sfk.github import GitHub

        g = GitHub.__new__(GitHub)
        with mock.patch.object(GitHub, 'api', return_value=None), mock.patch.object(GitHub, 'r', return_value='x'):
            self.assertEqual(g.open_prs(), [])
            with self.assertRaisesRegex(FactoryError, 'could not be read'):
                g.open_prs(strict=True)
            with mock.patch.object(GitHub, 'api', return_value=[]):
                self.assertEqual(g.open_prs(strict=True), [])

    def test_without_github_health_fails_not_passes(self):
        r = health.readings(self.root, 'main', None)
        self.assertFalse(r['ok'])
        self.assertIn('never_merge_prs', r['failing'])
        self.assertIn('custody_refs_without_pr', r['failing'])
