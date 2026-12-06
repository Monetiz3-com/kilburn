"""0.9.2, Track B ("done means delivered"): what an outside audit reproduced, as tests that fail today. Each one that
fails today carries `@unittest.expectedFailure` and the id of its known issue (KI-73, KI-74, KI-75, KI-76, KI-77, and
T14 for the test support); the build removes the mark when it makes the test pass. The tests with no mark pass today
and are the controls: what the build must not break. The design is docs/program/BUILD-0.9.2-B.md."""

import ast
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan_card as plan_card
import test_queue as queued
import test_report_wave as waves
from management import handover
from reporting import report_wave
from test_page import commit, land
from test_w14_adopt import project

from fake import CFG, REQ_MIN, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import Project, commit_all, git_, write
from sfk import flow, plan, records
from sfk.common import FactoryError

CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'
OPENED = '<!-- factory-opened'


def merged_pr(base, by='a-person', number=101):
    """What GitHub gives for a pull request a person merged into `base`."""
    return {
        'number': number,
        'state': 'closed',
        'merged_at': '2026-11-22T00:00:00Z',
        'merged_by': {'login': by},
        'user': {'login': 'bot-build'},
        'head': {'sha': 'a' * 40, 'ref': 'task/1'},
        'base': {'ref': base},
        'body': 'Task: 1\n\nCloses #1\n',
        'draft': False,
    }


class MergedIntoAnotherBranch(unittest.TestCase):
    """KI-73 (T6, T7): a pull request a person merged into a branch other than the configured main does not close its
    card. The answer is GitHub's own (the base of the pull request), the same in every reader of the card."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1)
        self.gh.set_checks(self.pr['head']['sha'])

    def decided(self, base, cfg=CFG, **more):
        self.pr['base'] = {'ref': base}
        self.gh.merge(self.pr, 'a-person')
        return flow.decide(flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me, **more), cfg)

    def test_a_pull_request_merged_into_main_by_a_person_is_done(self):  # the control
        self.assertEqual(self.decided('main')['stage'], 'done')

    def test_one_merged_into_another_branch_is_not_done_in_the_person_merge_mode(self):
        d = self.decided('release')
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('merged into release, not main', d['note'])

    def test_each_merge_method_in_both_merge_modes(self):
        """Merged into main it is done, once, whichever way GitHub merged it; into release it is held with the note.
        The kit does not read the method, so this pins the fake's merge commit for each method, not a decision of the
        kit that differs by method (a control)."""
        job = dict(CFG, merge_mode='job', accounts=dict(CFG['accounts'], merger='bot-merge'))
        for mode, cfg in (('person', CFG), ('job', job)):
            for method in ('merge', 'squash', 'rebase'):
                for base, done in (('main', True), ('release', False)):
                    with self.subTest(mode=mode, method=method, base=base):
                        self.setUp()
                        self.pr['base'] = {'ref': base}
                        self.gh.merge(self.pr, 'a-person', method=method)
                        self.assertEqual(self.pr['merge_commit_sha'], FakeGitHub.METHOD_COMMITS[method])
                        f = flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me)
                        d = flow.decide(f, cfg)
                        self.assertEqual(d['stage'] == 'done', done, d)
                        if not done:
                            self.assertIn('merged into release, not main', d['note'])

    def test_a_merged_pull_request_that_says_no_base_waits_and_is_never_done(self):
        self.gh.merge(self.pr, 'a-person')
        self.pr['base'] = {}  # GitHub gave a merged fact and no base: fail closed
        d = flow.decide(flow.facts(self.gh, CFG, self.gh.issue(1), self.gh.me), CFG)
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('could not say', d['note'])

    def test_nor_in_the_merge_job_mode(self):
        job = dict(CFG, merge_mode='job', accounts=dict(CFG['accounts'], merger='bot-merge'))
        d = self.decided('release', job)
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('merged into release, not main', d['note'])

    def test_the_answer_is_the_same_whatever_the_caller_gives_facts(self):
        """The runner, the page, the health reading, the roster and the plan card each call `facts`, some with more
        arguments than others: none of them can say done while another waits."""
        for more in ({}, {'on_main': lambda tid: False}, {'on_main': lambda tid: True}):
            with self.subTest(more=sorted(more)):
                self.setUp()
                self.assertNotEqual(self.decided('release', **more)['stage'], 'done')

    def test_the_target_is_the_one_the_project_names_not_the_word_main(self):
        trunk = dict(CFG, main='trunk')
        d = self.decided('main', trunk)  # a pull request into `main` of a project whose branch is `trunk`
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('merged into main, not trunk', d['note'])
        self.assertNotIn('not main', d['note'])

    def test_a_pull_request_merged_into_the_projects_own_trunk_is_done(self):  # the control
        self.assertEqual(self.decided('trunk', dict(CFG, main='trunk'))['stage'], 'done')

    def test_the_wait_says_what_to_do_and_has_no_backticks(self):
        note = self.decided('release')['note']
        self.assertIn('open a pull request of this change into main', note)
        self.assertNotIn('`', note)  # a refusal never tells the owner to edit a file or quote a command (unfit.py)

    def test_the_pull_request_the_card_reads_keeps_where_it_was_merged(self):
        self.assertEqual(flow.pick_pr([merged_pr('release')])['base'], 'release')

    def test_a_spec_or_a_recut_merged_into_another_branch_is_not_landed(self):
        spec = next(p for p in self.gh.prs if p['head']['ref'] == 'task/1.s')  # setUp merged it into main
        recut = self.gh.open_pr(1, head='6' * 40, recut=True)
        self.gh.merge(recut, 'a-person')
        for pr in (spec, recut):
            pr['base'] = {'ref': 'release'}
        f = flow.facts(self.gh, CFG, self.gh.issue(1), self.gh.me)
        self.assertFalse(f['spec_landed'])  # no `on_main`: the spec pull request is read as merged
        self.assertFalse(f['recut_pr']['merged'])

    def test_a_plan_pull_request_merged_into_another_branch_does_not_land_the_plan(self):
        pp = flow.pick_pr([dict(merged_pr('release'), head={'sha': 'a' * 40, 'ref': 'task/1.p'})])
        f = {'state': {}, 'plan_pr': pp, 'number': 1, 'stage': 'spec', 'plan_kind': 'plan'}
        d = flow.plan_step(f, CFG)
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('merged into release, not main', d['note'])


class AWrongTargetMergeReleasesNothing(unittest.TestCase):
    """KI-73 (T7): what the queue reads as landed. A change merged into another branch leaves what depends on it
    unopened; the same change merged into main opens it. (Both pass today: `adopt.landed` already reads the base;
    they are here so the build keeps it so when the card's own reading changes.)"""

    def landed(self, base, main='main'):
        from adoption import adopt

        p = project({})
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for ctx in ('factory/scan', 'factory/test', 'factory/grader', 'factory/review'):
            mine = 'runner-person' if ctx in ('factory/scan', 'factory/test') else None
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'ok', creator=mine)
        p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no task line in this message')
        p.gh.stored(pr['number'])['base'] = {'ref': base}
        return adopt.landed(p.gh, p.cfg(), p.root, 'origin/main')

    def test_a_merge_into_another_branch_releases_no_dependent_work(self):
        self.assertNotIn('T1', self.landed('release'))

    def test_a_merge_into_main_does_release_it(self):  # the control of the pair
        self.assertIn('T1', self.landed('main'))


