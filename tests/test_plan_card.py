"""T12, the flow side: `factory plan open` opens a pull request and its card; the runner's step runs the plan checker on
each new version, counts a round that changed nothing as a failed attempt, and hands a clean plan to the owner."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from management import choicewords

from fake import CFG, FakeGitHub
from helpers import needs_sockets, repo_with_origin, sh
from repo_helpers import commit_all, git_, write
from sfk import agents, flow, plan, relay, runner
from sfk.common import FactoryError

RELAY_ENV = {'FACTORY_BUILDER_TOKEN': 'token-for-the-relay-test'}
CARD = '## Goal\nApprove this plan change.\n\n## Acceptance\n- the checks pass\n'
POINTED = plan.POINTER + '.'


def no_gate(gh, cfg, root, f):
    return False


class Checker:
    """A fake plan checker: acts on GitHub as the reviewer account, as its prompt says."""

    def __init__(self, gh, kind='plan', verdict='APPROVED'):
        self.gh, self.kind, self.verdict, self.ran, self.prompts = gh, kind, verdict, 0, []

    def launch(self, cfg, role, text, cwd, log_dir):
        assert role == 'plan_checker', role
        self.ran += 1
        self.prompts.append(text)
        pr = self.gh.prs_for_branch('task/1.' + ('p' if self.kind == 'plan' else 'l'))[-1]
        if self.verdict:
            self.gh.review(pr, 'bot-review', self.verdict, 'Factory check: plan_checker\nread it')
        return True, None


class PlanCard(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)

    def open_card(self, kind='plan'):
        """What `factory plan open` leaves: a card, and a pull request on task/1.p (or .l) with checks that pass."""
        self.gh.add_issue(1, CARD, labels=[self.cfg['label'], 'plan' if kind == 'plan' else 'lessons'])
        tid = '1.p' if kind == 'plan' else '1.l'
        pr = self.gh.open_pr(1, author='runner-person', body='Task: %s\n\nPart of #1\n' % tid)
        pr['head']['ref'] = 'task/' + tid
        self.gh.set_checks(pr['head']['sha'])
        return pr

    def tick(self, world, k=1):
        out = []
        for _ in range(k):
            out += runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=no_gate)
        return out

    def state(self):
        _, st = flow.read_state(self.gh.comments(1), self.cfg['accounts']['runner'])
        return st

    def test_the_checker_reads_a_clean_plan_and_the_owner_is_asked_to_approve_that_version(self):
        pr = self.open_card()
        world = Checker(self.gh)
        out = self.tick(world, 3)
        self.assertEqual(world.ran, 1, out)
        self.assertIn('pull request #%d' % pr['number'], world.prompts[0])
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')
        self.assertIn('needs an owner to approve', self.gh.comments(1)[-1]['body'])

    def test_the_plan_checkers_area_is_removed_when_its_run_ends_and_only_its(self):
        dropped = []
        pr = self.open_card()
        with mock.patch.object(agents, 'drop', lambda root, path: dropped.append(Path(path).name)):
            self.tick(Checker(self.gh), 3)
        self.assertEqual(dropped, ['review-%d' % pr['number']])  # one run, one area removed after it

    def test_a_checker_that_asks_for_changes_is_not_run_again_until_the_files_change(self):
        pr = self.open_card()
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        out = self.tick(world, 4)
        self.assertEqual(world.ran, 1, out)  # the owner is answering: no limit on rounds, no run on the same version
        self.assertTrue(any('the plan checker has questions' in x for x in out), out)
        self.gh.push(pr, 'c' * 40)  # the plan changed
        self.gh.set_checks('c' * 40)
        world.verdict = 'APPROVED'
        self.tick(world, 2)
        self.assertEqual(world.ran, 2)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')

    def test_a_round_that_changed_no_file_counts_as_a_failed_attempt_and_the_ladder_ends_at_a_person(self):
        self.open_card()
        world = Checker(self.gh, verdict=None)  # it ran and left no review: nothing changed on GitHub
        self.tick(world, self.cfg['max_failures'] + 3)
        st = self.state()
        self.assertEqual(world.ran, self.cfg['max_failures'], st)
        self.assertEqual((st['spec_fails'], st.get('parked')), (self.cfg['max_failures'], 'spec'), st)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')

    def test_a_lessons_pull_request_takes_the_same_card_and_check_path(self):
        pr = self.open_card('lessons')
        world = Checker(self.gh, kind='lessons')
        self.tick(world, 3)
        self.assertEqual(world.ran, 1)
        self.assertIn('pull request #%d' % pr['number'], world.prompts[0])
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')

    def test_a_plan_pull_request_whose_grade_failed_is_not_checked_and_waits_for_the_plan_to_change(self):
        pr = self.open_card()
        self.gh.set_checks(pr['head']['sha'], 'failure')
        world = Checker(self.gh)
        out = self.tick(world, 2)
        self.assertEqual(world.ran, 0, out)
        self.assertTrue(any('waiting for the plan to change' in x for x in out), out)


class PlanRounds(PlanCard):
    def setUp(self):
        super().setUp()
        self.cfg['approval_source'] = 'records'  # `accept` is a record: it exists only where approvals are records

    """The ruling on rounds: no change is judged by the files, the owner is asked on the page, and six checked rounds
    end in a plain choice."""

    def asked(self, world, pr, tree):
        """One round: a head with `tree`, checks that pass, a tick (the checker reads it and asks for changes)."""
        head = '%040x' % (len(self.gh.trees) + 50)
        self.gh.push(pr, head, tree=tree)
        self.gh.set_checks(head)
        return self.tick(world)

    def test_under_review_a_plan_with_questions_cannot_be_accepted_and_says_so_in_every_place(self):
        cfg = dict(self.cfg, approval_source='review')
        st = {'parked': 'spec', 'parked_why': 'plan'}
        self.assertEqual(flow.allowed_choices(st, cfg), ['drop', 'more'])
        self.assertNotIn('Accept the plan', choicewords.choices_text(1, st, cfg))
        with self.assertRaises(FactoryError):
            self.state_with(st)
            runner.release(self.gh, cfg, 1, 'accept')

    def state_with(self, st):
        self.open_card()
        self.gh.comment(1, runner.state_body(dict(st, fails=0, spec_fails=0)))
        self.gh.issues_[1]['labels'] = [{'name': 'factory'}, {'name': 'plan'}, {'name': 'stage/human'}]

    def test_a_new_commit_with_the_same_files_is_a_round_with_no_change_and_runs_nothing(self):
        pr = self.open_card()
        self.gh.trees[pr['head']['sha']] = 'tree-1'
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        self.tick(world)
        self.assertEqual((world.ran, self.state().get('spec_fails', 0)), (1, 0))
        for round_ in (1, 2):  # an empty commit, then a reworded one: the same files
            self.asked(world, pr, 'tree-1')
            self.assertEqual(world.ran, 1)  # nothing runs twice on the same files
            self.assertEqual(self.state().get('spec_fails', 0), round_)  # each is a failed attempt, once

    def test_the_card_waits_for_the_owner_as_a_page_item_with_the_count_and_a_link(self):
        pr = self.open_card()
        self.gh.trees[pr['head']['sha']] = 'tree-1'
        self.tick(Checker(self.gh, verdict='CHANGES_REQUESTED'), 2)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')
        said = self.gh.comments(1)[-1]['body']
        self.assertIn('the plan checker has questions', said)
        self.assertIn('round 1', said)
        self.assertIn('/pull/%d' % pr['number'], said)

    def test_six_checked_rounds_end_in_a_plain_choice_and_keep_going_gives_six_more(self):
        self.cfg['approval_source'] = 'records'  # only the owner's record can waive the checker's questions
        pr = self.open_card()
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        self.gh.trees[pr['head']['sha']] = 'tree-0'
        self.tick(world)
        for i in range(1, 6):
            self.asked(world, pr, 'tree-%d' % i)
        self.assertEqual(world.ran, 6)
        self.tick(world)  # the sixth round asked: the card is offered the choice
        st = self.state()
        self.assertEqual((st.get('parked'), st.get('parked_why')), ('spec', 'plan'), st)
        self.assertEqual(flow.allowed_choices(st, self.cfg), ['drop', 'accept', 'more'])
        self.assertIn('Accept the plan as it stands', self.gh.comments(1)[-1]['body'])
        runner.release(self.gh, self.cfg, 1, 'more')
        self.assertEqual(self.state()['plan_rounds'], 0)
        self.asked(world, pr, 'tree-6')  # keep going: a round runs again
        self.assertEqual(world.ran, 7)

    def test_the_number_of_rounds_before_the_choice_is_a_setting(self):
        self.cfg['plan_rounds_notice'] = 2
        pr = self.open_card()
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        self.gh.trees[pr['head']['sha']] = 'tree-0'
        self.tick(world)
        self.asked(world, pr, 'tree-1')
        self.tick(world)
        st = self.state()
        self.assertEqual((world.ran, st.get('parked_why')), (2, 'plan'), st)

    def test_under_review_approvals_accept_is_not_offered_and_is_refused_in_words(self):
        self.cfg['approval_source'] = 'review'
        pr = self.open_card()
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        self.gh.trees[pr['head']['sha']] = 'tree-0'
        self.tick(world)
        for i in range(1, 6):
            self.asked(world, pr, 'tree-%d' % i)
        self.tick(world)
        said = self.gh.comments(1)[-1]['body']
        self.assertNotIn('Accept the plan as it stands', said)
        self.assertEqual(flow.allowed_choices(self.state(), self.cfg), ['drop', 'more'])
        with self.assertRaises(FactoryError) as e:
            runner.release(self.gh, self.cfg, 1, 'accept')
        self.assertIn("only the owner's record can accept a plan", str(e.exception))
        self.assertEqual(self.state().get('parked_why'), 'plan')  # still parked: nothing changed

    def test_accepting_the_plan_as_it_stands_goes_to_the_owners_approval_of_that_version(self):
        self.cfg['approval_source'] = 'records'  # only the owner's record can waive the checker's questions
        pr = self.open_card()
        world = Checker(self.gh, verdict='CHANGES_REQUESTED')
        self.gh.trees[pr['head']['sha']] = 'tree-0'
        self.tick(world)
        for i in range(1, 6):
            self.asked(world, pr, 'tree-%d' % i)
        self.tick(world)
        runner.release(self.gh, self.cfg, 1, 'accept')
        out = self.tick(world)
        self.assertEqual(world.ran, 6, out)
        said = self.gh.comments(1)[-1]['body']
        self.assertIn('accepted by the owner with 0 checker questions open', said)
        self.assertIn('needs an owner to approve on the page', said)


class PlanOpen(unittest.TestCase):
    def project(self, **cfg):
        self.tmp, self.root = repo_with_origin()
        write(self.root, {'README.md': '# Reports\n\nStatus: nothing yet.\n', 'docs/old.md': '# Old plan\n'})
        commit_all(self.root, 'start')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.cfg = copy.deepcopy(CFG, memo={})
        self.cfg.update(main='main', **cfg)
        self.gh = FakeGitHub()

    def test_it_commits_the_plan_files_on_a_factory_branch_and_opens_the_pull_request_with_its_card(self):
        self.project()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        n, number = plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual((n, number), (1, 1))
        pushed = git_(self.root, 'ls-remote', 'origin', 'refs/heads/task/1.p')
        self.assertTrue(pushed.strip(), 'the branch is on origin')
        self.assertTrue(flow.is_factory_branch('task/1.p'))
        pr = self.gh.created_prs[0]
        self.assertEqual((pr['head'], pr['body'].splitlines()[0]), ('task/1.p', 'Task: 1.p'))
        self.assertEqual([x['name'] for x in self.gh.issue(1)['labels']], [self.cfg['label'], 'plan'])
        # and the runner's own facts see it as a plan card
        f = flow.facts(self.gh, self.cfg, self.gh.issue(1), 'runner-person')
        self.assertTrue(f['is_plan'] and f['plan_pr']['number'] == 1 and f['plan_kind'] == 'plan', f)

    def test_any_file_the_runner_or_set_up_leaves_in_its_own_folder_is_not_a_stray_change(self):
        self.project()
        write(self.root, {'.factory/config.json.broken': '{', '.factory/anything/new.json': '{}'})
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        n, _ = plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(n, 1)
        shown = git_(self.root, 'show', '--name-only', '--format=', 'origin/task/1.p').split()
        self.assertEqual(shown, ['docs/plan/requirement.md'])

    def test_a_change_to_a_file_outside_the_plan_paths_is_refused_and_nothing_is_opened(self):
        self.project()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n', 'scripts/x.py': 'x = 1\n'})
        with self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('scripts/x.py', str(e.exception))
        self.assertEqual((self.gh.issues_, self.gh.created_prs), ({}, []))

    def test_a_plan_with_a_secret_in_it_is_refused_before_anything_is_pushed(self):
        self.project()
        token = 'ghp_' + 'a1B2c3D4' * 4
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n\nUse the token %s for the export.\n' % token})
        with (
            self.assertRaises(FactoryError) as e,
            mock.patch('sfk.answers.unanswered', lambda *a: []),
        ):  # not about names
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('Nothing was pushed', str(e.exception))
        self.assertNotIn(token, str(e.exception))
        self.assertIn('`factory plan open`', str(e.exception))
        self.assertEqual((self.gh.issues_, self.gh.created_prs), ({}, []))
        self.assertEqual(git_(self.root, 'ls-remote', 'origin', 'refs/heads/task/*').strip(), '')

    def test_each_refusal_of_opening_a_change_says_what_to_do_next_and_the_command_to_run_again(self):
        self.project()
        with self.assertRaises(FactoryError) as nothing:  # nothing changed
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n', 'scripts/x.py': 'x = 1\n'})
        with self.assertRaises(FactoryError) as stray:  # a file that is not the plan's own
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        with self.assertRaises(FactoryError) as lessons:  # the same for the lessons file
            plan.open_change(self.root, self.cfg, self.gh, 'lessons', out=lambda x: None)
        for what, e, command in (
            ('nothing', nothing, 'factory plan open'),
            ('stray', stray, 'factory plan open'),
            ('lessons', lessons, 'factory plan open-lessons'),
        ):
            with self.subTest(what):
                self.assertIn('`%s`' % command, str(e.exception))
        self.assertIn('Edit', str(nothing.exception))
        self.assertIn('docs/plan', str(nothing.exception))  # which files count
        self.assertIn('scripts/x.py', str(stray.exception))
        self.assertIn('put', str(stray.exception).lower())

    def test_a_second_plan_change_that_waits_says_what_to_do_and_the_command(self):
        self.project()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        write(self.root, {'docs/plan/requirement.md': '# Requirement two\n'})
        with self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('`factory plan open`', str(e.exception))
        self.assertIn('Your edits stay', str(e.exception))

    @needs_sockets
    def test_a_plan_can_be_opened_after_the_runner_has_run_in_the_project(self):
        self.project()
        write(self.root, {'.factory/halt': '', '.factory/merge-halt': '', '.factory/boxes/a/x': '1'})  # a dead run's
        with mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None):
            runner.loop(self.gh, self.cfg, self.root, once=True, out=lambda x: None, gate=no_gate)
        work = self.tmp / 'work'  # and a builder's first push through the relay, which makes its own repository
        sh('git', 'clone', '-q', str(self.tmp / 'origin.git'), str(work))
        (work / 'built.txt').write_text('built\n')
        sh('git', '-C', str(work), 'add', '.')
        sh('git', '-C', str(work), 'commit', '-qm', 'build')
        with relay.Relay(self.cfg, self.root, environ=RELAY_ENV, remote=str(self.tmp / 'origin.git')).open(
            5, 'builder', work
        ) as s:
            self.assertTrue(relay.call(s.path, {'op': 'push'})['ok'])
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        n, _ = plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(n, 1)

    def test_on_an_existing_project_each_old_status_document_gets_one_line_at_its_top(self):
        self.project(project='existing', page_issue=7, status_docs=['README.md', 'docs/old.md'])
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        git_(self.root, 'fetch', '-q', 'origin')
        for name in ('README.md', 'docs/old.md'):
            text = git_(self.root, 'show', 'origin/task/1.p:' + name)
            self.assertTrue(text.startswith(plan.POINTER), (name, text))
            self.assertIn('(issue #7)', text.splitlines()[0])
        # a second plan change leaves a document that already has the line alone
        git_(self.root, 'checkout', '-q', 'origin/task/1.p')
        self.assertEqual(plan.add_pointers(self.root, self.cfg, 'origin/task/1.p', plan.DEFAULTS['plan_paths']), [])

    def test_a_new_project_gets_no_pointer_line(self):
        self.project()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        git_(self.root, 'fetch', '-q', 'origin')
        self.assertFalse(git_(self.root, 'show', 'origin/task/1.p:README.md').startswith(plan.POINTER))


if __name__ == '__main__':
    unittest.main()


class FrozenDocuments(unittest.TestCase):
    """A plan may not change a document the owner froze: refused when it is opened and when it is checked."""

    project = PlanOpen.project

    def frozen_project(self):
        self.project(frozen_docs=['docs/program/PRD.md'])
        write(self.root, {'docs/program/PRD.md': "# The project's own document\n"})
        commit_all(self.root, 'its own document')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')

    def test_open_refuses_a_plan_that_changes_a_frozen_document_and_names_it(self):
        self.frozen_project()
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n', 'docs/program/PRD.md': '# Changed\n'})
        with self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('docs/program/PRD.md', str(e.exception))
        self.assertIn('you asked the factory never to touch', str(e.exception))
        self.assertEqual((self.gh.issues_, self.gh.created_prs), ({}, []))

    def test_check_refuses_it_too_and_a_plan_that_leaves_it_alone_passes_this_rule(self):
        self.frozen_project()
        ref = git_(self.root, 'rev-parse', 'HEAD').strip()
        self.assertEqual(plan.frozen_problems(self.root, ref, self.cfg), [])
        write(self.root, {'docs/program/PRD.md': '# Changed\n'})
        found = plan.check_cfg(self.root, ref, self.cfg)
        self.assertTrue(
            [x for x in found if x.startswith('docs/program/PRD.md:1: this is a document you asked the factory')], found
        )

    def test_a_rename_of_a_frozen_document_is_refused_by_the_check_and_by_open(self):
        self.project(frozen_docs=['docs/spec.md'])
        write(self.root, {'docs/spec.md': '# theirs\n'})
        commit_all(self.root, 'its own document')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        ref = git_(self.root, 'rev-parse', 'HEAD').strip()
        git_(self.root, 'mv', 'docs/spec.md', 'docs/old-spec.md')
        write(self.root, {'docs/plan/requirement.md': '# Requirement\n'})
        found = plan.check_cfg(self.root, ref, self.cfg)
        self.assertTrue([x for x in found if x.startswith('docs/spec.md:1: this is a document you asked')], found)
        with self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('docs/spec.md', str(e.exception))
