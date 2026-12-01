"""ONE CARD, from the plan to a landing, through the real command line, on the clean small project (practice mode,
one model
family for both sides, by the owner's yes): the plan change is checked by the second account, the owner types the line
the
page prints, the checks machine lands it and opens the card; the card's spec is written, checked, reviewed, approved and
landed, then its build, the same; each by a scripted agent behind `claude` and `codex` on the path (`firstday_agent.py`:
modelled on examples/hello/agent.py; it reads the prompt, finds its role and does what the prompt asks with `git` and
`gh`,
and the walk's `gh` hands its pull request and its review to the walk's GitHub double through a socket the running
command
serves). How the walk is built is in `test_the_whole_first_day.py`. A mark (`known_fault`) whose test passes is stale:
remove
it.

The other tool (codex) as the one family that builds and reviews, with a stand-in that shows no guard line: its review
is not counted and nothing lands (AReviewByTheOtherToolThatShowsNoGuard). Not driven: a guarded Codex run that lands
(the stand-in would have to run the kit's hook from the tool's own folder, as tests/standin_codex.py does)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_days as days
import firstday_shapes as shapes
from firstday_steps import (
    ANSWERS,
    FINISH,
    LIVE,
    ONE_FAMILY,
    PRACTICE,
    REACH_KEPT,
    REACH_NO,
    SAME,
    TWO,
    TheDay,
    properties,
)

from helpers import need_openssl, needs_sockets


@properties
@needs_sockets
class OneCardToALanding(TheDay):
    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.clean_day_to_the_plan(r)
        d.scripted_agent()
        cls.rounds = days.advance(d, rounds=24, r=r)
        cls.prs = d.on_github('prs_state')
        d.pull()

    def test_the_card_lands_on_main(self):
        self.holds(self.rounds is not None, 'a card goes from the plan to a landing', 'it did not land in 24 rounds')
        code, out = self.day.shell('python3 -m unittest')
        self.holds(code == 0, "the project's own checks pass on the landed change", out[-300:])
        count = (self.day.project / 'tally' / 'count.py').read_text()
        self.holds('None' in count, 'the build is on main', count)

    def test_the_machine_lands_each_change_and_no_agent_does(self):
        merged = [p for p in self.prs if p[3] == 'closed' and p[4] == 'bot-merge']
        refs = sorted(p[1] for p in merged)
        self.holds(len(merged) == 3, 'the plan, the spec and the build are landed by the machine', 'landed: %s' % refs)
        agents = [p for p in self.prs if p[4] and p[4] not in ('bot-merge', 'the-owner')]
        self.holds(not agents, 'only the account that lands work lands', 'merged by an agent: %s' % agents)

    def test_each_change_the_machine_landed_was_reviewed_by_another_account_than_its_author(self):
        for number, ref, author, _state, merged_by, reviewers in self.prs:
            if merged_by == 'bot-merge':
                self.holds(
                    reviewers and author not in reviewers,
                    'a change is checked by another account',
                    '#%s %s by %s, reviewed by %s' % (number, ref, author, reviewers),
                )

    def test_the_owner_typed_each_approval(self):
        typed = [k for k in self.r if k.startswith('approve ')]
        self.holds(len(typed) >= 2, "approving is the owner's own act, typed at a terminal", 'typed: %s' % typed)
        for key in typed:
            self.holds(
                self.r[key].code == 0 and self.r[key].tty, "the owner's approval is accepted", self.tail(self.r[key])
            )


@properties
@needs_sockets
class TheOtherToolReviews(TheDay):
    """One family, Codex, builds and reviews, on the clean small project (no sign of a cloud or a server), once on a
    computer with none of the kit's cloud tools on the path and once with one (a stand-in `aws`). Without one, set-up
    reaches its end. With one, set-up refuses Codex and tells the owner to answer "no" when it asks whether the project
    can reach a cloud or a server, and to type "no, nothing here reaches a cloud": it never asks, so the owner cannot
    follow its own advice (a circle). (An answers file that holds `destructive_reach: no` is read as "not sure", on any
    machine.)"""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.days, cls.r = [], {}
        for name, cloud in (('no cloud tool', ''), ('a cloud tool', 'aws')):
            files, executable, kept = shapes.clean_small()
            d = firstday.Day(files, executable, kept=kept, cloud=cloud)
            cls.days.append(d)
            answers = dict(ANSWERS, project='existing', builder_model='gpt', reviewer_model='gpt')
            typed = [SAME, ONE_FAMILY, TWO, PRACTICE, (r'Numbers of the lines', '4'), LIVE, *REACH_NO] + FINISH
            cls.r[name] = d.run('setup', answers=answers, typed=typed, limit=240, tty=True)
        cls.day = cls.days[0]

    @classmethod
    def tearDownClass(cls):
        for d in cls.days:
            d.close()

    def test_with_no_cloud_tool_on_the_path_set_up_with_codex_for_both_reaches_its_end(self):
        r = self.r['no cloud tool']
        self.holds(
            'opened the settings pull request' in r.out, 'set-up with one family (Codex) reaches its end', self.tail(r)
        )

    def test_with_a_cloud_tool_on_the_path_set_up_with_codex_for_both_reaches_its_end(self):
        r = self.r['a cloud tool']
        self.holds(
            r.out.count('A model tool whose guard is not yet shown') == 1
            and "Can this project's own commands reach" not in r.out,
            'one question about the reach in the whole set-up, the specific one with what was found',
            self.tail(r),
        )
        self.holds(
            'opened the settings pull request' in r.out,
            'set-up with one family (Codex) and a cloud tool on the path reaches its end (the owner is asked)',
            self.tail(r),
        )


@properties
@needs_sockets
class TheDefaultArrangementWithAndWithoutACloudToolOnThePath(TheDay):
    """The DEFAULT arrangement (Claude Code builds, Codex reviews, two families; the way out is not chosen) on the
    clean small project, once on a computer with none of the kit's cloud tools on the path and once with one (a
    stand-in `aws`): set-up stops both times, and only with the cloud tool is Codex named as the tool that does not
    run (a project with no sign of a cloud is asked nothing about one)."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.days, cls.r = [], {}
        for name, cloud in (('no cloud tool', ''), ('a cloud tool', 'aws')):
            files, executable, kept = shapes.clean_small()
            d = firstday.Day(files, executable, kept=kept, cloud=cloud)
            cls.days.append(d)
            answers = dict(ANSWERS, project='existing', builder_model='claude', reviewer_model='gpt')
            cls.r[name] = d.run(
                'setup', answers=answers, typed=[SAME, TWO, PRACTICE, LIVE, REACH_KEPT] + FINISH, tty=True
            )
        cls.day = cls.days[0]

    @classmethod
    def tearDownClass(cls):
        for d in cls.days:
            d.close()

    def test_set_up_stops_in_both_and_says_so_in_words(self):
        for name, r in self.r.items():
            self.holds(
                r.code == 1 and 'Set-up stopped and wrote nothing' in r.out,
                'the default arrangement: ' + name,
                self.tail(r),
            )

    def test_only_with_a_cloud_tool_on_the_path_is_codex_the_tool_that_does_not_run(self):
        said = 'The codex tool does not run here'
        self.holds(said not in self.r['no cloud tool'].out, 'no cloud tool on the path: Codex is not refused', 'it was')
        self.holds(
            said in self.r['a cloud tool'].out and 'can reach a cloud or a server' in self.r['a cloud tool'].out,
            'a cloud tool on the path: Codex is refused: its guard is not shown, and the project can reach a cloud',
            self.tail(self.r['a cloud tool']),
        )


