"""The owner's typed "no, nothing here reaches a cloud" is recorded for one version of the files that look like a
deploy. Set-up asks the origin (and fetches) before it reads them; doctor and the runner only read what was fetched.
Both must read the same files, or the record stops counting the moment set-up ends: the default reviewer is then
blocked for good and a second set-up stores the same mismatched version. The origin's default branch here is not
`main`, and the clone has no `refs/remotes/origin/HEAD` (a clone made by `git remote add` and `git fetch`)."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import deploysigns, signscan

from sfk import agents, answers, approvals, setupstops

IDENT = ['-c', 'user.email=a@b', '-c', 'user.name=n']


def sh(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class WithAnOrigin(unittest.TestCase):
    """A copy made as a person adds a remote, of an origin whose default branch is not `main`."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        origin = self.tmp / 'origin.git'
        sh('git', 'init', '-q', '--bare', '-b', 'develop', str(origin))
        seed = self.tmp / 'seed'
        sh('git', 'init', '-q', '-b', 'develop', str(seed))
        (seed / 'Dockerfile').write_text('FROM base\nRUN deploy\n')
        sh('git', 'add', '-A', cwd=seed)
        sh('git', *IDENT, 'commit', '-qm', 'one', cwd=seed)
        sh('git', 'remote', 'add', 'origin', str(origin), cwd=seed)
        sh('git', 'push', '-q', 'origin', 'develop', cwd=seed)
        sh('git', 'checkout', '-q', '-b', 'feature', cwd=seed)  # a second branch: the first is not the only one
        (seed / 'b.txt').write_text('b\n')
        sh('git', 'add', '-A', cwd=seed)
        sh('git', *IDENT, 'commit', '-qm', 'two', cwd=seed)
        sh('git', 'push', '-q', 'origin', 'feature', cwd=seed)
        self.root = self.tmp / 'work'  # made as a person adds a remote: no `origin/HEAD` is written
        sh('git', 'init', '-q', '-b', 'develop', str(self.root))
        sh('git', 'remote', 'add', 'origin', str(origin), cwd=self.root)
        sh('git', 'fetch', '-q', 'origin', cwd=self.root)
        sh('git', 'checkout', '-q', '-b', 'develop', 'origin/develop', cwd=self.root)
        self.cfg = {
            'main': 'develop',
            'approval_store': str(self.tmp / 'records'),
            'owners': ['olive'],
            'destructive_reach': 'no',
        }
        approvals.make_key(self.tmp / 'records')
        self.addCleanup(self.forget)
        self.forget()

    def forget(self):
        signscan.TREES.clear()
        signscan.CACHE.clear()


class TheRecordHoldsWhereSetUpEnds(WithAnOrigin):
    def test_the_fingerprint_is_the_same_where_the_origin_is_asked_and_where_it_is_not(self):
        with signscan.fetching():
            asked = deploysigns.digest(self.root, self.cfg)
        self.forget()
        signscan.keep_branch(self.root)  # what recording a typed answer does
        self.forget()
        self.assertEqual(deploysigns.digest(self.root, self.cfg), asked)

    def test_an_origin_head_that_points_at_another_branch_is_put_right_when_the_answer_is_recorded(self):
        signscan_branch = 'refs/remotes/origin/feature'
        sh('git', 'symbolic-ref', 'refs/remotes/origin/HEAD', signscan_branch, cwd=self.root)  # the pointer was stale
        with mock.patch('sfk.common.owner_asks', lambda *a, **k: None):
            answers.record_reach_no(self.cfg, self.root)
        self.assertEqual(
            sh('git', 'symbolic-ref', 'refs/remotes/origin/HEAD', cwd=self.root), 'refs/remotes/origin/develop'
        )
        self.forget()
        self.assertFalse(agents.reaches(self.cfg, self.root))

    def test_the_record_made_while_set_up_asks_the_origin_stands_for_doctor_and_the_runner(self):
        with mock.patch('sfk.common.owner_asks', lambda *a, **k: None):
            answers.record_reach_no(self.cfg, self.root)
        self.forget()
        self.assertFalse(agents.reaches(self.cfg, self.root))  # read as doctor reads it: nothing is fetched


