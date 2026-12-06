"""What GitHub does that an in-memory one never would (tests/fake.py `fail`, `lag`): a 5xx, a 429, a 404 that is gone a
moment later, a reply lost AFTER the change was made. The kit is driven through each where a half-done action matters
most, by the real machine pass or the runner's tick."""

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
from _paths import slow

import test_page
import test_plan_card
import test_queue
import test_runner
import test_w14_records_reach_machine
import test_wizard
from adoption import adopt
from onboarding import publish, wizard
from test_mergejob import FEATURE

from fake import CFG, REQ_MIN, FakeGitHub
from repo_helpers import Project, write
from sfk import agents, github, mergejob, page, plan, runner
from sfk.common import FactoryError, config_problems

PLAIN_COPY = 'cp "$1"/*.json "$2"/'  # the plain copy of the old form: safe now, the second argument is a fresh folder


class TheLandingWhenTheReplyIsLost(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def test_a_merge_that_happened_with_a_lost_reply_is_landed_not_refused_and_never_merged_twice(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway', after=True)  # GitHub merged it; the reply never came
        checked = []
        real = mergejob.tree_problem
        with mock.patch.object(mergejob, 'tree_problem', lambda *a: checked.append(a[2]) or real(*a)):
            lines, _ = self.p.run()
        self.assertIn('merged: Task: T1', lines[0])  # not "merge refused by GitHub"
        self.assertEqual(len(self.p.gh.merges), 1)
        self.assertEqual(len(checked), 1)  # what reached main was compared with what was graded, as after any merge
        self.assertTrue(checked[0])
        self.assertEqual(self.p.run()[0], [])  # the next pass has nothing open to do: it never merges a second time
        self.assertEqual(len(self.p.gh.merges), 1)

    def test_a_merge_that_did_not_happen_is_still_refused_with_its_reason(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway')  # before: nothing happened
        lines, _ = self.p.run()
        self.assertIn('merge not confirmed: GitHub answered the merge with an error (HTTP 502', lines[0])
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('merged: Task: T1', self.p.run()[0][0])  # and the next pass lands it, once
        self.assertEqual(len(self.p.gh.merges), 1)


class TheMachinePassWhenOneCallFails(unittest.TestCase):
    """One failed read or write is one error line for that change: nothing is merged, nothing is taken back that was
    not meant to be, and the next pass lands it once."""

    def setUp(self):
        self.p = Project(files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def failures(self):
        return [s for s in self.p.gh.statuses_.get(self.pr['head']['sha'], []) if s['state'] == 'failure']

    def test_each_failed_call_is_one_error_line_then_the_next_pass_lands_it_once(self):
        for method, kw in (
            ('post_status', dict(skip=2)),  # a status write that fails before it is made
            ('post_status', dict(skip=2, after=True)),  # and one whose reply is lost after it was made
            ('reviews', {}),
            ('statuses', dict(error='HTTP 403 API rate limit exceeded')),
            (
                'post_status',
                dict(skip=2, error='HTTP 422 Validation Failed: the maximum number of statuses for this SHA'),
            ),
        ):
            with self.subTest(method=method, **kw):
                self.setUp()
                self.p.gh.fail(method, **dict({'error': 'HTTP 502 Bad Gateway'}, **kw))
                first = self.p.run()[0]
                self.assertIn('#1 error: FactoryError', first[0])
                self.assertEqual((self.p.gh.merges, self.failures()), ([], []))  # nothing merged, nothing taken back
                self.assertIn('merged: Task: T1', self.p.run()[0][0])
                self.assertEqual(len(self.p.gh.merges), 1)
                self.assertEqual(self.p.run()[0], [])

    def test_a_failed_listing_of_the_open_pull_requests_stops_the_pass_and_the_next_one_goes_on(self):
        self.p.gh.fail('open_prs', 'HTTP 502 Bad Gateway', skip=1)  # the test's own gate read goes through first
        with self.assertRaises(FactoryError):
            self.p.run()
        self.assertEqual(self.p.gh.merges, [])
        self.assertIn('merged: Task: T1', self.p.run()[0][0])


class TheRunnerWhenAWriteFails(unittest.TestCase):
    def tick(self, gh, **fault):
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        gh.land_spec(1)
        gh.fail('comment', 'HTTP 502 Bad Gateway', when=lambda n, body: 'attempt' in body, **fault)
        w, root = test_runner.World(gh), __import__('pathlib').Path(tempfile.mkdtemp())
        out = []
        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['src/**']}),
        ):
            for _ in range(2):
                out += runner.tick(gh, copy.deepcopy(CFG), root, launch=w.launch, gate=test_runner.no_gate)
        return out, w

    def test_a_failed_write_of_the_attempt_is_a_retry_not_a_record_that_was_removed(self):
        for fault in ({}, {'after': True}):  # not made, and made with the reply lost
            with self.subTest(**fault):
                out, w = self.tick(FakeGitHub(), **fault)
                self.assertIn('the runner could not start builder', out[0])  # no attempt is counted for it
                self.assertNotIn('record was removed', ' '.join(out))  # the card is not handed to a person
                self.assertEqual(w.ran, ['builder'])  # the second tick starts it


@slow
class EveryPointBetweenGradedAndLanded(unittest.TestCase):
    """A write that fails, or whose reply is lost, at each point of a landing: the next passes find the true state from
    GitHub. One merge, the change merged, and never a landed mark for a change that is not."""

    def test_each_write_failing_or_losing_its_reply_ends_in_one_landing(self):
        bad = []
        for method in ('post_status', 'approve_pr', 'merge_pr', 'add_labels', 'comment'):
            for after in (False, True):
                for skip in range(0, 6):
                    p = Project(files=FEATURE)
                    pr = p.pr('T1', {'src/feature.txt': 'done\n'})
                    p.gh.fail(method, 'HTTP 502 Bad Gateway', after=after, skip=skip)
                    for _ in range(4):
                        try:
                            p.run()
                        except FactoryError:
                            pass  # a pass that fails as a whole is still followed by the next
                        marks = [(s['context'], s['state']) for s in p.gh.statuses_.get(pr['head']['sha'], [])]
                        landed_mark = ('factory/merge', 'success') in marks
                        if landed_mark and p.gh.pr(pr['number'])['merged_at'] is None:
                            bad.append((method, after, skip, 'a landed mark for a change that is not merged'))
                    if len(p.gh.merges) != 1 or p.gh.pr(pr['number'])['merged_at'] is None:
                        bad.append((method, after, skip, 'merges', len(p.gh.merges)))
        self.assertEqual(bad, [])


class TheStatusPageWhenItsEditFails(unittest.TestCase):
    setUp = test_page.Page.setUp

    def test_a_failed_edit_is_one_error_and_the_next_post_writes_the_page_whether_or_not_the_first_was_made(self):
        for fault in ({}, {'after': True}):
            with self.subTest(**fault):
                self.setUp()
                self.gh.fail('set_issue_body', 'HTTP 502 Bad Gateway', **fault)
                with self.assertRaises(FactoryError):
                    page.post(self.root, self.cfg, self.gh, out=lambda *_: None, readings=test_page.CLEAN)
                page.post(self.root, self.cfg, self.gh, out=lambda *_: None, readings=test_page.CLEAN)
                self.assertIn('Written from the latest version of main', self.gh.issues_[test_page.PAGE]['body'])
                self.assertEqual(
                    len([i for i in self.gh.issues_.values() if 'factory-page' in str(i.get('labels'))]), 1
                )


class TheOwnersRecordsThatCannotBeReadWhole(unittest.TestCase):
    """The owner's press reaches the machine by a copy command. An approval is never taken as given when it was not
    read whole, never lost silently when it was given, and never applied twice."""

    def setUp(self):
        self.base = test_w14_records_reach_machine.RecordsReachTheMachine(
            'test_a_press_in_the_cloud_store_lands_the_change_through_the_command_from_config'
        )
        self.base.setUp()

    def page_body(self, p):  # the page the machine pass itself wrote
        return p.gh.issues_[7]['body']

    def machine(self, p, passes=1):
        said = []
        for _ in range(passes):  # a changed main sends the change back for its grade once: more than one pass
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=said.append)
        return said

    def first_then(self, first, then):
        """A copy command that does `first` until the test calls `fixed()`, and `then` after."""
        self.flag = self.base.tmp / 'fixed'
        return self.base.pull('if [ -f %s ]; then %s; else %s; fi' % (self.flag, then, first))

    def fixed(self):
        self.flag.touch()

    def test_a_copy_that_fails_lands_nothing_says_so_on_the_page_and_the_next_pass_lands_it_once(self):
        b = self.base
        p = b.project([self.first_then('echo cloud unreachable >&2; exit 4', PLAIN_COPY), str(b.cloud), '{store}'])
        self.machine(p)
        self.assertEqual(p.gh.merges, [])  # an approval that was not read does not count
        self.assertIn("The owner's approval records could not be read", self.page_body(p))
        self.fixed()  # the command works now
        said = self.machine(p)
        self.assertEqual(len(p.gh.merges), 1, (said, self.page_body(p)))  # landed, once
        self.assertNotIn("The owner's approval records could not be read", self.page_body(p))
        self.machine(p)
        self.assertEqual(len(p.gh.merges), 1)

    def test_a_file_left_out_of_the_store_is_said_on_the_page_and_the_whole_record_still_lands(self):
        b = self.base
        (b.cloud / 'junk.json').write_text('not a record\n')
        p = b.project([b.pull(PLAIN_COPY), str(b.cloud), '{store}'])
        self.machine(p)
        self.assertEqual(len(p.gh.merges), 1)  # the owner's whole record is not held up by the junk beside it
        self.assertIn('1 files in the cloud store are not whole approval records and are ignored.', self.page_body(p))

    def test_a_record_that_arrives_cut_short_or_garbled_is_not_an_approval_and_the_whole_one_is(self):
        b = self.base
        cut = 'for f in "$1"/*.json; do head -c 40 "$f" > "$2"/$(basename "$f"); done'
        p = b.project([self.first_then(cut, 'rm -f "$2"/*.json; cp "$1"/*.json "$2"/'), str(b.cloud), '{store}'])
        self.machine(p)
        self.assertEqual(p.gh.merges, [])
        self.fixed()
        self.machine(p)
        self.assertEqual(len(p.gh.merges), 1)

    def test_a_copy_that_brings_nothing_yet_waits_and_a_later_one_lands_it(self):
        b = self.base
        p = b.project([self.first_then('exit 0', PLAIN_COPY), str(b.cloud), '{store}'])  # the cloud is behind
        self.machine(p)
        self.assertEqual(p.gh.merges, [])
        self.fixed()
        said = self.machine(p)
        self.assertEqual(len(p.gh.merges), 1, (said, self.page_body(p)))


