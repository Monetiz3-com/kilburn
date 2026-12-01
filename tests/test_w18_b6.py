"""Adoption and marks, each line through the real path on both ways the checks run."""

import os
import unittest
from unittest import mock  # noqa: F401  (used by the cases below)

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt

from sfk import mergejob

TOKEN = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
OTHER = 'ghp_' + 'Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4J3i2'


class MachinePass(unittest.TestCase):
    """The helpers of the machine pass on a project being adopted (test_adopt.Machine has them with its own cases)."""

    __test__ = False

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.Project, self.FEATURE = Project, FEATURE
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def machine(self, p):
        for pr in p.gh.open_prs():
            if adopt.created_by_factory(pr, p.cfg(), p.gh.login()):
                for ctx in ('factory/scan', 'factory/test'):
                    if not p.gh.status_of(pr['head']['sha'], ctx):
                        p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        out = []
        return mergejob.machine_once(p.gh, p.cfg(), p.root, out=out.append), out

    def observing(self, **extra):
        p = self.Project(
            dict({'test_cmd': 'true', 'page_issue': 7, 'adoption': 'observe'}, **extra), files=self.FEATURE
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p


class W18Line8ASecretInAnObservedChangeIsNeverSaidToPass(MachinePass):
    __test__ = True

    def test_on_both_paths_the_page_and_the_status_name_the_secret_and_never_say_passed(self):
        from sfk import page

        for where in ('runner', 'machine'):
            with self.subTest(checks_on=where):
                p = self.observing(checks_on=where)
                pr = p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % TOKEN})
                p.gh.review(pr, 'bot-review', 'APPROVED')
                self.machine(p)
                status = p.gh.status_of(pr['head']['sha'], 'factory/observe')
                self.assertEqual(status['state'], 'failure')
                self.assertIn('privacy scan', status['description'])
                self.assertNotIn('would have passed', status['description'])
                self.assertNotIn(TOKEN, status['description'])
                said = ' '.join(c if isinstance(c, str) else str(c) for c in p.gh.comments_.get(pr['number'], []))
                self.assertNotIn(TOKEN, said)
                _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
                self.assertIn('looks like a secret', data['notes'][0])

    def test_a_secret_in_a_change_that_is_only_refused_is_named_too(self):
        for where in ('runner', 'machine'):
            with self.subTest(checks_on=where):
                p = self.observing(checks_on=where)
                files = {'src/feature.txt': 'done\n', 'docs/outside/x.txt': 'token = %s\n' % TOKEN}
                pr = p.pr('T1', files)  # out of the task's scope: refused
                p.gh.review(pr, 'bot-review', 'APPROVED')
                self.machine(p)
                said = p.gh.status_of(pr['head']['sha'], 'factory/observe')['description']
                self.assertIn('privacy scan', said)
                self.assertNotIn(TOKEN, said)

    def test_a_secret_in_a_change_whose_description_has_no_task_line_is_named_too(self):
        for where in ('runner', 'machine'):
            with self.subTest(checks_on=where):
                p = self.observing(checks_on=where)
                files = {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % TOKEN}
                pr = p.pr('T1', files, body='Change.\n\nUnproven: nothing.\n')  # the metadata refusal path
                p.gh.review(pr, 'bot-review', 'APPROVED')
                self.machine(p)
                said = p.gh.status_of(pr['head']['sha'], 'factory/observe')['description']
                self.assertIn('privacy scan', said)
                self.assertNotIn(TOKEN, said)

    def test_a_secret_is_named_even_when_the_grade_failed_for_another_reason(self):
        p = self.observing()
        pr = p.pr('T1', {'src/other.txt': 'no feature file\n', 'src/config.txt': 'token = %s\n' % TOKEN})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        self.assertIn('privacy scan', p.gh.status_of(pr['head']['sha'], 'factory/observe')['description'])