class AWrongTargetHandMergeEndToEnd(unittest.TestCase):
    """KI-73 (T7), in the merge-job mode, from the card to the queue: a hand merge into another branch leaves the card
    held, what depends on it unopened, and the dependent's wait naming the held card; a merge into main releases it."""

    setUp = queued.Queue.setUp
    wave = queued.Queue.wave
    run_queue = queued.Queue.run_queue
    open_cards = queued.Queue.open_cards
    land = queued.Queue.land

    def decided(self):
        return flow.decide(flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me), self.cfg)

    def test_the_card_stays_held_and_its_dependent_unopened_until_the_change_is_on_main(self):
        self.cfg.update(merge_mode='job', accounts=dict(self.cfg['accounts'], merger='bot-merge'))
        self.run_queue()  # opens card 1 (task a) and card 2 (task b); task c waits for a
        pr = self.gh.open_pr(1)
        pr['base'] = {'ref': 'release'}
        self.gh.merge(pr, 'a-person')
        self.assertNotEqual(self.decided()['stage'], 'done', self.decided())
        self.assertIn('merged into release, not main', self.decided()['note'])
        lines = self.run_queue()
        self.assertNotIn((3, 'w1/c'), self.open_cards())
        self.assertTrue(any('w1/c' in x and 'waiting on w1/a' in x and 'card #1' in x for x in lines), lines)
        pr['base'] = {'ref': 'main'}  # the change is merged into main after all, and lands there with its Task line
        self.land(1)
        self.assertEqual(self.decided()['stage'], 'done')
        self.run_queue()
        self.assertIn((3, 'w1/c'), self.open_cards())


class AnEmptyPlanCardSaysHowToGoOn(unittest.TestCase):
    """T8 review: when the plan's pull request is really gone, the card waits for a person, with a way out."""

    def test_the_words_say_what_to_do(self):
        f = {'state': {}, 'plan_pr': None, 'number': 1, 'stage': 'spec', 'plan_kind': 'plan'}
        d = flow.plan_step(f, CFG)
        self.assertEqual(d['stage'], 'human')
        self.assertIn('no pull request was made', d['note'])
        self.assertIn('factory plan open', d['note'])
        self.assertIn('close this card', d['note'])


class AHeldCardIsSaidOnceAndAWrongTargetIsHeldInTheSpecStage(unittest.TestCase):
    """KI-73 (T6/T7 review): the hold on a card whose change was merged into another branch is said once, not on every
    tick of the runner; and the reopen path (a requirement changed on main) holds it too."""

    setUp = plan_card.PlanCard.setUp
    tick = plan_card.PlanCard.tick

    def merged_elsewhere(self):
        self.gh.add_issue(1, CARD, labels=(self.cfg['label'], 'stage/review'))
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1)
        self.gh.set_checks(pr['head']['sha'])
        pr['base'] = {'ref': 'release'}
        self.gh.merge(pr, 'a-person')

    def test_the_note_is_posted_once_however_often_the_runner_looks(self):
        self.merged_elsewhere()
        world = type('NoRun', (), {'launch': staticmethod(lambda *a, **k: (True, None))})()
        for _ in range(3):
            self.tick(world)
        said = [
            c for c in self.gh.comments(1) if c['body'].startswith('Factory: ') and 'merged into release' in c['body']
        ]
        self.assertEqual(len(said), 1, [c['body'][:80] for c in self.gh.comments(1)])

    def test_a_card_sent_back_by_a_changed_requirement_is_not_done_either(self):
        self.merged_elsewhere()
        f = flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me)
        d = flow.reopen(f, self.cfg, ['R-1'])
        self.assertNotEqual(d['stage'], 'done', d)
        self.assertIn('merged into release, not main', d['note'])


SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
MERGED_KEYS = {'merged', 'merged_at', 'merged_by'}
DELIVERED, BASE, TEXT = 'delivered', 'base-checked', 'text-only'
# Every function under scripts/ that reads whether a pull request merged, with how it answers for a landing: it calls
# `delivered` (the one function that says whether the merge reached the configured branch), or it checks the base
# against the configured branch itself, or it only reads or words what another function judged (with the reason). A new
# reader is in none of these and fails until someone classes it here.
READERS = {
    ('sfk/flow.py', '_decide'): (DELIVERED, 'decide reads the reviews by the blocker rule, then calls it'),
    ('sfk/flow.py', 'plan_step'): (DELIVERED, ''),
    ('sfk/flow.py', 'recut_answer'): (TEXT, 'facts has already left a re-cut merged into another branch unmerged'),
    ('sfk/flow.py', 'reopen'): (DELIVERED, ''),
    ('sfk/flow.py', 'facts'): (DELIVERED, 'the spec pull request when no `on_main` is given'),
    ('planning/landing.py', 'pick_pr'): (TEXT, 'keeps what GitHub said, the base included'),
    ('sfk/flow.py', '_ours'): (TEXT, 'fetches who merged, by number'),
    ('sfk/flow.py', 'spec_step'): (TEXT, 'a merged spec pull request whose task.json is not on main already waits'),
    ('adoption/adopt.py', 'merged_without_approval'): (TEXT, 'names who merged what `counted_merges` kept'),
    ('adoption/adopt.py', 'observed_findings'): (TEXT, 'words only: "it has landed on main since"'),
    ('chatstart/practice.py', 'card_landed'): (BASE, 'a landing by a person counts only into the configured branch'),
    ('chatstart/practice.py', 'check_failed'): (BASE, 'a merge counts only into the configured branch'),
    ('reporting/health.py', 'github_readings'): (TEXT, 'counts merges by branch; it judges no card'),
    ('sfk/github.py', 'merged_prs'): (TEXT, 'a reader of GitHub: it lists, it does not judge'),
    ('sfk/mergejob.py', 'merged_at_head'): (TEXT, "the job's own lost-reply check of the merge it made"),
    ('codemap/assemble.py', 'write'): (TEXT, "the map's own row, not a pull request"),
}
# functions that judge a landing without reading a merged key: they must be in the right class all the same
JUDGES = {
    ('adoption/adopt.py', 'counted_merges'): BASE,  # it reads `base.ref` already
    ('sfk/mergejob.py', 'process'): BASE,  # its refusal of a wrong base; the same judgment, in the job
    ('reporting/report_wave.py', 'build'): DELIVERED,  # the row says "merged into X, not main"
}