class ARepositoryNameGitHubCannotHave(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def test_set_up_and_the_settings_refuse_a_name_with_a_space_instead_of_failing_at_the_first_call(self):
        for name in ('acme/wid gets', 'acme/wid/gets', 'acme /widgets', 'acme/', 'acme/w\u00eddgets'):
            with self.assertRaisesRegex(FactoryError, 'owner/name'):
                wizard.run(self.root, out=lambda *_: None, answers=dict(test_wizard.ANSWERS, repo=name), env={})
            self.assertTrue(any('owner/name' in x for x in config_problems(dict(CFG, repo=name))), name)
        self.assertFalse([x for x in config_problems(dict(CFG, repo='acme/my-repo_2.0')) if 'owner/name' in x])


class AReadThatIsBehindAWrite(unittest.TestCase):
    def test_a_listing_still_showing_a_landed_change_as_open_does_not_merge_it_again(self):
        p = Project(files=FEATURE)
        p.pr('T1', {'src/feature.txt': 'done\n'})
        self.assertIn('merged: Task: T1', p.run()[0][0])
        p.gh.lag('open_prs', 1, answer=[dict(x, state='open') for x in p.gh.prs])  # a listing from before the merge
        lines = p.run(gates='')[0]
        self.assertIn('already landed', lines[0])
        self.assertEqual(len(p.gh.merges), 1)


class AListingBehindTheCardsJustOpened(unittest.TestCase):
    def test_the_queue_does_not_open_a_task_again_when_the_listing_has_not_caught_up(self):
        q = test_queue.Queue('setUp')
        q.setUp()
        q.run_queue()
        self.assertEqual(q.open_cards(), [(1, 'w1/a'), (2, 'w1/b')])
        q.gh.lag('issues_all', calls=1, answer=[])  # GitHub's listing is still behind the two cards just made
        q.run_queue()
        self.assertEqual(q.open_cards(), [(1, 'w1/a'), (2, 'w1/b')])  # not (3, 'w1/a'), (4, 'w1/b')


CHILD = """
import json, sys
sys.path.insert(0, %r)
sys.path.insert(0, %r)
import _paths
import gh_shapes
from fake import CFG, FakeGitHub
from sfk import queue
STATE = sys.argv[2]


class SharedGitHub(FakeGitHub):  # one GitHub for every process: a file; and its listing is always behind
    def load(self):
        try:
            return json.load(open(STATE))
        except OSError:
            return {}

    @gh_shapes.read
    def issues_all(self, label):
        return []

    @gh_shapes.read
    def issues(self, label):
        return []

    @gh_shapes.read
    def issue(self, n):
        return self.load()[str(n)]

    def create_issue(self, title, body, labels=()):
        st = self.load()
        n = len(st) + 1
        labelled = [{'name': x} for x in labels]
        st[str(n)] = {'number': n, 'title': title, 'body': body, 'state': 'open', 'labels': labelled}
        json.dump(st, open(STATE, 'w'))
        return {'number': n}


import copy
cfg = copy.deepcopy(CFG); cfg['parallel'] = 2
queue.run(sys.argv[1], cfg, SharedGitHub(), out=lambda *_: None)
"""


class TwoProcessesBehindTheSameListing(unittest.TestCase):
    """`factory queue` by hand and the machine's queue pass are two processes: what one opened, the other knows."""

    def setUp(self):
        self.q = test_queue.Queue('setUp')
        self.q.setUp()
        self.state = Path(tempfile.mkdtemp()) / 'github.json'
        here = Path(__file__).resolve().parent
        self.script = CHILD % (str(here), str(here.parent / 'scripts'))

    def process(self):
        return subprocess.Popen([sys.executable, '-c', self.script, str(self.q.root), str(self.state)])

    def cards(self):
        keys = [c['body'].split('Wave task:')[1].split()[0] for c in json.loads(self.state.read_text()).values()]
        return sorted(keys)

    def test_a_second_process_after_the_first_does_not_open_the_same_tasks_again(self):
        self.assertEqual(self.process().wait(), 0)
        self.assertEqual(self.cards(), ['w1/a', 'w1/b'])
        self.assertEqual(self.process().wait(), 0)  # a new process, the listing still behind
        self.assertEqual(self.cards(), ['w1/a', 'w1/b'])

    def test_the_memory_is_in_the_git_folder_shared_by_every_worktree_of_the_computer(self):
        from sfk import queue

        wt = Path(tempfile.mkdtemp()) / 'linked'
        subprocess.run(['git', '-C', str(self.q.root), 'worktree', 'add', '-q', '-b', 'other', str(wt)], check=True)
        queue.remember(wt, 'o/r', 'w1/a', 7)  # written from a linked worktree, whose `.git` is a file
        self.assertEqual(queue.recent(self.q.root, 'o/r'), {'w1/a': 7})  # read from the main one
        self.assertTrue((Path(queue.shared_git_folder(wt)) / queue.RECENT_FILE).is_file())
        self.assertEqual(queue.recent(Path(tempfile.mkdtemp()), 'o/r'), {})  # no repository: nothing, and no file
        queue.remember(Path(tempfile.mkdtemp()), 'o/r', 'w1/a', 7)

    def test_two_processes_at_once_open_each_task_once(self):
        a, b = self.process(), self.process()
        self.assertEqual((a.wait(), b.wait()), (0, 0))
        self.assertEqual(self.cards(), ['w1/a', 'w1/b'])


class TheStatusesOneVersionGets(unittest.TestCase):
    def test_an_ordinary_version_gets_four_and_a_change_that_keeps_waiting_writes_no_more(self):
        p = Project(files=FEATURE)
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway', times=8)  # refused every pass
        for _ in range(8):
            p.run()
        marks = p.gh.statuses_[pr['head']['sha']]
        self.assertEqual(
            sorted(s['context'] for s in marks), ['factory/grader', 'factory/review', 'factory/scan', 'factory/test']
        )
        self.assertTrue(len(marks) < 10)  # GitHub keeps a thousand a context: waiting is not a way to reach them


class AListingBehindThePullRequestAnAgentJustOpened(unittest.TestCase):
    """On a project being adopted the factory acts only on a pull request the runner recorded opening: a listing that
    is behind the one the agent has just made must not leave it taken for a stranger's."""

    def ticks(self, behind):
        gh, cfg = FakeGitHub(), dict(copy.deepcopy(CFG), project='existing', trusted_cards=[1])
        gh.add_issue(1, test_runner.CARD, labels=('factory', 'stage/build'))
        gh.land_spec(1)
        gh.say(1, cfg['accounts']['runner'], 'Factory: opened #201.\n\n%s201 -->' % adopt.OPENED)
        w, waits, out = test_runner.World(gh), [], []

        def launch(c, role, text, cwd, log):
            done = w.launch(c, role, text, cwd, log)
            if role == 'builder' and behind:  # GitHub's listing is behind the pull request just opened
                gh.lag('prs_for_branch', calls=3, answer=[])
            return done

        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['src/**']}),
            mock.patch.object(github, 'WAIT', waits.append),
        ):
            for _ in range(3):
                out += runner.tick(
                    gh, cfg, __import__('pathlib').Path(tempfile.mkdtemp()), launch=launch, gate=test_runner.no_gate
                )
        return gh, cfg, out, w, waits

    def test_the_listing_is_read_again_and_the_pull_request_is_the_factorys_own(self):
        gh, cfg, out, w, waits = self.ticks(behind=True)
        mine = [p for p in gh.prs if p['head']['ref'] == 'task/1']
        self.assertTrue(all(adopt.recorded_opening(gh, p, cfg) for p in mine), out)  # not "opened by someone else"
        self.assertNotIn('opened by someone else', ' '.join(out))
        self.assertTrue(any('build -> gate' in x for x in out), out)  # and the card goes on to its checks
        self.assertEqual((waits, w.ran.count('builder')), ([2], 1))

    def test_a_listing_that_is_not_behind_waits_for_nothing(self):
        _, _, _, _, waits = self.ticks(behind=False)
        self.assertEqual(waits, [])