class W18Line28OneFailingChangeGetsOneCommentWhileMainMoves(MachinePass):
    __test__ = True

    def said(self, p, pr):
        return [c for c in p.gh.comments_.get(pr['number'], []) if 'would have failed' in str(c)]

    def test_main_moving_does_not_repeat_the_same_comment_on_either_path(self):
        for where in ('runner', 'machine'):
            with self.subTest(checks_on=where):
                p = self.observing(checks_on=where)
                pr = p.pr('T1', {'src/other.txt': 'no feature file, so its accept fails\n'})
                p.gh.review(pr, 'bot-review', 'APPROVED')
                for i in range(4):
                    self.machine(p)
                    p.main_commit('old process lands %d' % i, {'other/%d.txt' % i: 'x\n'})
                self.assertEqual(len(self.said(p, pr)), 1, self.said(p, pr))
                status = p.gh.status_of(pr['head']['sha'], 'factory/observe')
                self.assertTrue(status['description'].startswith('would have failed'))

    def test_a_different_reason_is_said_again(self):
        p = self.observing()
        pr = p.pr('T1', {'src/other.txt': 'no feature file\n'})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        p.main_commit('main fixes the feature', {'src/feature.txt': 'done\n'})
        self.machine(p)  # now it would pass: a pass is said by its status, the failure comes back as a new comment
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/observe')['state'], 'success')
        p.main_commit('main breaks it again', {'src/feature.txt': None})
        self.machine(p)
        self.assertGreaterEqual(len(self.said(p, pr)), 1)


class W18Line22TheCommonLabelIdiomsOfAnOldQueueAreFound(unittest.TestCase):
    IDIOMS = (
        "github.event.label.name == 'ship-it'",
        "github.event.label.name=='ship-it'",
        'github.event.label.name == "ship-it"',
        "'ship-it' == github.event.label.name",
        "contains(github.event.pull_request.labels.*.name, 'ship-it')",
        "github.event.label == 'ship-it'",
    )

    def setUp(self):
        from test_attacks_adopt import WORKFLOW
        from test_attacks_adopt import AD4NothingAsksTheOwnerToEditAFile as Harness

        self.Harness, self.WORKFLOW = Harness, WORKFLOW

    def test_set_up_finds_the_label_and_writes_it_whichever_way_the_workflow_names_it(self):
        for idiom in self.IDIOMS:
            with self.subTest(idiom=idiom):
                case = self.Harness('run_set_up')
                case.setUp()
                case.project()
                wf = case.root / '.github' / 'workflows' / 'merge-queue.yml'
                wf.write_text(
                    self.WORKFLOW.replace("contains(github.event.pull_request.labels.*.name, 'ready-to-land')", idiom)
                )
                cfg, said = case.run_set_up()
                self.assertEqual(cfg['old_queue_label'], 'ship-it')
                self.assertIn('ship-it', said)


class W18Line25AnApprovedChangeTheOldQueueMergedWhileObservingIsNotCalledUnapproved(MachinePass):
    __test__ = True

    def old_queue_merges(self, p, pr):
        p.gh.protected = False  # the old queue merges under its own protection, not the factory's
        p.gh.merge_pr(pr['number'], pr['head']['sha'], 'Merged by the old queue', 'no task line here')
        p.gh.stored(pr['number'])['merged_by'] = {'login': 'an-old-queue-bot'}

    def items(self, p):
        from sfk import page

        data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[1]
        return [i for i in data['waiting'] if i['item'].startswith('merged/')]

    def test_a_change_the_factory_saw_approved_on_that_version_is_no_item_in_either_path(self):
        for where in ('runner', 'machine'):
            with self.subTest(checks_on=where):
                p = self.observing(checks_on=where, lander='old')
                pr = p.pr('T1', {'src/feature.txt': 'done\n'})
                p.gh.review(pr, 'bot-review', 'APPROVED')
                self.machine(p)  # observing: the approved change is said to be ready, and nothing lands
                self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/merge')['description'][:5], 'ready')
                self.old_queue_merges(p, pr)
                self.machine(p)
                self.assertEqual(self.items(p), [])

    def test_a_change_nobody_approved_is_still_an_item(self):
        p = self.observing(lander='old')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for ctx in ('factory/scan', 'factory/test'):  # the runner's checks ran; the machine never judged the version
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate', creator=p.cfg()['accounts']['runner'])
        self.old_queue_merges(p, pr)
        self.machine(p)
        (item,) = self.items(p)
        self.assertIn('without the factory', item['title'] + item['sentence'])


