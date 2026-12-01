"""Every whole checkout of the project the machine makes asks the disk first and refuses with the one sentence of
`copyroom.TOO_BIG`: nothing is checked out after a note. The plan check's checkout is partial (`test_attacks_small`)."""

import unittest
from collections import namedtuple
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from infra import run as infra_run
from management import copyroom
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import common, gates, learn, mergejob, release, sandbox, servers
from sfk.common import FactoryError

Little = namedtuple('Little', 'total used free')


class TheDiskIsAskedFirst(unittest.TestCase):
    def setUp(self):
        self.p = Project(files={'big.bin': 'x' * 100000})
        self.sha = self.p.main_commit('code', {'more.txt': 'y'})
        self.made = []
        real = common.git

        def spy(root, *args, **kw):
            if args[:2] == ('worktree', 'add'):
                self.made.append(args)
            return real(root, *args, **kw)

        for module in (release, servers, infra_run):
            patch = mock.patch.object(module, 'git', spy)
            patch.start()
            self.addCleanup(patch.stop)
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10**5))
        short.start()
        self.addCleanup(short.stop)

    def refused(self, call):
        with self.assertRaises(FactoryError) as why:
            call()
        self.assertIn('This copy needs about', str(why.exception))
        self.assertIn('nothing was made', str(why.exception))
        self.assertEqual(self.made, [], 'a checkout was begun after the disk said it was short')

    def test_a_step_of_the_release(self):
        self.refused(lambda: release.run_at(self.p.root, self.p.cfg(), self.sha, 'true', {}))

    def test_the_infrastructure_plan(self):
        def call():
            with infra_run.checkout(self.p.root, self.sha):
                pass

        self.refused(call)

    def test_the_servers_of_a_change(self):
        texts = {'.factory/packs/servers/db.json': '{}'}
        with (
            mock.patch.object(servers, 'files', lambda root, cfg: texts),
            mock.patch.object(servers, 'parse', lambda t: ({'db': {}}, [])),
            mock.patch.object(servers, 'order', lambda found, names: ['db']),
            mock.patch.object(servers, 'check_servers', lambda t: []),
        ):
            self.refused(lambda: servers.up(self.p.root, self.p.cfg(), self.sha, ['db']).__enter__())

    def test_the_box_of_a_container_asks_for_the_files_and_the_history_before_the_clone(self):
        clones = []
        real = sandbox.git

        def spy(root, *args, **kw):
            clones.append(args[:1])
            return real(root, *args, **kw)

        with mock.patch.object(sandbox, 'git', spy):
            with self.assertRaises(FactoryError) as why:
                sandbox.make_box(self.p.root, self.p.root, 'factory-x', {})
        self.assertIn('nothing was made', str(why.exception))
        self.assertNotIn(('clone',), clones)
        self.assertFalse((self.p.root / '.factory' / 'boxes' / 'factory-x').exists())

    def test_the_box_counts_the_history_as_well_as_the_files(self):
        files_only = copyroom.tracked_size(self.p.root, 'HEAD', 4096)
        self.assertGreater(copyroom.clone_size(self.p.root, 'HEAD', 4096), files_only)

    def test_removal_without_the_ask_the_box_is_cloned(self):
        clones = []
        real = sandbox.git
        with (
            mock.patch.object(sandbox, 'room_for', lambda *a, **k: None),
            mock.patch.object(sandbox, 'git', lambda root, *a, **k: clones.append(a[:1]) or real(root, *a, **k)),
        ):
            try:
                sandbox.make_box(self.p.root, self.p.root, 'factory-y', {'user': str(__import__('os').getuid())})
            except Exception:  # noqa: BLE001  (what the box needs after the clone is not this test's)
                pass
        self.assertIn(('clone',), clones)

    def lessons(self):
        return learn.open_file(self.p.root, self.p.cfg(), self.p.gh, '.factory/lessons.md', 'a text\n', 'a note')

    def test_the_lessons_change(self):
        with mock.patch.object(learn, 'git', lambda root, *a, **k: self.made.append(a) or common.git(root, *a, **k)):
            self.refused(self.lessons)

    def test_removal_without_the_ask_the_lessons_change_is_begun(self):
        real = common.git
        with (
            mock.patch.object(learn, 'room_for', lambda *a, **k: None),
            mock.patch.object(learn, 'git', lambda root, *a, **k: self.made.append(a) or real(root, *a, **k)),
        ):
            try:
                self.lessons()
            except Exception:  # noqa: BLE001  (what the change does after the checkout is not this test's)
                pass
        self.assertTrue([m for m in self.made if m[:2] == ('worktree', 'add')])

    def test_removal_without_the_ask_the_checkout_is_begun(self):
        with mock.patch.object(common, 'room_for', lambda *a, **k: None):
            try:
                release.run_at(self.p.root, self.p.cfg(), self.sha, 'true', {})
            except FactoryError:
                pass
        self.assertTrue(self.made)  # what the ask prevents