class TheCallsOneTickMakes(unittest.TestCase):
    """GitHub allows a token a few thousand requests an hour: what one pass asks for must grow with the cards, not
    with the cards squared."""

    def per_card(self, n):
        gh = FakeGitHub()
        for i in range(1, n + 1):
            gh.add_issue(i, test_runner.CARD, labels=('factory', 'stage/build'))
            gh.land_spec(i)
        calls, w, root = gh.count_calls(), test_runner.World(gh), __import__('pathlib').Path(tempfile.mkdtemp())
        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: lambda tid: True),
            mock.patch.object(
                runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['src/%s/**' % tid]}
            ),
        ):
            runner.tick(gh, copy.deepcopy(CFG), root, launch=w.launch, gate=test_runner.no_gate)
        return sum(calls.values()) / n

    def test_a_tick_of_a_hundred_cards_costs_each_card_no_more_than_a_tick_of_ten(self):
        ten, hundred = self.per_card(10), self.per_card(100)
        self.assertLess(hundred, ten * 1.5, (ten, hundred))  # was 36 a card at ten, 77 at a hundred: the square
        self.assertLess(hundred, 40)


class OpeningWhenTheReplyIsLost(unittest.TestCase):
    """A card or a pull request made on GitHub whose reply never came is found again, never made twice."""

    def test_a_card_the_queue_made_with_a_lost_reply_is_not_opened_again(self):
        q = test_queue.Queue('setUp')
        q.setUp()
        q.gh.fail('create_issue', 'HTTP 502 Bad Gateway', after=True)
        with self.assertRaises(FactoryError):
            q.run_queue()
        self.assertEqual(q.open_cards(), [(1, 'w1/a')])  # it is on GitHub
        q.run_queue()
        self.assertEqual(q.open_cards(), [(1, 'w1/a'), (2, 'w1/b')])  # the next pass opens the next, not "a" again

    def test_the_status_page_issue_made_with_a_lost_reply_is_found_by_the_rerun(self):
        gh, out = FakeGitHub(), []
        gh.fail('create_issue', 'HTTP 502 Bad Gateway', after=True)
        with self.assertRaises(FactoryError):
            publish.make_page_issue(gh, {}, out.append)
        self.assertEqual(publish.make_page_issue(gh, {}, out.append), {'page_issue': 1})
        self.assertEqual(len(gh.issues_), 1)  # not a second page issue

    def test_a_plan_pull_request_opened_with_a_lost_reply_is_kept_and_not_opened_a_second_time(self):
        o = test_plan_card.PlanOpen(
            'test_it_commits_the_plan_files_on_a_factory_branch_and_opens_the_pull_request_with_its_card'
        )
        o.project()
        write(o.root, {'docs/plan/requirement.md': REQ_MIN})
        o.gh.fail('create_pr', 'HTTP 502 Bad Gateway', after=True)
        n, number = plan.open_change(o.root, o.cfg, o.gh, 'plan', out=lambda x: None)
        self.assertEqual((n, len(o.gh.created_prs)), (1, 1))  # the one pull request is the card's own
        self.assertNotEqual(o.gh.issues_[n].get('state'), 'closed')  # and its card is not closed as an orphan
        self.assertTrue(any('factory-opened %d' % number in c['body'] for c in o.gh.comments_[n]))  # said on the card

    def test_a_plan_pull_request_that_may_not_have_been_opened_keeps_its_card_and_the_plan(self):
        o = test_plan_card.PlanOpen(
            'test_it_commits_the_plan_files_on_a_factory_branch_and_opens_the_pull_request_with_its_card'
        )
        o.project()
        write(o.root, {'docs/plan/requirement.md': REQ_MIN})
        o.gh.fail('create_pr', 'HTTP 502 Bad Gateway')  # before: nothing was made
        with self.assertRaises(FactoryError) as why:
            plan.open_change(o.root, o.cfg, o.gh, 'plan', out=lambda x: None)
        self.assertIn('may or may not have been opened', str(why.exception))
        self.assertNotEqual(o.gh.issues_[1].get('state'), 'closed')  # none found may only be behind: the card is kept
        self.assertEqual((o.root / 'docs/plan/requirement.md').read_text(), REQ_MIN)