def functions():
    """{(file, function): the function's tree and source} for every function under scripts/."""
    found = {}
    for path in sorted(SCRIPTS.rglob('*.py')):
        text = path.read_text()
        for fn in ast.walk(ast.parse(text)):
            if isinstance(fn, ast.FunctionDef):
                found[(str(path.relative_to(SCRIPTS)), fn.name)] = (fn, ast.get_source_segment(text, fn) or '')
    return found


def reads_merged(fn):
    for n in ast.walk(fn):
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and n.slice.value in MERGED_KEYS:
            return True
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == 'get'
            and n.args
            and isinstance(n.args[0], ast.Constant)
            and n.args[0].value in MERGED_KEYS
        ):
            return True
    return False


def mentions(fn, word):
    return any(
        (isinstance(n, ast.Name) and n.id == word) or (isinstance(n, ast.Attribute) and n.attr == word)
        for n in ast.walk(fn)
    )


class EveryJudgmentOfALandingIsClassed(unittest.TestCase):
    """KI-73: the guard is one function that every path calls (the merge job once bypassed a check only the runner
    made), and a path that does not call it is classed, with a reason, so a new one cannot slip in."""

    def test_every_function_that_reads_whether_a_pull_request_merged_is_classed_here(self):  # the control
        read = {k for k, (fn, _) in functions().items() if reads_merged(fn)}
        self.assertEqual(read - set(READERS) - set(JUDGES), set())

    def test_the_classed_functions_exist(self):  # the control: a rename does not silently empty the guard
        have = functions()
        self.assertEqual({k for k in set(READERS) | set(JUDGES) if k not in have}, set())

    def test_each_class_holds_what_it_says(self):
        have = functions()
        judges = {k: v[0] for k, v in READERS.items() if v[0] != TEXT}
        judges.update(JUDGES)
        wrong = []
        for key, how in sorted(judges.items()):
            fn, source = have[key]
            if how == DELIVERED and not (mentions(fn, 'delivered') or mentions(fn, 'undelivered')):
                wrong.append((key, 'does not call delivered'))
            if how == BASE and "['main']" not in source and "get('main'" not in source:
                wrong.append((key, 'does not compare the base with the configured branch'))
        self.assertEqual(wrong, [])