class W18Line26AWithdrawnApprovalIsNoLongerCountedAsReady(unittest.TestCase):
    def test_the_page_stops_counting_the_change_in_both_modes_once_the_approval_is_dismissed(self):
        from test_w14_adopt import AD11TheFactorysOwnFilesLandDuringAdoption as Harness

        from sfk import page

        for adoption in ('observe', ''):
            with self.subTest(adoption=adoption or 'enforce'):
                case = Harness('setUp')
                case.setUp()
                self.addCleanup(mock.patch.stopall)
                p, _ = case.adopting(adoption=adoption, old_queue_label='ready-to-merge')
                pr = case.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
                p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
                p.gh.review(pr, 'the-owner', 'APPROVED', '')
                p.run()

                def said(p=p):
                    first = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[1]['first']
                    return [x for x in first if 'approved change' in x and 'ready' in x]

                self.assertEqual(len(said()), 1, said())
                p.gh.dismiss_reviews(pr['number'], 'the owner withdrew the approval')
                p.run()
                self.assertEqual(said(), [])


class W18Line27HandledBelongsToOneSecretOnOneVersion(MachinePass):
    __test__ = True

    def items(self, p):
        from sfk import page

        data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[1]
        return [i for i in data['waiting'] if i['item'].startswith('finding/')]

    def test_a_later_head_with_another_secret_raises_an_item_after_the_first_was_handled(self):
        from adoption import adopt

        p = self.observing(checks_on='machine')
        pr = p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % TOKEN})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        (first,) = self.items(p)
        adopt.mark_handled(p.gh, p.cfg(), p.root, first['item'].split('/', 1)[1])  # what the owner's press does
        self.machine(p)
        self.assertEqual(self.items(p), [])
        (p.root / '.factory' / 'page.json').unlink(missing_ok=True)  # the page the pass wrote is not part of a push
        pr['head']['sha'] = p.branch('task/T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % OTHER})
        self.machine(p)
        (second,) = self.items(p)
        self.assertNotEqual(second['item'], first['item'])
        self.assertNotEqual(second['version'], first['version'])

    def test_the_same_version_stays_handled(self):
        from adoption import adopt

        p = self.observing(checks_on='machine')
        pr = p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % TOKEN})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        (first,) = self.items(p)
        adopt.mark_handled(p.gh, p.cfg(), p.root, first['item'].split('/', 1)[1])
        for _ in range(2):
            self.machine(p)
        self.assertEqual(self.items(p), [])


class W18Line26Round2(MachinePass):
    __test__ = True

    def said(self, p):
        from sfk import page

        first = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[1]['first']
        return [x for x in first if 'approved change' in x and 'ready' in x]

    def test_in_observe_an_approval_given_again_after_it_was_withdrawn_is_counted_again(self):
        from test_w14_adopt import AD11TheFactorysOwnFilesLandDuringAdoption as Harness

        case = Harness('setUp')
        case.setUp()
        p, _ = case.adopting(adoption='observe', old_queue_label='ready-to-merge')
        pr = case.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))

        def approve():
            p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
            p.gh.review(pr, 'the-owner', 'APPROVED', '')

        approve()
        p.run()
        self.assertEqual(len(self.said(p)), 1)
        p.gh.dismiss_reviews(pr['number'], 'withdrawn')
        p.run()
        self.assertEqual(self.said(p), [])
        approve()
        for _ in range(2):
            p.run()
        self.assertEqual(len(self.said(p)), 1)

    def test_an_approval_that_goes_away_while_the_job_grades_retracts_the_ready_mark_too(self):
        from test_w14_adopt import AD11TheFactorysOwnFilesLandDuringAdoption as Harness

        from sfk import mergejob

        case = Harness('setUp')
        case.setUp()
        p, _ = case.adopting(adoption='', lander='factory')
        pr = case.opened(p, p.pr('1', {'src/feature.txt': 'done\n'}))
        p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: build_checker\nthe tests pass')
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        head = pr['head']['sha']
        p.gh.post_status(head, 'factory/merge', 'pending', 'ready; lands after the cut-over', creator='bot-merge')
        calls = []

        def goes_away(*a, **k):
            calls.append(1)
            return [] if len(calls) < 3 else ['an approval']  # met twice, gone before merging

        with mock.patch.object(mergejob, 'lacking', goes_away):
            lines = p.run()[0]
        self.assertTrue(any('an approval went away' in x for x in lines), lines)
        self.assertTrue(
            mergejob.my_status(p.gh, head, mergejob.MERGE, 'bot-merge')['description'].startswith('waiting')
        )


if __name__ == '__main__':
    unittest.main()
