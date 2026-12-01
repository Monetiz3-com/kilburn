"""The full run. With `accept_scope: affected` a grade runs what a change reaches; everything runs on main's tip
on a schedule and before a release, and a failure names the change most likely to have broken it. Through the real
machine functions on a project with landed tasks."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from inbox import pagelines
from reporting import pagenotes

from repo_helpers import Project, manifest
from sfk import common, fullrun, gateprofile, marks, mergejob, page, release


def project(**rules):
    """A project whose main holds two landed tasks (A under a/, B under b/); each accept looks for its own file."""
    p = Project(dict({'accept_scope': 'affected', 'page_issue': 7, 'full_run_hours': 24}, **rules), files={})
    p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
    for tid, folder in (('A', 'a'), ('B', 'b')):
        p.main_commit('plan %s' % tid, manifest(tid, [folder + '/**'], 'test -f %s/ok.txt' % folder))
        p.main_commit('land %s\n\nTask: %s' % (tid, tid), {folder + '/ok.txt': 'ok\n'})
    return p


def land(p, msg, tid, files):
    """A task planned in one commit and landed in the next, as the factory does."""
    p.main_commit('plan %s' % tid, manifest(tid, [tid.lower() + '/**'], 'true'))
    p.main_commit('%s\n\nTask: %s' % (msg, tid), files)


def reads(importers=()):
    """The reader's answer for any change: the files plus `importers`, sure."""
    return mock.patch.object(
        gateprofile,
        'affected_files',
        lambda cfg, root, changed, ref=None: (set(changed) | set(importers), True),
        create=True,
    )


class FullRun(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def sha(self, p):
        return common.git(p.root, 'rev-parse', 'origin/main').stdout.strip()

    def long_ago(self, p, cfg, sha):
        state = {'passed_sha': sha, 'passed_at': '2020-01-01T00:00:00Z'}
        marks.write(p.gh, cfg, p.root, fullrun.MARK, state, 'n', common.makers(cfg))

    def keep(self, p):
        p.gh.protected = False
        w = mergejob.Writer(p.gh, False, lambda *_: None)
        common.git(p.root, 'fetch', '-q', 'origin')
        cfg = dict(p.cfg(), _wrapper=mergejob.wrapper_from_env())
        return fullrun.keep(p.gh, cfg, p.root, self.sha(p), w), cfg

    def test_it_runs_when_it_has_never_run_posts_its_status_and_keeps_its_mark_and_does_not_run_twice(self):
        p = project()
        with reads():
            ran, cfg = self.keep(p)
            self.assertTrue(ran)
            self.assertEqual(p.gh.status_of(self.sha(p), 'factory/full')['state'], 'success')
            self.assertIn('passed_at', fullrun.state(p.gh, cfg, p.root))
            self.assertTrue(fullrun.passed_on(p.gh, cfg, p.root, self.sha(p)))
            self.assertFalse(self.keep(p)[0])  # the same commit, run and passed: not again
            self.long_ago(p, cfg, 'x' * 40)
            self.assertFalse(self.keep(p)[0])  # even when the hours passed: this commit passed already

    def test_it_is_due_again_when_the_hours_have_passed_and_not_before(self):
        p = project()
        with reads():
            _, cfg = self.keep(p)
            land(p, 'more', 'C', {'c/m.txt': 'm\n'})
            self.assertFalse(self.keep(p)[0])  # a new commit, but the last pass is minutes old
            marks.write(
                p.gh,
                cfg,
                p.root,
                fullrun.MARK,
                {'passed_sha': 'x' * 40, 'passed_at': '2020-01-01T00:00:00Z'},
                'n',
                common.makers(cfg),
            )
            self.assertTrue(self.keep(p)[0])

    def test_a_failure_names_the_change_that_most_likely_broke_it_and_is_the_pages_first_item(self):
        p = project()
        with reads():
            _, cfg = self.keep(p)  # a pass at the tip
            first = self.sha(p)
            land(p, 'an unrelated change', 'C', {'c/x.txt': 'x\n'})
            land(p, 'the change that breaks A', 'D', {'a/ok.txt': None, 'd/y.txt': 'y\n'})
            marks.write(
                p.gh,
                cfg,
                p.root,
                fullrun.MARK,
                {'passed_sha': first, 'passed_at': '2020-01-01T00:00:00Z'},
                'n',
                common.makers(cfg),
            )
            ran, cfg = self.keep(p)
            self.assertTrue(ran)
            st = fullrun.state(p.gh, cfg, p.root)
            self.assertEqual(st['failed']['title'], 'the change that breaks A\n\nTask: D'.split('\n')[0])
            self.assertEqual(p.gh.status_of(self.sha(p), 'factory/full')['state'], 'failure')
            note = pagenotes.full_run_notes(p.gh, cfg, p.root)[0]
            self.assertIn('the change that breaks A', note)
            data = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})[1]
            self.assertTrue(any('full run of main failed' in x for x in data['first'][:1]), data['first'])

    def test_the_full_run_runs_every_landed_command_even_when_the_last_change_reached_one_task_only(self):
        p = project()
        with reads():
            _, cfg = self.keep(p)
            first = self.sha(p)
            land(p, 'break A', 'D', {'a/ok.txt': None, 'd/y.txt': 'y\n'})
            land(p, 'an unrelated tip', 'E', {'e/z.txt': 'z\n'})
            self.long_ago(p, cfg, first)
            self.assertTrue(self.keep(p)[0])
            self.assertEqual(p.gh.status_of(self.sha(p), 'factory/full')['state'], 'failure')  # A broke earlier

    def test_the_machines_own_pass_runs_it_and_a_pass_with_scope_all_does_not(self):
        for scope, want in (('affected', 'success'), ('all', None)):
            p = project(accept_scope=scope)
            with reads():
                mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
            full = p.gh.status_of(self.sha(p), 'factory/full')
            self.assertEqual((full or {}).get('state'), want, scope)

    def test_a_green_full_run_writes_the_build_caches_back_and_an_ordinary_grade_of_main_does_not(self):
        p = project()
        rules = {'id': 'main', 'kind': 'main', 'target': 'main', 'accept': ''}
        with reads(), mock.patch.object(gateprofile, 'keep_caches') as keep:
            _, cfg = self.keep(p)
            self.assertEqual(keep.call_count, 1)  # the full run passed: its caches are the next runs' start
            keep.reset_mock()
            sha = self.sha(p)
            with mergejob.composed(p.root, sha, sha) as work:
                mergejob.grade(work, sha, rules, mergejob.tasks.manifests_at(p.root, sha), {}, cfg, [])
            self.assertEqual(keep.call_count, 0)  # an ordinary grade never writes them back

    def test_with_scope_all_there_is_no_schedule_and_the_sentence_says_every_change_runs_every_check(self):
        p = project(accept_scope='all')
        ran, cfg = self.keep(p)
        self.assertFalse(ran)
        self.assertEqual(fullrun.sentence(p.gh, cfg, p.root), 'Every change runs every check.')

    def test_the_sentence_says_which_scope_is_in_force_and_when_the_last_full_run_passed(self):
        p = project()
        with reads():
            _, cfg = self.keep(p)
        said = fullrun.sentence(p.gh, cfg, p.root)
        self.assertIn('Each change runs the checks it reaches', said)
        self.assertIn('last passed', said)
        body = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})[0]
        self.assertIn('**Checks:** ' + said, body)