class ThePracticeCountsALandingOnlyOnMain(unittest.TestCase):
    """KI-73 (`factory practice`): a pull request a person merged into another branch is not a landing the practice
    run shows, nor a landing that went past a failing grade."""

    def facts(self, base, main='main'):
        import subprocess

        from chatstart import practice

        root = Path(tempfile.mkdtemp())
        git_(root, 'init', '-q')
        git_(root, 'config', 'user.email', 'a@b.c')
        git_(root, 'config', 'user.name', 'a')
        git_(root, 'commit', '-q', '--allow-empty', '-m', 'Change\n\nTask: 1')
        sha = subprocess.run(
            ['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        pr = {
            'head': {'sha': 'h' * 40},
            'merge_commit_sha': sha,
            'merged_at': '2026-11-22T00:00:00Z',
            'base': {'ref': base},
        }

        class Gh:
            def pr(self, n):
                return {'merged_by': {'login': 'lander'}}

            def reviews(self, n):
                return []

        class F:
            cfg = {'accounts': {'reviewer': 'bot-review'}, 'main': main}
            gh, root_, practice_ = Gh(), root, practice

            def who(self, i):
                return ('builder', 'lander', 'runner')[i]

            def cards(self):
                return [{'number': 1, 'state': 'closed', 'closed_at': 't', 'body': 'practice-notes.txt goodbye'}]

            def late(self, ts):
                return True

            def builds(self, n):
                return {101: pr}

            def status(self, sha, context):
                return [{'state': 'success'}] if context == 'factory/grader' else []

            def runner_says(self, n):
                return []

        F.root = root
        return F()

    def landed(self, base, main='main'):
        from unittest import mock

        from chatstart import practice

        with mock.patch.object(flow, 'latest_marked', lambda *a, **k: {('bot-review', 'review'): ('approved', None)}):
            return practice.card_landed(self.facts(base, main))[0]

    def failed(self, base, main='main'):
        from unittest import mock

        from chatstart import practice

        with mock.patch.object(flow, 'ledger', lambda comments, me: {'fails': 1}):
            f = self.facts(base, main)
            f.status = lambda sha, context: []  # no passing grade
            return practice.check_failed(f)[0]

    def test_the_branch_that_counts_is_the_one_the_project_names(self):
        """A project whose main branch is `trunk`: a merge into trunk counts, a merge into `main` does not."""
        self.assertEqual(self.landed('trunk', 'trunk'), 'shown')
        self.assertEqual(self.landed('main', 'trunk'), 'not shown yet')
        self.assertEqual(self.failed('trunk', 'trunk'), 'shown to have failed')
        self.assertEqual(self.failed('main', 'trunk'), 'shown')

    def test_a_landing_on_main_is_shown(self):  # the control
        self.assertEqual(self.landed('main'), 'shown')

    def test_a_pull_request_merged_into_another_branch_is_not_a_landing(self):
        self.assertEqual(self.landed('release'), 'not shown yet')

    def test_a_merge_into_main_past_a_failing_grade_is_shown_to_have_failed(self):  # the control
        self.assertEqual(self.failed('main'), 'shown to have failed')

    def test_a_merge_into_another_branch_is_not_a_landing_past_a_grade(self):
        self.assertEqual(self.failed('release'), 'shown')


class OpeningAChangeWhoseReplyWasLost(unittest.TestCase):
    """KI-76 (T8): `plan open` whose pull request was made but whose reply was lost, and whose lookup then failed,
    keeps the card, and the rerun finds the open pull request and takes it on."""

    def project(self):
        self.tmp, self.root = repo_with_origin()
        write(self.root, {'README.md': '# Reports\n\nStatus: nothing yet.\n', 'docs/old.md': '# Old plan\n'})
        commit_all(self.root, 'start')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.cfg = copy.deepcopy(CFG, memo={})
        self.cfg.update(main='main')
        self.gh = FakeGitHub()
        write(self.root, {'docs/plan/requirement.md': REQ_MIN})

    def open(self):
        return plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)

    def lost(self):
        self.project()
        self.gh.fail('create_pr', times=1, after=True)  # made on GitHub; the reply is lost
        self.gh.fail('prs_for_branch', times=1)  # and the lookup for it fails too
        with self.assertRaises(FactoryError):
            self.open()

    def open_prs(self):
        return [p for p in self.gh.prs if p['state'] == 'open']

    def test_a_reply_lost_while_the_lookup_works_finds_the_pull_request_at_once(self):  # the control
        self.project()
        self.gh.fail('create_pr', times=1, after=True)
        n, number = self.open()
        self.assertEqual(self.gh.issues_[n].get('state'), None)  # the card is open
        self.assertEqual(len(self.open_prs()), 1)

    def test_the_card_stays_open_when_it_is_not_known_whether_the_pull_request_was_made(self):
        self.lost()
        self.assertNotEqual(self.gh.issues_[1].get('state'), 'closed')

    def test_a_process_killed_in_the_middle_leaves_the_owner_where_they_were_and_the_rerun_works(self):
        """T8, N2: the commit is made without switching the owner's branch, so a stop at any moment (here, the push is
        interrupted) leaves their branch, their files and no temporary branch; the rerun takes the kept card on."""
        from unittest import mock

        from planchange import openchange

        self.project()
        branch = git_(self.root, 'rev-parse', '--abbrev-ref', 'HEAD').strip()
        with (
            mock.patch.object(openchange, 'push_to', side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.open()
        self.assertEqual(git_(self.root, 'rev-parse', '--abbrev-ref', 'HEAD').strip(), branch)
        self.assertTrue((self.root / 'docs/plan/requirement.md').read_text().startswith('# Requirement\n'))  # theirs
        self.assertEqual(self.tmp_branches(), '')
        n, number = self.open()
        self.assertEqual((n, len(self.gh.issues_), len(self.open_prs())), (1, 1, 1))

    def test_after_the_pull_request_is_made_the_working_folder_is_clean_again(self):
        """The change lives on the pull request's branch: the owner's edit is put away, as it was when the branch was
        switched (`plan open` finds no change in it)."""
        self.project()
        self.open()
        self.assertEqual(plan.changed_files(self.root), [])

    def test_the_commit_holds_a_changed_file_a_new_one_in_a_new_folder_a_removed_one_and_an_executable(self):
        import os

        from planchange import openchange

        self.project()
        write(self.root, {'docs/plan/functional/new/deep.md': '# deep\n', 'bin/run.sh': '#!/bin/sh\n'})
        os.chmod(self.root / 'bin/run.sh', 0o755)
        (self.root / 'docs/old.md').unlink()
        files = ['bin/run.sh', 'docs/old.md', 'docs/plan/functional/new/deep.md', 'docs/plan/requirement.md']
        commit = openchange.commit_of(self.root, files, 'a change')
        listed = {x.split('\t')[1]: x.split()[0] for x in git_(self.root, 'ls-tree', '-r', commit).splitlines()}
        self.assertEqual(listed['bin/run.sh'], '100755')
        self.assertEqual(listed['docs/plan/functional/new/deep.md'], '100644')
        self.assertIn('docs/plan/requirement.md', listed)
        self.assertNotIn('docs/old.md', listed)
        self.assertIn('README.md', listed)  # what was not changed is as it was
        self.assertEqual(
            git_(self.root, 'rev-parse', commit + '^').strip(), git_(self.root, 'rev-parse', 'HEAD').strip()
        )

    def test_a_lookup_that_answers_none_after_a_failed_create_keeps_the_card(self):
        """The list of pull requests may be behind the one just made: none is not "not made" (T8, review item 4)."""
        self.project()
        self.gh.fail('create_pr', times=1, after=True)  # made on GitHub; the reply is lost
        self.gh.lag('prs_for_branch', calls=1, answer=[])  # and the first look says there is none
        with self.assertRaises(FactoryError):
            self.open()
        self.assertNotEqual(self.gh.issues_[1].get('state'), 'closed')
        n, number = self.open()
        said = [c['body'] for c in self.gh.comments(1) if OPENED in c['body']]
        self.assertEqual((n, len(self.gh.issues_), len(self.open_prs()), len(said)), (1, 1, 1, 1))

    def test_the_owners_files_are_as_they_left_them_whichever_way_it_ended(self):  # the control (T8 design item 2)
        self.lost()
        self.assertEqual((self.root / 'docs/plan/requirement.md').read_text(), REQ_MIN)
        self.assertIn('docs/plan', git_(self.root, 'status', '--porcelain'))  # still theirs to commit

    def test_the_rerun_takes_on_the_open_pull_request_and_makes_no_second_card_or_pull_request(self):
        self.lost()
        n, number = self.open()
        self.assertEqual(n, 1)
        self.assertEqual(len(self.gh.issues_), 1)
        self.assertEqual(len(self.open_prs()), 1)
        self.assertEqual(number, self.open_prs()[0]['number'])

    def test_a_rerun_that_finds_no_pull_request_uses_the_kept_card_and_makes_no_second_one(self):
        self.project()
        self.gh.fail('create_pr', times=1)  # nothing was made
        self.gh.fail('prs_for_branch', times=1)  # and the lookup could not say so
        with self.assertRaises(FactoryError):
            self.open()
        n, number = self.open()
        self.assertEqual((n, len(self.gh.issues_)), (1, 1))
        self.assertIn('Part of #1', self.open_prs()[0]['body'])

    def test_a_restart_between_the_pull_request_and_its_record_is_taken_on_by_the_rerun(self):
        self.project()
        self.gh.fail('comment', times=1)  # the process stops after `create_pr`, before the card's record
        with self.assertRaises(FactoryError):
            self.open()
        n, number = self.open()
        said = [c['body'] for c in self.gh.comments(1) if OPENED in c['body']]
        self.assertEqual((n, len(self.gh.issues_), len(self.open_prs()), len(said)), (1, 1, 1, 1))

    def test_a_pull_request_of_someone_else_on_the_branch_is_not_taken_on(self):  # (T8 design item 5)
        self.lost()
        self.gh.prs[-1]['user'] = {'login': 'a-stranger'}
        with self.assertRaises(FactoryError):
            self.open()
        self.assertEqual([c for c in self.gh.comments(1) if OPENED in c['body']], [])

    def tmp_branches(self):
        return git_(self.root, 'branch', '--list', 'tmp-*').strip()

    def test_the_temporary_branch_is_gone_whichever_way_a_run_ends(self):  # the control (T8 review)
        self.project()
        self.open()
        self.assertEqual(self.tmp_branches(), '')  # opened
        self.lost()
        self.assertEqual(self.tmp_branches(), '')  # lost reply, lookup unknown
        self.gh.prs[-1]['user'] = {'login': 'a-stranger'}
        with self.assertRaises(FactoryError):
            self.open()
        self.assertEqual(self.tmp_branches(), '')  # another account's pull request

    def test_the_pull_request_must_say_it_is_part_of_the_card(self):  # the control (T8 review)
        self.lost()
        self.gh.prs[-1]['body'] = 'Task: 1.p\n'  # the builder's own, and no `Part of #1`
        with self.assertRaises(FactoryError):
            self.open()
        self.assertEqual([c for c in self.gh.comments(1) if OPENED in c['body']], [])

    def test_a_lessons_run_does_not_take_a_plan_card(self):  # the control (T8 review)
        from sfk.plan import LESSONS_FILE

        self.lost()  # card 1 is a kept plan card
        (self.root / 'docs/plan/requirement.md').unlink()  # the plan edit is the other run's: put it away
        write(self.root, {LESSONS_FILE: '# Lessons\n\n- a lesson\n'})
        n, number = plan.open_change(self.root, self.cfg, self.gh, 'lessons', out=lambda x: None)
        self.assertNotEqual(n, 1)  # its own card

    def test_a_stranger_cannot_make_a_kept_card_look_recorded(self):  # the control (T8 review)
        self.lost()
        self.gh.say(1, 'a-stranger', 'Factory: opened pull request #2 for this card.\n\n%s 2 -->' % OPENED)
        n, number = self.open()
        self.assertEqual(n, 1)  # the record of an account the kit does not own is not a record

    def test_a_plan_card_opened_by_a_stranger_is_never_reused_as_the_kept_card(self):  # the control (N2)
        self.project()
        self.gh.add_issue(1, CARD, labels=[self.cfg['label'], 'plan'], author='a-stranger')  # no record on it
        n, number = self.open()
        self.assertEqual(n, 2)  # its own card, never the stranger's

    def test_nor_one_whose_branch_holds_other_files_than_the_owners(self):  # the control (T8 design item 5)
        self.lost()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n\nchanged since\n'})
        with self.assertRaises(FactoryError):
            self.open()
        self.assertEqual([c for c in self.gh.comments(1) if OPENED in c['body']], [])


class TheFilesOfAPlanChangeAreReadWhole(unittest.TestCase):
    """T8 review C1 and N1: the files a plan change holds are read as git names them (no quoting, no escapes), and the
    commit holds exactly what `git add` would, so no file goes missing from the pull request the owner approves."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        write(self.root, {'README.md': '# Reports\n\nStatus: nothing yet.\n', 'docs/plan/keep.md': '# keep\n'})
        commit_all(self.root, 'start')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.cfg = copy.deepcopy(CFG, memo={})
        self.cfg.update(main='main')
        self.gh = FakeGitHub()

    def listed(self, commit):
        out = git_(self.root, 'ls-tree', '-r', '-z', '--name-only', commit)
        return [x for x in out.split('\0') if x]

    def test_a_unicode_name_and_a_name_with_a_quote_are_read_whole_and_land_in_the_commit(self):
        from planchange import openchange

        write(self.root, {'docs/plan/café.md': '# c\n', 'docs/plan/q"uote.md': '# q\n'})
        files = plan.changed_files(self.root)
        self.assertEqual(files, ['docs/plan/café.md', 'docs/plan/q"uote.md'])
        self.assertEqual(
            sorted(set(self.listed(openchange.commit_of(self.root, files, 'a change'))) - {'README.md', 'app.py'}),
            ['docs/plan/café.md', 'docs/plan/keep.md', 'docs/plan/q"uote.md'],
        )

    def test_a_staged_rename_of_names_with_a_space_gives_both_paths_and_the_commit_has_only_the_new_one(self):
        from planchange import openchange

        write(self.root, {'docs/plan/a b.md': '# ab\n'})
        commit_all(self.root, 'a b')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'mv', 'docs/plan/a b.md', 'docs/plan/c d.md')
        files = plan.changed_files(self.root)
        self.assertEqual(files, ['docs/plan/a b.md', 'docs/plan/c d.md'])
        held = self.listed(openchange.commit_of(self.root, files, 'a change'))
        self.assertIn('docs/plan/c d.md', held)
        self.assertNotIn('docs/plan/a b.md', held)

    def test_a_symlink_is_in_the_commit_as_a_symlink(self):
        import os

        from planchange import openchange

        os.symlink('keep.md', self.root / 'docs/plan/link.md')
        commit = openchange.commit_of(self.root, ['docs/plan/link.md'], 'a change')
        self.assertTrue(git_(self.root, 'ls-tree', commit, 'docs/plan/link.md').startswith('120000 blob'))

    def test_an_unchanged_file_beside_a_new_one_is_kept(self):
        from planchange import openchange

        write(self.root, {'docs/plan/new.md': '# new\n'})
        held = self.listed(openchange.commit_of(self.root, ['docs/plan/new.md'], 'a change'))
        self.assertIn('docs/plan/keep.md', held)
        self.assertIn('docs/plan/new.md', held)

    def test_a_file_is_stored_as_git_add_would_store_it_whatever_its_filters(self):
        from planchange import openchange

        write(self.root, {'.gitattributes': 'docs/plan/crlf.md text eol=crlf\n'})
        commit_all(self.root, 'attributes')
        (self.root / 'docs/plan').mkdir(exist_ok=True)
        (self.root / 'docs/plan/crlf.md').write_bytes(b'one\r\ntwo\r\n')
        commit = openchange.commit_of(self.root, ['docs/plan/crlf.md'], 'a change')
        stored = subprocess.run(
            ['git', '-C', str(self.root), 'cat-file', '-p', commit + ':docs/plan/crlf.md'], capture_output=True
        ).stdout
        self.assertEqual(
            stored, b'one\ntwo\n'
        )  # as `git add` stores it: line ends are the repository's, not the disk's

    def test_a_staged_change_to_a_tracked_file_is_unstaged_and_put_back_once_the_pull_request_is_made(self):
        write(self.root, {'docs/plan/keep.md': '# keep, changed\n'})
        git_(self.root, 'add', 'docs/plan/keep.md')
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(git_(self.root, 'diff', '--cached', '--name-only').strip(), '')
        self.assertEqual((self.root / 'docs/plan/keep.md').read_text(), '# keep\n')

    def test_what_the_owner_had_staged_is_unstaged_with_the_rest_once_the_pull_request_is_made(self):
        from test_w21_github_faults import REQ_MIN

        write(self.root, {'docs/plan/requirement.md': REQ_MIN})
        git_(self.root, 'add', 'docs/plan/requirement.md')
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(git_(self.root, 'diff', '--cached', '--name-only').strip(), '')
        self.assertEqual(plan.changed_files(self.root), [])


class AHandOverPublishedOnMain(unittest.TestCase):
    """KI-74 (T9): a hand-over published on main, as the docs say to do, is accepted when it is started."""

    def setUp(self):
        outside = Path(tempfile.mkdtemp())
        self.p = Project(
            {'approval_store': str(outside / 'records'), 'owners': ['olive']},
            files={
                'docs/plan/requirement.md': '# Requirement\n\n## Open questions\n- Who pays?\n',
                '.gitignore': '\n'.join(plan.IGNORE) + '\n',  # the local half is ignored, as in a real project
            },
        )
        git_(self.p.root, 'fetch', '-q', 'origin')
        self.cfg, self.root = self.p.cfg(), self.p.root
        self.name, self.file, _ = handover.write(self.root, self.cfg, 'pricing', 'planning', 'codex')

    def publish(self):
        self.p.main_commit('publish the hand-over', {handover.FOLDER + '/' + self.file.name: self.file.read_text()})
        git_(self.root, 'fetch', '-q', 'origin')

    def refused(self):
        with self.assertRaises(FactoryError) as e:
            handover.start(self.root, self.cfg, self.name)
        return str(e.exception)

    def test_a_change_to_a_plan_document_since_the_stamp_still_refuses_it(self):  # the control
        self.p.main_commit('the plan moves', {'docs/plan/requirement.md': '# Requirement\n\nchanged\n'})
        git_(self.root, 'fetch', '-q', 'origin')
        self.refused()

    def test_main_moved_only_by_publishing_hand_overs_is_not_main_moved_past_it(self):
        self.publish()
        self.assertIn('Continue the conversation', handover.start(self.root, self.cfg, self.name))

    def test_a_plan_change_after_the_publication_still_refuses_it(self):  # the control
        self.publish()
        self.p.main_commit('the plan moves', {'docs/plan/requirement.md': '# Requirement\n\nchanged\n'})
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertIn('main is now at', self.refused())

    def test_a_stamp_that_main_does_not_come_from_refuses_it(self):
        for path in (
            self.file,
            Path(self.root, handover.LOCAL, self.name + '.local.md'),
        ):  # `start` reads the local half
            path.write_text(handover.HEAD.sub('main commit: ' + 'a' * 40, path.read_text()))
        self.assertIn('main is now at', self.refused())

    def test_a_folder_that_only_starts_with_the_name_is_not_the_folder(self):
        self.p.main_commit('an old copy', {handover.FOLDER + '-old/' + self.file.name: self.file.read_text()})
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertIn('main is now at', self.refused())

    def test_git_that_cannot_say_what_changed_refuses_it(self):
        from unittest import mock

        self.publish()
        real = handover.git

        def failing(root, *args, **kw):
            if args[:1] == ('diff',):
                return mock.Mock(returncode=1, stdout='')
            return real(root, *args, **kw)

        with mock.patch.object(handover, 'git', failing):
            self.assertIn('main is now at', self.refused())

    def test_a_hand_over_renamed_out_of_the_folder_into_the_plan_refuses_it(self):  # the control (T9 design item 2)
        """With rename detection on, git shows the old path (in the folder) and the new one as one record, and a reader
        of the pairs sees the old path alone: `--no-renames` makes it a removal and an addition, so the new path
        (in the plan, outside the folder) is seen. It must exist at the stamp."""
        self.publish()  # the first hand-over is on main
        second, _, _ = handover.write(self.root, self.cfg, 'second', 'planning', 'codex')  # stamped at that commit
        git_(self.root, 'mv', handover.FOLDER + '/' + self.file.name, 'docs/plan/moved.md')
        git_(self.root, 'commit', '-q', '-m', 'move it into the plan')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        with self.assertRaises(FactoryError) as e:
            handover.start(self.root, self.cfg, second)
        self.assertIn('main is now at', str(e.exception))

    def main_sha(self):
        return git_(self.root, 'rev-parse', 'refs/remotes/origin/main').strip()

    def test_a_commit_main_does_not_come_from_is_none_even_when_only_the_folder_differs(self):  # the control
        """A commit on another branch, made on main's tip with a file in the folder: main is not a descendant of it, so
        `changed_since` says nothing (None) although the only difference between the two is inside the folder."""
        here = git_(self.root, 'rev-parse', '--abbrev-ref', 'HEAD').strip()
        git_(self.root, 'checkout', '-q', '-b', 'other-line')
        (self.root / handover.FOLDER).mkdir(parents=True, exist_ok=True)
        (self.root / handover.FOLDER / 'elsewhere.md').write_text('# elsewhere\n')
        git_(self.root, 'add', handover.FOLDER + '/elsewhere.md')  # the hand-over files stay untracked
        git_(self.root, 'commit', '-q', '-m', 'only the folder')
        other = git_(self.root, 'rev-parse', 'HEAD').strip()
        git_(self.root, 'checkout', '-q', here)
        self.assertIsNone(handover.changed_since(self.root, other, self.main_sha()))
        for path in (self.file, Path(self.root, handover.LOCAL, self.name + '.local.md')):
            path.write_text(handover.HEAD.sub('main commit: ' + other, path.read_text()))
        self.assertIn('main is now at', self.refused())

    def test_a_stamp_that_is_not_a_commit_name_is_never_given_to_git(self):  # the control
        import os

        before = set(os.listdir('.'))
        self.assertIsNone(handover.changed_since(self.root, '--output=wrote-this', self.main_sha()))
        self.assertIsNone(handover.changed_since(self.root, 'HEAD~1', self.main_sha()))
        self.assertEqual(set(os.listdir('.')), before)  # nothing was written
        self.assertFalse(Path(self.root, 'wrote-this').exists())

    def test_main_moved_by_a_commit_that_changes_nothing_is_not_main_moved_past_it(self):  # the control
        git_(self.root, 'commit', '-q', '--allow-empty', '-m', 'an empty commit')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertEqual(handover.changed_since(self.root, self.stamp(), self.main_sha()), [])
        self.assertIn('Continue the conversation', handover.start(self.root, self.cfg, self.name))

    def stamp(self):
        return handover.HEAD.search(self.file.read_text()).group(1)

    def test_a_plan_document_renamed_into_the_folder_still_refuses_it(self):  # the control (T9 design item 2)
        """A name-only diff shows the new path alone, inside the folder; the rename took a plan document out."""
        self.publish()
        git_(self.root, 'mv', 'docs/plan/requirement.md', handover.FOLDER + '/requirement.md')
        git_(self.root, 'commit', '-q', '-m', 'move the plan into the folder')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertIn('main is now at', self.refused())


class TheCostOfAWave(unittest.TestCase):
    """KI-77 (T10): the cost line of a wave's report counts the runs of the wave's own cards, and beside it the
    project's total and the runs of cards that are in no wave."""

    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    three = waves.Wave.three
    report = waves.Wave.report

    def two_waves(self):
        """Wave 1 holds cards 1 to 3 (task a, b, c); wave 2 holds card 4. One run of card 1, one of a plan card (50)."""
        self.three()
        commit(self.root, 'docs/plan/wave-2.json', json.dumps({'tasks': [waves.task('z')]}), waves.T0)
        self.gh.add_issue(4, 'x\n\nWave task: wave-2/z\n', labels=('factory',), title='Card z')
        self.gh.issues_[4].update(user={'login': self.gh.me}, created_at='2030-01-01T00:00:00Z')
        self.gh.add_issue(50, CARD, labels=('factory', 'plan'), title='Plan: docs/plan/requirement.md')
        rec = records.Records(Path(tempfile.mkdtemp()))
        rec.append('run', {'role': 'builder', 'seconds': 120}, run='r1', agent='spec_writer#1')  # a card of wave 1
        rec.append('run', {'role': 'plan_checker', 'seconds': 300}, run='r2', agent='plan_checker#50')  # in no wave
        return rec

    def test_the_cost_of_a_run_of_a_card_of_the_wave_is_counted(self):  # the control
        self.three()
        rec = records.Records(Path(tempfile.mkdtemp()))
        rec.append('run', {'role': 'builder', 'seconds': 120}, run='r1', agent='spec_writer#1')
        self.assertEqual(self.report(records=rec)['cost']['builder'], {'runs': 1, 'minutes': 2.0})

    def test_a_run_of_a_card_in_no_wave_is_not_the_waves(self):
        cost = self.report(records=self.two_waves())['cost']
        self.assertEqual(cost.get('builder'), {'runs': 1, 'minutes': 2.0})
        self.assertNotIn('plan_checker', cost)

    def test_the_project_total_and_the_runs_of_cards_in_no_wave_are_shown_beside_it(self):
        cost = self.report(records=self.two_waves())['cost']
        self.assertEqual(cost['project'], {'runs': 2, 'minutes': 7.0})
        self.assertEqual(cost['other_cards'], {'runs': 1, 'minutes': 5.0})

    def test_a_wave_with_no_run_of_its_own_has_none_and_the_project_total_still_says_so(self):
        rec = self.two_waves()
        rec.append('run', {'role': 'builder', 'seconds': 60}, run='r3', agent='spec_writer#1')
        got = report_wave.build(self.root, self.cfg, self.gh, 2, records=rec)['cost']
        self.assertNotIn('builder', got)
        self.assertEqual(got['this_wave'], {'runs': 0, 'minutes': 0.0})  # said in so many words, not left out
        self.assertEqual(got['project'], {'runs': 3, 'minutes': 8.0})

    def superseded(self):
        """Card 5 is a second card for task a of wave 1 (the first, card 1, was superseded by it): it carries the
        same `Wave task:` marker, and a run of it belongs to wave 1."""
        self.three()
        self.gh.add_issue(5, 'x\n\nWave task: wave-1/a\n', labels=('factory',), title='Card a again')
        self.gh.issues_[5].update(user={'login': self.gh.me}, created_at='2030-01-02T00:00:00Z')
        rec = records.Records(Path(tempfile.mkdtemp()))
        rec.append('run', {'role': 'builder', 'seconds': 120}, run='r1', agent='spec_writer#1')
        rec.append('run', {'role': 'builder', 'seconds': 60}, run='r5', agent='spec_writer#5')
        return rec

    def test_a_run_of_a_superseded_card_belongs_to_the_wave_of_its_marker(self):  # the control (T10, N3)
        self.assertEqual(self.report(records=self.superseded())['cost']['builder'], {'runs': 2, 'minutes': 3.0})

    def test_and_not_to_another_wave(self):
        commit(self.root, 'docs/plan/wave-2.json', json.dumps({'tasks': [waves.task('z')]}), waves.T0)
        got = report_wave.build(self.root, self.cfg, self.gh, 2, records=self.superseded())['cost']
        self.assertNotIn('builder', got)

    def test_a_card_written_by_a_stranger_with_a_marker_is_not_in_the_wave(self):
        """The map of cards to waves is the queue's: only the queue's own accounts count (`queue.opened`)."""
        rec = self.superseded()
        self.gh.issues_[5]['user'] = {'login': 'a-stranger'}
        self.assertEqual(self.report(records=rec)['cost']['builder'], {'runs': 1, 'minutes': 2.0})

    def test_there_is_no_key_for_runs_that_name_no_card(
        self,
    ):  # the control (T10 design item 3: `unattributed` is dropped)
        self.assertNotIn('unattributed', self.report(records=self.two_waves())['cost'])


class AnOddCardClockIsNotNegativeHours(unittest.TestCase):
    """Found while checking T12's fixture (the reviewer saw "-25960.0 hours" on a card line): the hours a card took are
    the landing commit's time less the card's creation time, and nothing keeps the answer from being negative. A real
    run-record shape can do it: a landing commit whose committer date is earlier than the card's creation (a clock that
    is behind, a change replayed with an old date, a card opened for a change that had landed). A duration is never
    negative: it is said as unknown."""

    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    report = waves.Wave.report

    def test_a_card_that_landed_before_it_was_opened_has_no_hours_not_negative_ones(self):
        self.wave(['a'])
        self.card(1, 'a', created='2030-01-01T00:00:00Z')
        land(self.root, '1', when=1_800_000_000)  # the commit is dated 2027: before the card was opened
        row = {r['id']: r for r in self.report()['tasks']}['a']
        self.assertTrue(row['hours'] is None or row['hours'] >= 0, row['hours'])


class AReportRowSaysWhereAChangeWasMerged(unittest.TestCase):
    """KI-73 (T7): a card whose pull request was merged into another branch is not landed, and its row says where it
    went."""

    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    report = waves.Wave.report

    def row(self, base):
        self.card(1, 'a', created='2020-01-01T00:00:00Z')
        pr = self.gh.open_pr(1)
        pr['base'] = {'ref': base}
        self.gh.merge(pr, 'a-person')
        return {r['id']: r for r in self.report()['tasks']}['a']

    def test_a_merge_into_another_branch_is_not_landed_and_the_row_says_where_it_went(self):
        row = self.row('release')
        self.assertEqual(row['state'], 'open')
        self.assertIn('merged into release, not main', row['note'])

    def test_a_merge_into_main_has_no_such_note(self):  # the control
        self.assertEqual(self.row('main')['note'], '')


class TheReportSaysWhatTheKitDidNotCheck(unittest.TestCase):
    """KI-75 (T12, the display half): a closed wave is not called met. The disposition and the goal are on separate
    lines, and a measure the kit does not judge says so."""

    setUp = waves.Wave.setUp
    wave = waves.Wave.wave
    card = waves.Wave.card
    report = waves.Wave.report

    def lines(self, measure=None):
        self.wave(['a', 'b'])
        if measure:
            commit(
                self.root,
                'docs/plan/wave-1.json',
                json.dumps({'tasks': [waves.task('a'), waves.task('b')], 'measure': measure}),
                waves.T0,
            )
        self.card(1, 'a', created='2020-01-01T00:00:00Z')  # opened before it landed: a sane clock
        land(self.root, '1')
        self.card(2, 'b', closed=True, labels=('factory', 'dropped'))
        out = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        return out

    def test_the_disposition_and_the_goal_are_two_lines(self):
        out = self.lines()
        self.assertIn('tasks: closed (1 landed, 1 dropped)', out)
        self.assertIn('goal: not checked by the kit', out)
        self.assertIn('measure: none set', out)

    def test_a_task_not_opened_is_counted_as_unopened_and_a_state_nobody_foresaw_is_not_lost(self):
        from unittest import mock

        self.card(1, 'a', created='2020-01-01T00:00:00Z')  # the wave of setUp holds a, b and c
        land(self.root, '1')
        out = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertIn('tasks: open: b, c not done (1 landed, 2 unopened)', out)
        rep = report_wave.build(self.root, self.cfg, self.gh, 1)
        rep['tasks'][1]['state'] = 'frozen'  # a state added later
        out.clear()
        with mock.patch.object(report_wave, 'build', lambda *a, **k: rep):
            report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertTrue([x for x in out if x.startswith('tasks:') and '1 frozen' in x], out)

    def test_a_measure_is_shown_with_its_verdict(self):
        out = self.lines({'name': 'speed', 'command': 'echo 3', 'target': '2'})
        self.assertTrue([x for x in out if x.startswith('measure speed') and x.endswith(': missed')], out)


class TheFakeGitHubNumbersIssuesAndPullRequestsOnce(unittest.TestCase):
    """T14: on GitHub an issue and a pull request share one sequence; a pull request is also an issue under its own
    number, and closing it by that number closes it."""

    def test_a_new_issue_and_a_new_pull_request_never_take_the_same_number(self):
        gh = FakeGitHub()
        pr = gh.create_pr('task/9.p', 'main', 'A change', 'Task: 9.p')['number']
        issue = gh.create_issue('A card', 'body', ['factory'])['number']
        self.assertNotEqual(pr, issue)

    def test_closing_an_unrelated_issue_never_touches_a_pull_request(self):
        gh = FakeGitHub()
        issue = gh.create_issue('A card', 'body', ['factory'])['number']
        pr = gh.create_pr('task/9.p', 'main', 'A change', 'Task: 9.p')['number']
        gh.close_issue(issue)
        self.assertEqual([p['state'] for p in gh.prs if p['number'] == pr], ['open'])

    def test_closing_by_the_number_of_a_pull_request_closes_that_pull_request(self):  # the control
        gh = FakeGitHub()
        pr = gh.create_pr('task/9.p', 'main', 'A change', 'Task: 9.p')['number']
        gh.close_issue(pr)  # GitHub's own call, as `onboarding/publish.py` makes it
        self.assertEqual([p['state'] for p in gh.prs if p['number'] == pr], ['closed'])

    def test_the_issue_of_a_pull_request_number_is_the_pull_requests_own_record(self):
        gh = FakeGitHub()
        pr = gh.create_pr('task/9.p', 'main', 'A change', 'Task: 9.p')['number']
        self.assertEqual(gh.issue(pr)['title'], 'A change')


if __name__ == '__main__':
    unittest.main()
