"""What the status page says about a card agrees with what the machine does: the attempts it prints are the attempts
the flow allows, and the checks it names as the machine's are those of the runner and the merge job, whoever writes the
page. Through the real page."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_page
import test_page_file
from reporting import pagesays

from repo_helpers import Project, manifest
from sfk import flow, page

CARD = test_page.CARD


class TheCardLine(unittest.TestCase):
    setUp = test_page.Page.setUp
    post = test_page.Page.post
    body = test_page.Page.body

    def line(self, state, head='c' * 40):
        self.cfg['spec_review'] = 'always'
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/spec'))
        self.gh.comment(1, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
        self.gh.open_pr(1, spec=True, head=head)
        self.gh.set_checks(head)
        return next(x for x in self.body().splitlines() if x.startswith('- #1 ') and '[spec]' in x)

    def test_the_attempts_include_the_other_familys_one_extra_run_the_flow_counts(self):
        state = {'spec_fails': 3, 'fails': 3, 'other_spec': True, 'other_build': True}
        self.assertIn('attempts spec 3/4, build 3/4', self.line(state))
        for side in ('spec', 'build'):  # and the flow agrees: another run is allowed after three of three
            self.assertEqual(flow.out_of_attempts(state, 1, self.cfg, side), '')

    def test_without_the_other_family_the_attempts_are_the_plain_ones(self):
        self.assertIn('attempts spec 3/3, build 0/3', self.line({'spec_fails': 3}))

    def test_the_runners_statuses_are_the_machines_whoever_writes_the_page(self):
        self.cfg['accounts'] = dict(self.cfg['accounts'], runner='the-runner', merger='the-merger')
        self.gh.me = 'someone-else'  # the page is written by a third account
        head = 'd' * 40
        self.assertEqual(page.checks_class(self.gh, self.cfg, head), 'none')
        self.gh.post_status(head, 'factory/test', 'success', 'passed', creator='the-runner')
        self.assertEqual(page.checks_class(self.gh, self.cfg, head), 'machine')

    def test_the_account_that_writes_the_page_is_not_believed_unless_it_is_a_named_maker(self):
        self.cfg['accounts'] = dict(self.cfg['accounts'], runner='the-runner', merger='the-merger')
        self.gh.me = 'someone-else'
        head = 'f' * 40
        self.gh.post_status(head, 'factory/test', 'success', 'passed', creator='someone-else')
        self.assertEqual(page.checks_class(self.gh, self.cfg, head), 'none')

    def test_a_status_by_a_stranger_counts_for_nothing(self):
        self.cfg['accounts'] = dict(self.cfg['accounts'], runner='the-runner', merger='the-merger')
        head = 'e' * 40
        self.gh.post_status(head, 'factory/test', 'success', 'passed', creator='a-stranger')
        self.assertEqual(page.checks_class(self.gh, self.cfg, head), 'none')


class TheOwnersLeftOutOfTheOwnersFile(unittest.TestCase):
    setUp = test_page.Page.setUp
    post = test_page.Page.post
    body = test_page.Page.body

    def test_a_typed_owner_github_does_not_vouch_for_is_named_on_the_page(self):
        self.cfg['owners'] = ['a-stranger']
        self.gh.api = lambda path, paginate=False, ok404=False, **k: [] if 'collaborators' in path else {}
        self.gh.repo = 'acme/widgets'
        self.assertIn('a-stranger is not an account I can vouch for', self.body())

    def test_no_line_when_every_owner_is_vouched_for(self):
        self.cfg['owners'] = ['the-owner']
        self.gh.api = lambda path, paginate=False, ok404=False, **k: (
            [{'login': 'the-owner', 'permissions': {'push': True}}] if 'collaborators' in path else {}
        )
        self.gh.repo = 'acme/widgets'
        self.assertNotIn('I can vouch for', self.body())


class ThePlanCheckTheRunnerRefuses(unittest.TestCase):
    setUp = test_page.Page.setUp
    post = test_page.Page.post
    body = test_page.Page.body

    def one_family(self, two):
        self.cfg['chat_family'] = 'claude'
        self.cfg['require_two_families'] = two
        for side in ('primary', 'secondary'):
            self.cfg['models'][side] = dict(self.cfg['models'][side], family='claude')

    def test_a_check_the_runner_will_not_start_is_said_on_the_page(self):
        self.one_family(True)
        body = self.body()
        self.assertIn("The plan's check is held: the plan was written by claude and its critique and check", body)
        self.assertIn('No plan is checked, so none can be approved', body)

    def test_a_check_that_may_run_is_not_said(self):
        self.one_family(False)  # one family on both sides, allowed by the owner
        self.assertNotIn("The plan's check is held", self.body())

    def test_the_runner_and_the_page_ask_the_same_function(self):
        from sfk import setupstops

        cfg = dict(self.cfg, chat_family='claude', require_two_families=True)
        said = setupstops.plan_check_stop(cfg, 'claude')
        self.assertEqual(said, setupstops.family_check('claude', 'claude', False))
        self.assertIsNone(setupstops.plan_check_stop(dict(cfg, require_two_families=False), 'claude'))
        self.assertIsNone(setupstops.plan_check_stop(cfg, 'gpt'))


if __name__ == '__main__':
    unittest.main()


class ARefusedPlanShowsItsReason(unittest.TestCase):
    """The page says "as that line says" and now prints the line: the question the plan check refused it for."""

    def setUp(self):
        import test_plan_items

        self.addCleanup(__import__('unittest.mock', fromlist=['x']).patch.stopall)
        self.c = test_plan_items.PlanItems(
            'test_a_clean_plan_is_offered_as_plan_n_with_its_head_and_a_record_for_that_offer_lands_it'
        )
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)

    def row(self, files):
        c = self.c
        c.gh.perms['runner-person'] = 'admin'
        c.gh.add_issue(1, __import__('test_plan_items').CARD, labels=('factory', 'plan'), title='Plan: PRD')
        pr = c.p.pr('1.p', dict(c.tm.PlanAndLessonsPRs.PLAN, **files))
        for ctx in ('factory/scan', 'factory/test'):
            c.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        c.p.run()  # the machine's grade of the plan: it is refused
        body, data = page.compute(c.p.root, c.p.cfg(), c.machine, {'failing': [], 'ok': True})
        self.body = body
        return next(r for r in data['cards'] if r['n'] == 1)

    def test_an_open_question_the_plan_was_refused_for_is_on_the_page(self):
        text = self.c.tm.PlanAndLessonsPRs.PLAN['docs/plan/requirement.md'].replace('None.', 'Who pays for the export?')
        row = self.row({'docs/plan/requirement.md': text})
        self.assertIn('The check of the plan failed', row['blocker'])
        self.assertIn(
            'plan check: docs/plan/requirement.md:15: open question: Who pays for the export?', row['blocker']
        )
        self.assertIn('open question: Who pays for the export?', self.body)  # and on the page itself, not withheld
        self.assertNotIn('#1 main', row['blocker'])  # without the merge job's own framing
        self.assertNotIn('the grade failed', row['blocker'])  # not the empty stand-in

    def test_a_refusal_with_no_failing_line_still_shows_what_the_merge_job_said(self):
        row = self.row({'docs/plan/wave-1.json': '{"tasks": "bad"}'})
        self.assertIn('The check of the plan failed', row['blocker'])
        self.assertNotIn('the grade failed', row['blocker'])


class AParkedChoiceIsOfferedOnlyOnceTheCardIsParked(unittest.TestCase):
    """A press is on the card's recorded state. Before the runner has parked a card, the state it will have is not
    known, so the page offers nothing to press (a press on the old state would silently do nothing)."""

    setUp = test_page_file.Files.setUp
    items = test_page_file.Files.items

    def ladder_end(self, state):
        from sfk import runner

        for path, text in manifest('1', ['src/**'], 'test -f src/x').items():
            test_page.commit(self.root, path, text if isinstance(text, str) else json.dumps(text), 1_700_000_001)
        self.gh.add_issue(1, test_page_file.CARD, labels=('factory', 'stage/build'), title='At the end of the ladder')
        self.gh.say(1, self.gh.me, runner.state_body(state))
        head = 'c' * 40
        self.gh.open_pr(1, head=head)
        self.gh.post_status(head, 'factory/scan', 'success', 'ok')
        self.gh.post_status(head, 'factory/test', 'failure', 'tests fail')
        return self.items()

    def test_before_the_runner_parks_it_the_card_is_not_offered_for_a_press(self):
        data, got = self.ladder_end({'fails': 4, 'other_build': True, 'recut_used': True})
        self.assertEqual(got, {})  # the flow would park it, but its state does not say so yet
        row = next(c for c in data['cards'] if c['n'] == 1)
        self.assertNotIn('version', row)

    def test_once_parked_the_same_card_is_offered_by_its_parked_state(self):
        state = {'fails': 4, 'other_build': True, 'recut_used': True, 'parked': 'build', 'parked_from': 'build'}
        _, got = self.ladder_end(state)
        self.assertEqual(got['card/1']['values'], ['drop', 'simpler', 'more'])
        self.assertTrue(got['card/1']['version'].startswith('state:'))


class LoosenedProtectionIsSaidOnThePage(unittest.TestCase):
    """The merge job holds a ready change back when main's protection is incomplete and says so only in a status on its
    pull request: the page says it too, instead of a change that waits for an approval that was given."""

    def setUp(self):
        from test_mergejob import FEATURE

        self.p = Project({}, files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def roadblocks(self):
        body, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, test_page.CLEAN)
        return body, data

    def test_a_ready_change_held_back_by_main_protection_is_a_roadblock_in_plain_words(self):
        self.p.gh.protected = False
        lines, _ = self.p.run()
        self.assertIn('main protection is incomplete', lines[0])
        body, _ = self.roadblocks()
        self.assertIn("Changes that are ready to land are held back: main's protection on GitHub is incomplete", body)
        self.assertIn('main is not protected', body)
        self.assertIn('Ask whoever administers GitHub to run protect --apply', body)

    def test_with_the_protection_restored_the_same_change_lands_and_the_page_says_nothing(self):
        self.p.gh.protected = False
        self.p.run()
        self.p.gh.protected = True
        lines, _ = self.p.run()
        self.assertIn('merged', lines[0])  # the same approval, no new press
        self.assertNotIn('protection on GitHub is incomplete', self.roadblocks()[0])

    def test_any_other_wait_of_the_merge_job_is_not_a_protection_roadblock(self):
        self.p.gh.post_status(
            self.pr['head']['sha'], 'factory/merge', 'pending', 'waiting for approvals', creator='bot-merge'
        )
        self.assertNotIn('protection on GitHub is incomplete', self.roadblocks()[0])

    def test_a_project_that_does_not_land_through_the_job_has_no_such_line(self):
        self.p.gh.protected = False
        self.p.run()
        cfg = dict(self.p.cfg(), merge_mode='person')
        body, _ = page.compute(self.p.root, cfg, self.p.gh, test_page.CLEAN)
        self.assertNotIn('protection on GitHub is incomplete', body)


class TheProtectionRoadblockReadsABoundedNumberOfChanges(unittest.TestCase):
    """Busy projects have many open pull requests: only the newest are asked for their merge status, and the page says
    when the list was cut."""

    class Gh:
        def __init__(self, count, held):
            self.prs = [{'number': n, 'head': {'sha': '%040d' % n}} for n in range(1, count + 1)]
            self.held, self.asked = held, []

        def open_prs(self):
            return list(self.prs)

        def statuses(self, sha):
            self.asked.append(sha)
            held = int(sha) in self.held
            who = {'login': 'bot-merge'}
            return [
                {'context': 'factory/merge', 'creator': who, 'description': 'main protection: main is not protected'}
            ] * held

    def notes(self, count, held):
        gh, cfg = self.Gh(count, held), dict(test_page.CFG if hasattr(test_page, 'CFG') else {}, merge_mode='job')
        cfg['accounts'] = {'merger': 'bot-merge', 'runner': 'runner-person'}
        cfg.setdefault('main', 'main')
        return page.protection_notes(gh, cfg), gh

    def test_only_the_newest_are_asked_and_the_cut_is_said(self):
        got, gh = self.notes(30, {28})
        self.assertEqual(len(gh.asked), pagesays.PROTECTION_LOOKS)
        self.assertEqual(gh.asked[0], '%040d' % 30)  # newest first
        self.assertIn('protection on GitHub is incomplete (main is not protected)', got[0])
        self.assertIn('the newest 20 of 30 open changes were looked at', got[0])

    def test_a_held_change_beyond_the_newest_is_not_found_and_nothing_is_claimed(self):
        got, gh = self.notes(30, {3})
        self.assertEqual(got, [])
        self.assertEqual(len(gh.asked), pagesays.PROTECTION_LOOKS)

    def test_a_short_list_is_read_whole_and_says_nothing_of_a_cut(self):
        got, gh = self.notes(5, {2})
        self.assertEqual(len(gh.asked), 5)
        self.assertNotIn('looked at', got[0])