class TheTransportAnswersGitHubGives(unittest.TestCase):
    """`gh api` stand-in that answers as GitHub does: the kit's own reading of 5xx, 429, a secondary limit and a 404."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.calls = self.tmp / 'calls'
        self.waits, self.said = [], []
        for p in (
            mock.patch.object(github, 'WAIT', self.waits.append),
            mock.patch.object(github, 'SAY', self.said.append),
        ):
            p.start()
            self.addCleanup(p.stop)

    def gh(self, *answers):
        """A `gh` that gives each call the next answer: (exit code, stdout, stderr)."""
        script = self.tmp / 'bin' / 'gh'
        script.parent.mkdir(exist_ok=True)
        rows = '\n'.join('%d|%s|%s' % a for a in answers)
        (self.tmp / 'answers').write_text(rows + '\n')
        script.write_text(
            '#!/bin/sh\n'
            'echo "$*" >> %s\n'
            'n=$(wc -l < %s)\n'
            'row=$(sed -n "${n}p" %s)\n'
            'row=${row:-$(tail -n 1 %s)}\n'
            'code=${row%%%%|*}; rest=${row#*|}; out=${rest%%%%|*}; err=${rest#*|}\n'
            '[ -n "$out" ] && echo "$out"; [ -n "$err" ] && echo "$err" >&2; exit "$code"\n'
            % (self.calls, self.calls, self.tmp / 'answers', self.tmp / 'answers')
        )
        script.chmod(0o755)
        env = mock.patch.dict(os.environ, {'PATH': str(script.parent) + ':' + os.environ['PATH']})
        env.start()
        self.addCleanup(env.stop)
        return github.GitHub('acme/widgets')

    def attempts(self):
        return len(self.calls.read_text().splitlines()) if self.calls.exists() else 0

    def test_a_read_answered_with_a_5xx_is_tried_again_and_returns_what_the_third_try_gives(self):
        g = self.gh(
            (1, '', 'gh: HTTP 502 Bad Gateway'), (1, '', 'gh: HTTP 503 Service Unavailable'), (0, '{"login": "x"}', '')
        )
        self.assertEqual(g.api('user'), {'login': 'x'})
        self.assertEqual((self.attempts(), self.waits), (3, [5, 10]))

    def test_a_429_and_a_secondary_limit_wait_a_minute_and_say_so_in_words(self):
        for text in (
            'gh: HTTP 429 API rate limit exceeded',
            'gh: You have exceeded a secondary rate limit. Please wait',
        ):
            self.waits.clear()
            self.calls.unlink(missing_ok=True)
            g = self.gh((1, '', text), (0, '{"ok": true}', ''))
            self.assertEqual(g.api('user'), {'ok': True})
            self.assertEqual(self.waits, [60], text)
        self.assertTrue(any('asked to slow down' in x for x in self.said))

    def test_a_read_that_keeps_failing_ends_in_one_plain_error_after_three_tries(self):
        g = self.gh((1, '', 'gh: HTTP 502 Bad Gateway'))
        with self.assertRaises(FactoryError) as why:
            g.api('user')
        self.assertEqual(self.attempts(), 3)
        self.assertNotIn('502', str(why.exception))  # the tool's own text is for the log, not the owner

    def test_a_write_answered_with_a_5xx_is_not_tried_again_because_it_may_have_been_made(self):
        g = self.gh((1, '', 'gh: HTTP 502 Bad Gateway'), (0, '{"merged": true}', ''))
        with self.assertRaises(FactoryError):
            g.api('repos/acme/widgets/pulls/1/merge', 'PUT', {'sha': 'a'})
        self.assertEqual(self.attempts(), 1)  # the lost-reply case above is what finds out if it happened

    def test_a_404_is_none_when_the_caller_asks_for_that_and_an_error_that_says_missing_when_it_does_not(self):
        g = self.gh((1, '', 'gh: Not Found (HTTP 404)'))
        self.assertIsNone(g.api('repos/acme/widgets/pulls/9', ok404=True))
        with self.assertRaises(FactoryError) as why:
            g.api('repos/acme/widgets/pulls/9')
        self.assertTrue(why.exception.missing)


if __name__ == '__main__':
    unittest.main()