class SeveralGates(unittest.TestCase):
    """With several gates a grade runs the gates a change touches, so the full run (every gate) is needed even when
    every landed command runs on every change."""

    setUp, sha, keep = FullRun.setUp, FullRun.sha, FullRun.keep

    GATES = [
        {'name': 'backend', 'paths': ['a/**'], 'cmd': 'true'},
        {'name': 'frontend', 'paths': ['b/**'], 'cmd': 'false'},
    ]

    def test_several_gates_need_the_full_run_whatever_the_scope_and_a_failing_gate_is_named(self):
        p = project(accept_scope='all', gates=self.GATES)
        ran, cfg = self.keep(p)
        self.assertTrue(ran)
        self.assertTrue(fullrun.needed(cfg))
        self.assertEqual(p.gh.status_of(self.sha(p), 'factory/full')['state'], 'failure')
        self.assertIn('gate frontend failed', fullrun.state(p.gh, cfg, p.root)['failed']['why'])

    def test_one_gate_with_scope_all_needs_no_full_run(self):
        p = project(accept_scope='all')
        self.assertFalse(fullrun.needed(dict(p.cfg())))


class ReleaseWaits(unittest.TestCase):
    def patched(self, passed):
        cfg = {'staging_cmd': 'x', 'accept_scope': 'affected'}
        return cfg, [
            mock.patch.object(release, 'ready', lambda c: True),
            mock.patch.object(release, 'staging_item', lambda *a: []),
            mock.patch.object(release, 'fetch_prod', lambda root: ''),
            mock.patch.object(release, 'production_status', lambda *a: ('', None)),
            mock.patch.object(release, 'main_versions', lambda *a, **k: ['v' * 40]),
            mock.patch.object(release, 'status_of', lambda gh, v, ctx, cfg: {'state': 'success', 'description': ''}),
            mock.patch.object(release, 'main_failing', lambda *a: False),
            mock.patch.object(release, 'rollbacks', lambda *a: 0),
            mock.patch.object(release, 'named', lambda *a: 'v'),
            mock.patch.object(fullrun, 'passed_on', lambda *a: passed),
            mock.patch.object(pagelines, 'release_note', lambda *a: ''),  # the inbox is read from a real GitHub
        ]

    def offers(self, passed):
        cfg, ps = self.patched(passed)
        for q in ps:
            q.start()
            self.addCleanup(q.stop)
        return release.offers(None, cfg, '/root')

    def test_a_verified_version_is_not_offered_until_the_full_run_passed_on_it(self):
        self.assertEqual(self.offers(False), [])
        self.assertEqual(len(self.offers(True)), 1)

    def test_promoting_a_version_without_a_full_run_is_refused(self):
        cfg, ps = self.patched(False)
        for q in ps:
            q.start()
            self.addCleanup(q.stop)
        rec = {'version': 'v' * 40, 'value': 'promote', 'item': 'release/%s' % ('v' * 12)}
        with mock.patch.object(release.approvals, 'item', lambda *a: rec['item']):
            with self.assertRaises(release.Refused) as e:
                release.promote(None, cfg, '/root', rec)
        self.assertIn('has not passed the full run', str(e.exception))


if __name__ == '__main__':
    unittest.main()