@properties
@needs_sockets
class AReviewByTheOtherToolThatShowsNoGuard(TheDay):
    """One family, Codex, does every job on the clean small project (no cloud tool on the path), and its stand-in
    prints none of the lines the kit counts a tool's calls by and runs no hook: a review it makes is not counted, and
    nothing lands (the plan change stays open, and the page says the review was not counted)."""

    ROUNDS = 8

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.clean_day_to_the_plan(r, family='codex')
        d.scripted_agent()
        cls.rounds = days.advance(d, rounds=cls.ROUNDS, r=r)
        cls.prs = d.on_github('prs_state')
        cls.page = d.on_github('page_body')

    def test_nothing_lands_on_the_review_of_a_run_that_showed_no_guard(self):
        self.holds(self.rounds is None, 'a review by a run with no guard shown is not counted', 'it landed')
        landed = [p for p in self.prs if p[3] == 'closed' and p[4] == 'bot-merge' and p[0] > 3]
        self.holds(not landed, 'nothing after the settings lands', 'landed: %s' % landed)

    def test_the_page_says_the_review_was_not_counted(self):
        self.holds(
            'a review was made by a run that did not finish its guard check, so it is not counted' in self.page,
            'the page says why the card waits',
            self.page[:600],
        )


@properties
@needs_sockets
class AReviewByTheOtherToolThatShowsItsGuard(TheDay):
    """The twin of the case above: the same one-family Codex day, the stand-in now runs the hook of its own folder for
    each command and says what it runs (`exec ... (call_id=call-N)`), as the tool does: its reviews are counted and the
    card goes from the plan to a landing."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.clean_day_to_the_plan(r, family='codex')
        d.scripted_agent(codex_guard=True)
        cls.rounds = days.advance(d, rounds=24, r=r)
        cls.prs = d.on_github('prs_state')
        d.pull()

    def test_the_card_lands_when_the_reviewing_run_shows_its_guard(self):
        self.holds(
            self.rounds is not None, 'a card by one family (Codex) with its guard shown lands', 'it did not land'
        )
        count = (self.day.project / 'tally' / 'count.py').read_text()
        self.holds('None' in count, 'the build is on main', count)


@properties
@needs_sockets
class TheDefaultArrangementFromACodexChat(TheDay):
    """The default arrangement (Claude Code builds, Codex reviews, two families) with the chat in Codex (the default
    chat), on a computer with no cloud tool: set-up reaches its end, the plan is checked by Claude (the side that is not
    the chat's family) and lands; the card then waits for Codex's review of its spec, made by a stand-in that shows no
    guard line, which is not counted."""

    ROUNDS = 10

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.clean_day_to_the_plan(r, family='default', chat='codex')
        d.scripted_agent()
        cls.rounds = days.advance(d, rounds=cls.ROUNDS, r=r)
        cls.prs = d.on_github('prs_state')
        cls.page = d.on_github('page_body')

    def test_set_up_reaches_its_end_and_the_plan_is_opened(self):
        self.holds(
            'opened the settings pull request' in self.r['setup'].out,
            'set-up reaches its end',
            self.tail(self.r['setup']),
        )
        self.holds(
            'opened card' in self.r['plan open'].out, 'the plan change is opened', self.tail(self.r['plan open'])
        )

    def test_the_plan_checked_by_claude_lands_and_the_card_waits_for_the_review_of_codex_that_showed_no_guard(self):
        landed = [p for p in self.prs if p[3] == 'closed' and p[4] == 'bot-merge']
        self.holds(
            len(landed) >= 1, "the plan, checked by the side that is not the chat's, lands", 'landed: %s' % landed
        )
        self.holds(self.rounds is None, 'a review by a run with no guard shown is not counted', 'the card landed')


if __name__ == '__main__':
    unittest.main()