class TheRecordOverAScanThatWasCut(unittest.TestCase):
    """A typed no over a scan cut by its budget stands as the owner's own check, marked partly read; a no given over a
    whole read does not stand over a cut one, and a read that failed (not cut) never stands."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        flows = self.root / '.github' / 'workflows'
        flows.mkdir(parents=True)
        (flows / 'deploy.yml').write_text('run: ./deploy.sh\n')
        for i in range(5):  # code the byte budget will not reach (a workflow is read whatever the budget)
            (self.root / ('c%d.sh' % i)).write_text('echo deploy\n# ' + 'y' * 200)
        self.cfg = {'approval_store': str(self.root / 'records'), 'owners': ['olive'], 'destructive_reach': 'no'}
        approvals.make_key(self.root / 'records')
        self.addCleanup(signscan.TREES.clear)

    def forget(self):
        signscan.TREES.clear()
        signscan.CACHE.clear()

    def record(self, cut):
        from freshstart import deploysigns

        self.forget()
        with mock.patch('sfk.common.owner_asks', lambda *a, **k: None):
            with mock.patch.object(deploysigns, 'BYTES', 1 if cut else 64000000):
                answers.record_reach_no(self.cfg, self.root)

    def stands(self, cut):
        from freshstart import deploysigns

        self.forget()
        with mock.patch.object(deploysigns, 'BYTES', 1 if cut else 64000000):
            return setupstops.stands(self.cfg, self.root, answers.REACH_ITEM)

    def test_a_no_typed_over_a_cut_scan_stands_over_it_as_partly_read(self):
        from freshstart import deploysigns

        self.record(cut=True)
        self.assertTrue(self.stands(cut=True)[0])
        self.forget()
        with mock.patch.object(deploysigns, 'BYTES', 1):
            self.assertFalse(agents.reaches(self.cfg, self.root))

    def test_a_no_typed_over_a_whole_read_does_not_stand_over_a_cut_one(self):
        self.record(cut=False)
        self.assertTrue(self.stands(cut=False)[0])
        self.assertFalse(self.stands(cut=True)[0])  # a part not read is no ground for an answer about the whole

    def test_a_file_that_changes_voids_the_partly_read_no(self):
        self.record(cut=True)
        (self.root / '.github' / 'workflows' / 'deploy.yml').write_text('run: ./deploy.sh --prod\n')
        ok, changed = self.stands(cut=True)
        self.assertFalse(ok)
        self.assertEqual(changed, ['.github/workflows/deploy.yml'])

    def test_a_failed_read_never_stands(self):
        from freshstart import deploysigns

        self.record(cut=True)
        self.forget()
        with mock.patch.object(deploysigns, 'signs', return_value=['not read: the search of the files failed']):
            self.assertFalse(setupstops.stands(self.cfg, self.root, answers.REACH_ITEM)[0])

    def test_doctor_and_the_page_say_partly_read_for_it(self):
        from freshstart import deploysigns
        from freshstart import repo as repo_words

        self.record(cut=True)
        self.forget()
        with mock.patch.object(deploysigns, 'BYTES', 1):
            said = repo_words.partly_read(self.cfg, self.root)
        self.assertTrue([x for x in said if 'reaches a cloud or a server stands as your own check' in x], said)


class TheCutReadThatMovesWithTheBudget(WithAnOrigin):
    """Over a scan cut by its budget, what a file's absence or presence in the part read means is told by what git says
    moved since the commit that scan read: a file the budget now reaches is no change, a file added after is."""

    def setUp(self):
        super().setUp()
        for i in range(4):  # code the byte budget reaches in turn: one after another as the first ones go
            (self.root / ('c%d.sh' % i)).write_text('echo deploy\n# ' + 'y' * 200)
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', *IDENT, 'commit', '-qm', 'scripts', cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'develop', cwd=self.root)
        with mock.patch('sfk.common.owner_asks', lambda *a, **k: None), mock.patch.object(deploysigns, 'BYTES', 400):
            answers.record_reach_no(self.cfg, self.root)

    def stands(self):
        self.forget()
        sh('git', 'fetch', '-q', 'origin', cwd=self.root)
        with mock.patch.object(deploysigns, 'BYTES', 400):
            return setupstops.stands(self.cfg, self.root, answers.REACH_ITEM)

    def push(self, what):
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', *IDENT, 'commit', '-qm', what, cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'develop', cwd=self.root)

    def test_the_record_made_over_the_cut_read_stands_where_nothing_moved(self):
        self.assertTrue(self.stands()[0])

    def test_a_file_the_budget_now_reaches_because_another_went_is_no_change(self):
        first = sorted(p for p in deploysigns.members(self.root, self.cfg) if p.startswith('c'))
        (self.root / 'c0.sh').unlink()  # the budget is freed: the next, which was never read, is read now
        self.push('remove one')
        self.assertTrue(self.stands()[0], first)

    def test_a_change_to_a_candidate_the_budget_never_reached_is_seen_and_named_and_reverting_it_stands(self):
        read = set(deploysigns.members(self.root, self.cfg))
        unread = sorted(p for p in ('c0.sh', 'c1.sh', 'c2.sh', 'c3.sh') if p not in self.read_now())
        self.assertTrue(unread, 'the budget reaches every candidate: this project is not large enough')
        far = unread[-1]
        before = (self.root / far).read_text()
        (self.root / far).write_text(before + '\naws s3 sync . s3://bucket\n')  # an agent adds a call to it
        self.push('an unread script now calls aws')
        ok, changed = self.stands()
        self.assertFalse(ok)
        self.assertIn(far, changed)
        (self.root / far).write_text(before)
        self.push('reverted')
        self.assertTrue(self.stands()[0], read)
        (self.root / 'c3.txt').write_text('hello\n')  # a moved file that shows no sign changes nothing
        self.push('a note')
        self.assertTrue(self.stands()[0])

    def read_now(self):
        self.forget()
        with mock.patch.object(deploysigns, 'BYTES', 400):
            return deploysigns.members(self.root, self.cfg)

    def test_a_deploy_script_added_after_the_check_voids_it(self):
        (self.root / 'ship.sh').write_text('#!/bin/sh\nkubectl apply -f x.yaml\n')
        self.push('a new script')
        ok, changed = self.stands()
        self.assertFalse(ok)
        self.assertIn('ship.sh', changed)


class WhatTheRecordStandsFor(unittest.TestCase):
    """The typed answer is about the files that can run or deploy something. A file added or changed voids it (and
    doctor names it); a file removed, the kit's own plan files and notes never do."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        flows = self.root / '.github' / 'workflows'
        flows.mkdir(parents=True)
        (flows / 'deploy.yml').write_text('run: ./deploy.sh\n')
        (flows / 'nightly.yml').write_text(
            'on: schedule\njobs:\n  go:\n    steps:\n      - run: ./deploy.sh --nightly\n'
        )
        self.cfg = {'approval_store': str(self.root / 'records'), 'owners': ['olive'], 'destructive_reach': 'no'}
        approvals.make_key(self.root / 'records')
        with mock.patch('sfk.common.owner_asks', lambda *a, **k: None):
            answers.record_reach_no(self.cfg, self.root)
        self.addCleanup(signscan.TREES.clear)
        self.forget()

    def forget(self):
        signscan.TREES.clear()
        signscan.CACHE.clear()

    def stands(self):
        self.forget()
        return setupstops.stands(self.cfg, self.root, answers.REACH_ITEM)

    def test_the_answer_stands_for_the_files_it_was_given_for(self):
        self.assertEqual(self.stands(), (True, []))

    def test_a_workflow_that_is_removed_never_voids_it(self):  # the administrator removes a timer, as cut-over asks
        (self.root / '.github' / 'workflows' / 'nightly.yml').unlink()
        self.assertEqual(self.stands(), (True, []))
        self.assertFalse(agents.reaches(self.cfg, self.root))

    def test_a_plan_that_lands_and_notes_never_void_it(self):
        plan = self.root / 'docs' / 'plan' / 'functional'
        plan.mkdir(parents=True)
        (plan / 'x.ids.json').write_text('{"units": [{"id": "R-1", "text": "Deployment and Release rows"}]}')
        (self.root / 'docs' / 'program').mkdir(parents=True)
        (self.root / 'docs' / 'program' / 'PRD.md').write_text('We deploy with ./deploy.sh on release.\n')
        (self.root / 'NOTES.md').write_text('terraform apply\n')
        self.assertEqual(self.stands(), (True, []))

    def test_a_workflow_that_is_added_or_changed_voids_it_and_is_named(self):
        flow = self.root / '.github' / 'workflows' / 'deploy.yml'
        flow.write_text('run: ./deploy.sh --prod\n')
        self.assertEqual(self.stands(), (False, ['.github/workflows/deploy.yml']))
        self.assertTrue(agents.reaches(self.cfg, self.root))
        (self.root / 'ship.sh').write_text('#!/bin/sh\nkubectl apply -f x.yaml\n')
        self.assertEqual(self.stands()[1], ['.github/workflows/deploy.yml', 'ship.sh'])

    def test_the_stop_names_the_file_that_voided_the_answer(self):
        from chatstart import arrangement

        (self.root / 'ship.sh').write_text('#!/bin/sh\nkubectl apply -f x.yaml\n')
        self.forget()
        self.assertIn('ship.sh was added or changed', arrangement.voided(self.cfg, self.root))

    def test_skills_that_are_notes_never_void_it_and_a_script_in_their_folder_does(self):
        from onboarding import install

        name, text = next(iter(install.kit_skills().items()))
        skill = self.root / '.claude' / 'skills' / name / 'SKILL.md'
        skill.parent.mkdir(parents=True)
        skill.write_text(
            install.stamped(text, 'widgets') + '\nrun: ./deploy.sh --prod\n'
        )  # words, even edited: no sign
        self.assertEqual(self.stands(), (True, []))
        (skill.parent / 'run.sh').write_text('#!/bin/sh\n./deploy.sh --prod\n')  # a script is read wherever it sits
        self.assertEqual(self.stands()[1], ['.claude/skills/%s/run.sh' % name])

    def test_the_stop_leads_with_the_file_that_was_added(self):
        from chatstart import arrangement

        (self.root / 'deploy2.sh').write_text('#!/bin/sh\nkubectl apply -f x.yaml\n')
        self.forget()
        self.assertTrue(arrangement.voided(self.cfg, self.root).startswith('deploy2.sh was added or changed'))

    def test_a_file_edited_in_the_store_is_not_believed(self):
        store, _ = approvals.open_store(self.cfg, self.root)
        kept = next(Path(store.dir).glob('.members-*.json'))
        kept.write_text('{}')  # a list made smaller by hand: it no longer hashes to the version of the record
        (self.root / '.github' / 'workflows' / 'deploy.yml').write_text('run: ./deploy.sh --prod\n')
        self.assertFalse(self.stands()[0])


if __name__ == '__main__':
    unittest.main()