class AShortDiskIsNobodysChangesFault(unittest.TestCase):
    """The grade of a change with no room is not run: pending, no red status, no comment on the pull request, one line
    for the owner on the page, and the change is graded by itself when room returns."""

    def setUp(self):
        self.p = Project(files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.sha = self.pr['head']['sha']

    def short(self, free):
        return mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, free))

    def test_no_room_is_pending_with_no_failure_and_no_comment_and_it_grades_when_room_returns(self):
        with self.short(10**4):
            lines, _ = self.p.run()
            again, _ = self.p.run()  # the next pass says the same: nothing is parked as failed on this head
        state = self.p.gh.status_of(self.sha, mergejob.GRADER)
        self.assertEqual(state['state'], 'pending')
        self.assertTrue(
            state['description'].startswith('not run: the checks machine has too little disk: it needs about ')
        )
        self.assertIn('not run', lines[0])
        self.assertIn('not run', again[0])
        self.assertEqual(self.p.gh.comments_.get(self.pr['number'], []), [])
        self.assertFalse([s for rows in self.p.gh.statuses_.values() for s in rows if s['state'] == 'failure'])
        later, _ = self.p.run()  # room is back
        self.assertIn('merged: Task: T1', later[0])

    def test_no_room_at_the_read_back_before_the_merge_is_the_same_pending_state(self):
        real, calls = mergejob.composed, []

        def composed(root, main_sha, head):
            calls.append(1)
            if len(calls) >= 2:  # the grade made its own tree; the read-back before the merge finds the disk full
                raise mergejob.gateprofile.NotRun(copyroom.SHORT % (9, 1, 8))
            return real(root, main_sha, head)

        with mock.patch.object(mergejob, 'composed', composed):
            lines, _ = self.p.run()
        state = self.p.gh.status_of(self.sha, mergejob.GRADER)
        self.assertIn('not run', lines[0])
        self.assertNotIn('merged', lines[0])
        self.assertEqual(state['state'], 'pending')
        self.assertIn('too little disk', state['description'])

    def test_the_page_says_it_for_the_owner_in_one_line(self):
        from reporting import pagenotes

        with self.short(10**4):
            self.p.run()
        said = pagenotes.stuck_notes(self.p.gh, self.p.cfg())
        self.assertEqual(len(said), 1)
        self.assertIn('too little disk', said[0])
        self.assertRegex(said[0], r'Free \d+ MB')
        self.assertIn('need', state_text := self.p.gh.status_of(self.sha, mergejob.GRADER)['description'])
        self.assertRegex(state_text, r'it needs about \d+ MB and \d+ MB are free: free at least \d+ MB')

    def test_removal_as_a_refusal_it_would_be_red_on_the_change_and_stay_so(self):
        def refuse(root, where, copies, what, ref):
            raise mergejob.Refusal('This copy needs about 9 MB')

        with self.short(10**4), mock.patch.object(mergejob, 'room_to_grade', refuse):
            self.p.run()
        self.assertEqual(self.p.gh.status_of(self.sha, mergejob.GRADER)['state'], 'failure')

    def test_the_judges_tars_ask_the_disk_and_a_tar_that_failed_is_not_run(self):
        work = self.p.root
        with self.short(10**4), self.assertRaises(mergejob.gateprofile.NotRun) as why:
            mergejob.judge_tars(work, self.sha, True)
        self.assertIn('too little disk', str(why.exception))
        failed = type('R', (), {'returncode': 128, 'stderr': 'fatal: no space left\n', 'stdout': ''})
        with (
            mock.patch.object(mergejob, 'run', lambda *a, **k: failed),
            self.assertRaises(mergejob.gateprofile.NotRun) as why,
        ):
            mergejob.judge_tars(work, self.sha, False)
        self.assertIn('could not be made: fatal: no space left', str(why.exception))


class SetUpAsksTheDiskBeforeTheQuestions(unittest.TestCase):
    def setUp(self):
        self.p = Project(files={'big.bin': 'x' * 100000})

    def free(self, mb):
        return mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, mb * 2**20))

    def test_when_the_disk_is_short_it_is_said_at_once_with_how_much_to_free_and_the_other_way(self):
        with self.free(0):
            said = ' '.join(copyroom.first_lines(self.p.root))
        self.assertIn('This project holds', said)
        self.assertRegex(said, r'holds \d+ tracked files')  # says what it counted: the tracked files of the commit
        self.assertIn('copies them twice and needs about', said)
        self.assertIn('Free about', said)
        self.assertIn('accept that the tests are not shown to catch a fault', said)

    def test_when_the_disk_holds_twice_the_project_nothing_is_said(self):
        with self.free(10**6):
            self.assertEqual(copyroom.first_lines(self.p.root), [])

    def test_a_proof_with_no_room_is_a_gate_not_proven_that_the_owner_may_accept_not_a_failure(self):
        cfg = dict(self.p.cfg(), test_cmd='true')
        said = []
        with self.free(0):
            got = gates.prove_gate(self.p.root, cfg, said.append)
        self.assertTrue(got and all(isinstance(x, gates.Unproven) for x in got), got)
        self.assertTrue(all(x.gate for x in got))
        self.assertTrue(any('nothing was made' in x for x in said), said)  # the one sentence of the refusal, said

    def test_removal_if_the_refusal_were_a_plain_failure_the_owner_could_not_accept_it(self):
        cfg = dict(self.p.cfg(), test_cmd='true')
        with self.free(0), mock.patch.object(gates, 'not_made', lambda gate, why: why):
            got = gates.prove_gate(self.p.root, cfg, lambda *_: None)
        self.assertFalse(any(isinstance(x, gates.Unproven) for x in got))


if __name__ == '__main__':
    unittest.main()
